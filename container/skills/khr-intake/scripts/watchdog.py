"""Stalled-job watchdog: evidence that an injected khr job is still working.

A khrbotnv turn can end before the job is finished: the agent provider ends a
turn at its time limit, or refuses one. When nothing wakes the session after
that, the job never writes ``outcome.json`` and the requester gets no answer.
Each poll, intake (``Intake._watch``) asks this module whether each injected job
without an outcome is still busy, and when it last showed progress. A job idle
for ``stallMinutes`` gets a resume line, at most ``maxResumes`` times; after
that it is given up as stalled (``state.py``), and in production its failure
reply is queued for khr-publisher (reason ``stalled``).

Everything here only reads, and only evidence: a file the agent can write may
make a job look busy, never make intake send anything else or post anywhere.

- **Busy now** (no decision this poll):
  - the job's validation activity lock is held: ``run_check.py`` holds
    ``.khr-validation/activity.lock`` (shared) from before a build or GPU lease
    wait to its record, so a silent build or a lease wait is not a stall;
  - a session claim (``processing_ack`` ``processing`` in the session's
    ``outbound.db``) changed within ``CLAIM_GRACE`` (the provider's turn
    ceiling plus a margin). An older claim is a leftover, not a turn;
  - the session heartbeat moved within ``HEARTBEAT_GRACE``;
  - anything that cannot be read (an unsafe job path, a locked database).
- **Last progress**: the newest of the job directory's own mtime, its top-level
  entries, ``.khr-validation`` and its ``outputs/`` (``run_check.py`` streams
  each check's log there), the session's ``.heartbeat``, its newest claim
  change and its newest ``messages_out`` row. A time in the future (more than
  ``FUTURE_SKEW``) is ignored.
- **Model failure**: when the newest ``messages_out`` row of the job's sessions
  is the runner's failure notice for a temporary model error (a 429 rate limit,
  an overload, a 5xx, a dropped stream: ``temporary_model_failure``), its time is
  ``Activity.model_error``. Intake then waits ``model_wait(n)`` instead of
  ``stallMinutes`` and does not count the resume against ``maxResumes``. The
  agent can write ``outbound.db``, so a forged notice can only make intake wait
  longer, within ``maxModelWaits``, never send anything else.

The job directory is opened through ``staging.job_dir`` (host-owned anchor,
every component ``O_NOFOLLOW`` and host-owned). Below it, the agent's own
directories are opened relative to their parent with ``O_NOFOLLOW`` too.
"""

from __future__ import annotations

import errno
import fcntl
import json
import os
import re
import sqlite3
import stat
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import staging

#: The provider's hard turn ceiling (5 minutes) plus a margin.
CLAIM_GRACE = timedelta(minutes=6)
HEARTBEAT_GRACE = timedelta(minutes=2)
FUTURE_SKEW = timedelta(seconds=60)
#: After a temporary model failure the n-th resume (from 0) waits
#: MODEL_WAIT_FIRST * 2**n, at most MODEL_WAIT_MAX, after the last progress.
MODEL_WAIT_FIRST = timedelta(minutes=5)
MODEL_WAIT_MAX = timedelta(minutes=60)
MAX_ENTRIES = 4096
EVIDENCE_DIR = ".khr-validation"
OUTPUTS_DIR = "outputs"
ACTIVITY_LOCK = "activity.lock"
OUTCOME = "outcome.json"
_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
_LOCK = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)


# The model endpoint's status as codex reports it when its own retries ran out
# ("exceeded retry limit, last status: 429 Too Many Requests") or on a refused
# request ("unexpected status 503 ..."). Same reading as the agent-runner's
# retryableCriticError (codex-mcp-bridge.ts).
_STATUS = re.compile(r"(?:last|unexpected) status:? (\d{3})\b", re.IGNORECASE)
# The Claude SDK's error text: "API Error: 500 {...}".
_API_STATUS = re.compile(r"(?:error:\s*)?api error:\s*(\d{3})\b", re.IGNORECASE)
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
# A failure notice is short; a larger row is not one (and is not decoded).
_MAX_NOTICE_BYTES = 64 * 1024
# An unflagged row counts only when it starts with codex's own error shape.
_CODEX_ERROR = re.compile(
    r"(?:error:\s*)?(?:exceeded retry limit, last status|unexpected status):? \d{3}\b",
    re.IGNORECASE,
)
_TEMPORARY = re.compile(
    r"too many requests|rate.?limit|stream disconnected|overloaded|"
    r"temporarily unavailable|service unavailable|bad gateway|gateway timeout|"
    r"econnreset|response stopped arriving|stream idle timeout",
    re.IGNORECASE,
)
# A refusal that waiting does not fix (billing, credentials, a used-up budget).
_PERMANENT = re.compile(
    r"billing_error|invalid api key|invalid_request_error|permission_error|"
    r"authentication_error|insufficient_quota|usage_limit_reached|"
    r"budget has been exceeded|budget_exceeded",
    re.IGNORECASE,
)


def temporary_model_failure(content: object) -> bool:
    """True when a ``messages_out`` content is a temporary model failure notice.

    The runner writes a failed turn's error as ``{"text": ..., "failureNotice":
    true}``. A flagged row counts when its text names a retryable status (429,
    500, 502, 503, 504; codex's ``last status: N`` or the Claude SDK's ``API
    Error: N``) or, with no status, a temporary failure. An unflagged row
    counts only when it starts with codex's error shape. A permanent refusal never
    counts, and neither does any other message.
    """
    if not isinstance(content, str) or len(content) > _MAX_NOTICE_BYTES:
        return False
    try:
        doc = json.loads(content)
    except (ValueError, RecursionError):
        return False  # the agent can write this row: never let it stop intake
    if not isinstance(doc, dict) or not isinstance(doc.get("text"), str):
        return False
    head = doc["text"].strip()[:600]
    if doc.get("failureNotice") is not True and not _CODEX_ERROR.match(head):
        return False
    if _PERMANENT.search(head):
        return False
    status = _STATUS.search(head) or _API_STATUS.match(head)
    if status:
        return int(status.group(1)) in _RETRYABLE_STATUS
    return bool(_TEMPORARY.search(head))


def model_wait(waits: int) -> timedelta:
    """How long the resume after ``waits`` earlier model waits waits."""
    return min(MODEL_WAIT_MAX, MODEL_WAIT_FIRST * (2 ** min(max(waits, 0), 16)))


@dataclass
class Activity:
    finished: bool = False  # outcome.json is there
    missing: bool = False  # no job directory (archived, never staged)
    busy: str | None = None  # why no decision can be made now
    last: datetime | None = None  # newest evidence of progress
    last_message: datetime | None = None  # newest messages_out row of the sessions
    model_error: datetime | None = None  # that row's time, when it is a model failure

    def saw(self, when: datetime | None, now: datetime) -> None:
        if when is None or when > now + FUTURE_SKEW:
            return
        if self.last is None or when > self.last:
            self.last = when


def _mtime(st: os.stat_result) -> datetime:
    return datetime.fromtimestamp(st.st_mtime, timezone.utc)


def _scan(fd: int, act: Activity, now: datetime) -> None:
    """Every entry's own mtime (never followed), at most ``MAX_ENTRIES``."""
    with os.scandir(fd) as it:
        for n, entry in enumerate(it):
            if n >= MAX_ENTRIES:
                break
            try:
                act.saw(_mtime(entry.stat(follow_symlinks=False)), now)
            except OSError:
                continue


def _open_sub(name: str, dir_fd: int) -> int | None:
    """An agent-made directory below the job, or None when it is not there."""
    try:
        return os.open(name, _DIR, dir_fd=dir_fd)
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            return None  # a link or a file in its place: no evidence
        raise


def lock_held(dir_fd: int, name: str = ACTIVITY_LOCK) -> bool:
    """True while another process holds ``name`` (any lock); never blocks."""
    try:
        fd = os.open(name, _LOCK, dir_fd=dir_fd)
    except FileNotFoundError:
        return False
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            return False
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return False
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    finally:
        os.close(fd)


def probe_job(
    group_dir: Path,
    jobs_parts: tuple[str, ...],
    job: str,
    uid: int,
    now: datetime,
) -> Activity:
    act = Activity()
    try:
        with staging.job_dir(group_dir, jobs_parts, job, uid, create=False) as fd:
            try:
                st = os.stat(OUTCOME, dir_fd=fd, follow_symlinks=False)
                if stat.S_ISREG(st.st_mode):
                    act.finished = True
                    return act
            except FileNotFoundError:
                pass
            act.saw(_mtime(os.fstat(fd)), now)
            _scan(fd, act, now)
            ev = _open_sub(EVIDENCE_DIR, fd)
            if ev is not None:
                try:
                    if lock_held(ev):
                        act.busy = "validation"
                    act.saw(_mtime(os.fstat(ev)), now)
                    out = _open_sub(OUTPUTS_DIR, ev)
                    if out is not None:
                        try:
                            act.saw(_mtime(os.fstat(out)), now)
                            _scan(out, act, now)
                        finally:
                            os.close(out)
                finally:
                    os.close(ev)
    except FileNotFoundError:
        act.missing = True
    except staging.UnsafePath:
        act.busy = "unsafe job path"
    except OSError as exc:
        act.busy = f"job unreadable ({type(exc).__name__})"
    return act


def _ts(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo is not None else None


def probe_sessions(
    data_dir: Path,
    agent_group_id: str,
    sessions: list[str],
    act: Activity,
    now: datetime,
) -> None:
    """Add the sessions' heartbeat and claims to ``act`` (busy on a recent one)."""
    for sid in sessions:
        if not sid or sid in (".", "..") or "/" in sid:
            continue
        base = data_dir / "v2-sessions" / agent_group_id / sid
        try:
            beat = _mtime(os.stat(base / ".heartbeat", follow_symlinks=False))
            act.saw(beat, now)
            if beat > now - HEARTBEAT_GRACE:
                act.busy = act.busy or "turn (heartbeat)"
        except FileNotFoundError:
            pass
        except OSError as exc:
            act.busy = act.busy or f"heartbeat unreadable ({type(exc).__name__})"
        path = base / "outbound.db"
        if not path.is_file():
            continue
        try:
            db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
            try:
                rows = db.execute(
                    "SELECT status, MAX(status_changed) FROM processing_ack "
                    "GROUP BY status = 'processing'"
                ).fetchall()
            finally:
                db.close()
        except sqlite3.Error as exc:
            act.busy = act.busy or f"session unreadable ({type(exc).__name__})"
            continue
        for status, changed in rows:
            when = _ts(changed)
            act.saw(when, now)
            if status == "processing" and when is not None and when > now - CLAIM_GRACE:
                act.busy = act.busy or "turn (claim)"
        _newest_message(path, act, now)


def _newest_message(path: Path, act: Activity, now: datetime) -> None:
    """Note the session's newest ``messages_out`` row, and whether it is a model failure.

    No table or an unreadable one is no evidence (the claim read decides busy).
    """
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
        try:
            row = db.execute(
                "SELECT timestamp, content FROM messages_out "
                "ORDER BY seq DESC, timestamp DESC LIMIT 1"
            ).fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return
    if row is None:
        return
    when = _ts(row[0])
    if when is None or when > now + FUTURE_SKEW:
        return
    act.saw(when, now)
    if act.last_message is None or when > act.last_message:
        act.last_message = when
        act.model_error = when if temporary_model_failure(row[1]) else None
