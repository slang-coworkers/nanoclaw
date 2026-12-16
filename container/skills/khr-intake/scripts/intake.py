"""khr live intake, watch-only: find new bot requests on GitLab and inject them.

    python3 -I intake.py --config <install-local config.json> poll --once [--dry-run]
    python3 -I intake.py --config <config> poll            # daemon loop
    python3 -I intake.py --config <config> import-handled --manifest <handover.json>
    python3 -I intake.py --config <config> status
    python3 -I intake.py --config <config> dismiss --project-id P --note-id N

A host-side operator process, not an agent. It reads GitLab with GET only,
through the install's credential gateway, and never writes to GitLab: it does
not mark to-dos done and posts nothing.
``poll`` refuses to start unless ``HTTPS_PROXY`` points at a proxy and
``SSL_CERT_FILE`` is the gateway CA (``gitlab_read.require_gateway``), so a
run without the gateway environment never reads GitLab directly.

One poll, for each configured project:

    source -> queue -> resolve -> gate -> stage -> inject -> confirm

- source: an ``EventSource`` (today: the to-do list) puts candidate notes on a
  durable discovery queue, page by page;
- the queue is drained on its own share of the request budget;
- resolve: read the note exactly, then the discussions (resumable across polls);
- gate: the bounded-context rules in container/spines/khr/PORT.md;
- stage: write the job inputs into the agent group's jobs directory, through
  directory descriptors that never follow a link;
- inject: send one routed line over the install's CLI socket;
- confirm: wait until the line is a ``messages_in`` row in the session's
  ``inbound.db`` (read-only).

Each poll also watches the jobs it injected (``_watch``, ``watchdog.py``). A
job with no ``outcome.json`` and no progress for ``stallMinutes`` gets one
resume line (``/khr-implement job=<id> resume``), at most ``maxResumes`` times;
after that it is recorded as stalled, and with ``replyGroupDir`` its failure
reply is queued for khr-publisher (reason ``stalled``). A job whose last turn
ended on a temporary model failure (a 429 rate limit, an overload, a 5xx) is not
stalled: it gets resume lines after a backoff (5 minutes doubling to 60), at
most ``maxModelWaits`` of them, which do not count against ``maxResumes``.

Every request is keyed by ``(project_id, note_id)`` and injected at most once,
even across crashes. The intent is committed before staging; ``injected`` only
after the confirmation. Anything uncertain becomes ``needs-operator``, never a
resend.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import secrets
import signal
import socket
import sqlite3
import stat
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parent))

import handover
import staging
import watchdog
from confirm import InboundConfirmer, ThreadPolicy, token_line
from context import find_hunk, position_of, reference_context, snapshot, split_budget
from gitlab_read import (
    BudgetExceeded,
    GitLabError,
    ReadOnlyError,
    ReadOnlyGitLab,
    require_gateway,
)
from mention import DEFAULT_MODEL_ALIASES, parse_mention
from sources import Candidate, EventSource, TodoSource, parse_ts
from state import StateError, Store, instance_lock, now_iso, row_dict

DEFAULT_INTERVAL = 15
MAX_BACKOFF = 900
# A queued request is released only after a sweep that started at least this
# long after its to-do was created (GitLab and host clocks may differ).
RELEASE_MARGIN = timedelta(seconds=30)
# Drain passes per poll. A pass runs again only when snapshot reconciliation
# queued earlier notes; each pass settles them or holds their lane.
MAX_DRAIN_PASSES = 3
# A parent issue or MR with these statuses is unavailable, not deleted.
UNAVAILABLE = frozenset({401, 403, 404})
DRAIN_CURSOR = "drain-cursor"  # poll_state scan: the last lane served
# Rejections the author can fix. Each one, when ``replyGroupDir`` is set, is
# queued for khr-publisher as a ``khr-reply-request/1`` file in that folder's
# ``replies/``; the publisher posts a fixed ASD-STE100 reply once
# (khr-publishing/scripts/reply.py). Every other rejection stays silent.
REPLY_REASONS = (
    "empty-command",
    "invalid-model-block",
    "unknown-model",
    "model-override-unsupported",
)
# A request intake started: the same queue carries its acknowledgement, the
# source bot's status note (reply.py posts it in the publisher manifest's
# ``ackStyle``) at "queued". It is never an answer; the job's own reply follows.
ACK_REASON = "accepted"
# The worker started the job (``prepare_job.py`` wrote ``targets.json``): the
# status note moves to "running".
RUNNING_REASON = "running"
# The job stopped without an outcome and resumes did not help: khr-publisher
# posts the source bot's failure reply once (``reply.py``).
STALLED_REASON = "stalled"
DEFAULT_STALL_MINUTES = 20
DEFAULT_MAX_RESUMES = 2
# Resumes after a temporary model failure: 5, 10, 20, 40, then 60 minutes
# apart, about 6 hours in all with the last wait before the job is given up.
DEFAULT_MAX_MODEL_WAITS = 8

MODEL_OVERRIDE_REPLY = (
    "model overrides are not supported yet; the job runs on the default model "
    "only when no override is given"
)
_CONFIG_KEYS = {
    "replyGroupDir",
    "gitlabUrl",
    "account",
    "projects",
    "allowAuthorIds",
    "allowAnyAuthor",
    "activationAfter",
    "cliSocket",
    "channelType",
    "platformId",
    "stateDir",
    "jobsDir",
    "groupDir",
    "agentGroupId",
    "channelThreads",
    "sessionPrivilege",
    "dataDir",
    "intervalSeconds",
    "maxRequestsPerProject",
    "drainRequests",
    "maxPagesPerScan",
    "snapshotPagesPerPoll",
    "doneIntervalSeconds",
    "confirmTimeoutSeconds",
    "modelAliases",
    "directGitLab",
    "stallMinutes",
    "maxResumes",
    "maxModelWaits",
}


class ConfigError(ValueError):
    pass


class SendNotStarted(OSError):
    """The socket could not be reached: nothing was sent."""


class Pending(Exception):
    """Not decided yet; retry the candidate on a later poll."""


Sender = Callable[[str, dict[str, Any]], None]


# --- config ------------------------------------------------------------------------


def repo_root() -> Path | None:
    """The checkout that holds this script, if any."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".git").exists():
            return parent
    return None


def check_outside_repo(
    path: Path, what: str, root: Path | None, allow_groups: bool = False
) -> None:
    """Refuse confidential paths inside the checkout.

    ``allow_groups`` permits ``<checkout>/groups/``: the install's per-group
    data, which the checkout's .gitignore excludes and the agent mounts. With
    it, only the parent is resolved: the path itself may be agent-writable.
    """
    if root is None:
        return
    resolved = path.parent.resolve() / path.name if allow_groups else path.resolve()
    if not resolved.is_relative_to(root):
        return
    if (
        allow_groups
        and resolved.is_relative_to(root / "groups")
        and resolved != root / "groups"
    ):
        return
    raise ConfigError(
        f"{what} must be outside the repository checkout (staged data is confidential)"
    )


@dataclass
class Config:
    gitlab_url: str
    username: str
    user_id: int
    projects: list[int]
    allow_author_ids: frozenset[int] | None
    activation_after: datetime
    cli_socket: Path
    channel_type: str
    platform_id: str
    state_dir: Path
    jobs_dir: Path
    group_dir: Path
    agent_group_id: str
    thread_policy: ThreadPolicy
    session_privilege: str
    data_dir: Path
    interval: float = DEFAULT_INTERVAL
    max_requests: int = 200
    drain_requests: int = 100
    max_pages: int = 20
    snapshot_pages: int = 10
    done_interval: int = 10
    confirm_timeout: float = 30.0
    model_aliases: frozenset[str] = DEFAULT_MODEL_ALIASES
    reply_group_dir: Path | None = None
    # The stalled-job watchdog; 0 minutes turns it off.
    stall_minutes: int = DEFAULT_STALL_MINUTES
    max_resumes: int = DEFAULT_MAX_RESUMES
    # Resumes after a temporary model failure; 0 treats one as a stall.
    max_model_waits: int = DEFAULT_MAX_MODEL_WAITS
    # Tests only: skip the gateway guard (they read through a fake transport).
    direct_gitlab: bool = False

    @property
    def account(self) -> dict[str, Any]:
        return {"username": self.username, "userId": self.user_id}

    @property
    def jobs_parts(self) -> tuple[str, ...]:
        """The jobs dir as path components below the group folder (the anchor)."""
        return self.jobs_dir.relative_to(self.group_dir).parts


def resolve_floor(snapshot_pages: int) -> int:
    """The most GitLab requests one candidate spends between two checkpoints.

    Only discussion pages are saved across polls. Everything else in one
    ``handle()`` must fit in a single poll's drain budget:

    - the issue or MR, the note by id, and the author (3 requests; a 404 on
      the issue or MR ends it after 1; a 404 on the note reads the issue or
      MR again and ends it after 3);
    - one discussion page, so a resumed snapshot always advances (each page
      is saved as it is read);
    - or, once the snapshot is complete: the diff pages for an inline MR hunk
      (at most ``snapshotPagesPerPoll``) and the note by id again just before
      injection (1).

    The larger of the two is 3 + snapshotPagesPerPoll + 1.
    """
    return snapshot_pages + 4


def _pos_int(doc: dict[str, Any], key: str, default: int) -> int:
    value = doc.get(key, default)
    if type(value) is not int or value <= 0:
        raise ConfigError(f"{key} must be a positive integer")
    return value


def _nonneg_int(doc: dict[str, Any], key: str, default: int) -> int:
    value = doc.get(key, default)
    if type(value) is not int or value < 0:
        raise ConfigError(f"{key} must be a non-negative integer")
    return value


def _number(doc: dict[str, Any], key: str, default: float, minimum: float) -> float:
    value = doc.get(key, default)
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or value < minimum
    ):
        raise ConfigError(f"{key} must be a number >= {minimum}")
    return float(value)


def load_config(path: Path, root: Path | None) -> Config:
    check_outside_repo(path, "the config file", root)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read config: {type(exc).__name__}") from None
    if not isinstance(doc, dict):
        raise ConfigError("config must be a JSON object")
    unknown = doc.keys() - _CONFIG_KEYS
    if unknown:
        raise ConfigError(f"unknown config keys {sorted(unknown)}")
    for key in (
        "gitlabUrl",
        "account",
        "projects",
        "activationAfter",
        "cliSocket",
        "channelType",
        "platformId",
        "stateDir",
        "jobsDir",
        "groupDir",
        "agentGroupId",
    ):
        if key not in doc:
            raise ConfigError(f"config lacks {key}")
    account = doc["account"]
    if (
        not isinstance(account, dict)
        or set(account) != {"username", "userId"}
        or not isinstance(account["username"], str)
        or not account["username"]
        or account["username"].startswith("@")
        or type(account["userId"]) is not int
        or account["userId"] <= 0
    ):
        raise ConfigError("account must be {username (no @), userId (positive int)}")
    projects = doc["projects"]
    if (
        not isinstance(projects, list)
        or not projects
        or any(type(p) is not int or p <= 0 for p in projects)
        or len(set(projects)) != len(projects)
    ):
        raise ConfigError("projects must be a non-empty list of distinct numeric ids")
    allow = doc.get("allowAuthorIds")
    allow_any = doc.get("allowAnyAuthor", False)
    if allow is None:
        if allow_any is not True:
            raise ConfigError(
                "set allowAuthorIds, or allowAnyAuthor: true to accept any human author"
            )
        allowed = None
    else:
        if allow_any:
            raise ConfigError("allowAuthorIds and allowAnyAuthor are exclusive")
        if not isinstance(allow, list) or any(
            type(a) is not int or a <= 0 for a in allow
        ):
            raise ConfigError("allowAuthorIds must be a list of numeric user ids")
        allowed = frozenset(allow)
    try:
        activation = parse_ts(doc["activationAfter"])
    except (TypeError, ValueError):
        raise ConfigError("activationAfter must be ISO-8601 with a timezone") from None
    for key in (
        "channelType",
        "platformId",
        "cliSocket",
        "stateDir",
        "jobsDir",
        "groupDir",
        "agentGroupId",
    ):
        if not isinstance(doc[key], str) or not doc[key]:
            raise ConfigError(f"{key} must be a non-empty string")
    if "dataDir" in doc and (not isinstance(doc["dataDir"], str) or not doc["dataDir"]):
        raise ConfigError("dataDir must be a non-empty string")
    state_dir = Path(doc["stateDir"]).expanduser()
    jobs_dir = Path(doc["jobsDir"]).expanduser()
    group_dir = Path(doc["groupDir"]).expanduser()
    for key, p in (("jobsDir", jobs_dir), ("groupDir", group_dir)):
        if not p.is_absolute() or p.name in ("", ".", "..") or ".." in p.parts:
            raise ConfigError(f"{key} must be an absolute path to a directory")
    # Lexical check only: nothing below the anchor is resolved.
    if jobs_dir != group_dir / "jobs":
        # The workflow reads /workspace/agent/jobs/<job>: <groupDir>/jobs on the host.
        raise ConfigError("jobsDir must be exactly <groupDir>/jobs")
    cli_socket = Path(doc["cliSocket"]).expanduser()
    check_outside_repo(state_dir, "stateDir", root)
    check_outside_repo(group_dir, "groupDir", root, allow_groups=True)
    reply_group_dir = None
    if "replyGroupDir" in doc:
        if not isinstance(doc["replyGroupDir"], str) or not doc["replyGroupDir"]:
            raise ConfigError("replyGroupDir must be a non-empty string")
        reply_group_dir = Path(doc["replyGroupDir"]).expanduser()
        if (
            not reply_group_dir.is_absolute()
            or reply_group_dir.name in ("", ".", "..")
            or ".." in reply_group_dir.parts
        ):
            raise ConfigError("replyGroupDir must be an absolute path to a directory")
        if reply_group_dir == group_dir:
            raise ConfigError("replyGroupDir is khr-publisher's folder, not groupDir")
        check_outside_repo(reply_group_dir, "replyGroupDir", root, allow_groups=True)
    aliases = doc.get("modelAliases")
    if aliases is not None and (
        not isinstance(aliases, list)
        or not all(isinstance(a, str) and a for a in aliases)
    ):
        raise ConfigError("modelAliases must be a list of names")
    max_requests = _pos_int(doc, "maxRequestsPerProject", 200)
    drain = _pos_int(doc, "drainRequests", max(1, max_requests // 2))
    snapshot_pages = _pos_int(doc, "snapshotPagesPerPoll", 10)
    if drain < resolve_floor(snapshot_pages):
        # Resolution saves progress only per discussion page. The rest of it
        # must fit in one poll's drain budget, or a request never finishes.
        raise ConfigError(
            f"drainRequests must be at least {resolve_floor(snapshot_pages)} "
            "(snapshotPagesPerPoll + 4)"
        )
    if max_requests - drain < 1:
        # Discovery needs at least one request per poll to advance the sweep.
        raise ConfigError(
            "drainRequests must leave discovery at least 1 request per poll "
            "(drainRequests < maxRequestsPerProject)"
        )
    threads = doc.get("channelThreads")
    if threads is None:
        try:
            policy = ThreadPolicy.for_channel(doc["channelType"])
        except ValueError:
            raise ConfigError(
                "channelThreads is required for this channelType: "
                "{supportsThreads, dm, group} from the channel adapter"
            ) from None
    elif (
        not isinstance(threads, dict)
        or set(threads) != {"supportsThreads", "dm", "group"}
        or not all(type(v) is bool for v in threads.values())
    ):
        raise ConfigError(
            "channelThreads must be {supportsThreads, dm, group} booleans"
        )
    else:
        policy = ThreadPolicy(
            threads["supportsThreads"], threads["dm"], threads["group"]
        )
    privilege = doc.get("sessionPrivilege", "open")
    if privilege not in ("open", "closed"):
        raise ConfigError("sessionPrivilege must be open or closed")
    try:
        ReadOnlyGitLab(doc["gitlabUrl"], transport=lambda _url: ([], {}))
    except ReadOnlyError as exc:
        raise ConfigError(str(exc)) from None
    direct = doc.get("directGitLab", False)
    if type(direct) is not bool:
        raise ConfigError("directGitLab must be true or false (true only in tests)")
    return Config(
        gitlab_url=doc["gitlabUrl"],
        username=account["username"],
        user_id=account["userId"],
        projects=list(projects),
        allow_author_ids=allowed,
        activation_after=activation,
        cli_socket=cli_socket,
        channel_type=doc["channelType"],
        platform_id=doc["platformId"],
        state_dir=state_dir,
        jobs_dir=jobs_dir,
        group_dir=group_dir,
        agent_group_id=doc["agentGroupId"],
        thread_policy=policy,
        session_privilege=privilege,
        data_dir=Path(doc.get("dataDir") or cli_socket.parent).expanduser(),
        interval=_number(doc, "intervalSeconds", DEFAULT_INTERVAL, 5),
        max_requests=max_requests,
        drain_requests=drain,
        max_pages=_pos_int(doc, "maxPagesPerScan", 20),
        snapshot_pages=snapshot_pages,
        done_interval=_nonneg_int(doc, "doneIntervalSeconds", 10),
        confirm_timeout=_number(doc, "confirmTimeoutSeconds", 30, 0),
        model_aliases=frozenset(a.lower() for a in aliases)
        if aliases
        else DEFAULT_MODEL_ALIASES,
        reply_group_dir=reply_group_dir,
        stall_minutes=_nonneg_int(doc, "stallMinutes", DEFAULT_STALL_MINUTES),
        max_resumes=_nonneg_int(doc, "maxResumes", DEFAULT_MAX_RESUMES),
        max_model_waits=_nonneg_int(doc, "maxModelWaits", DEFAULT_MAX_MODEL_WAITS),
        direct_gitlab=direct,
    )


# --- logging -----------------------------------------------------------------------


def make_logger(out: TextIO) -> Callable[..., None]:
    """One JSON line per event. Callers pass ids, statuses and reasons only."""

    def log(event: str, **fields: Any) -> None:
        line = {"ts": now_iso(), "event": event, **fields}
        out.write(json.dumps(line, sort_keys=True, default=str) + "\n")
        out.flush()

    return log


# --- injection ---------------------------------------------------------------------


def _maybe_ts(value: Any) -> datetime | None:
    try:
        return parse_ts(value) if value else None
    except ValueError:
        return None


def job_id(project_id: int, kind: str, iid: int, note_id: int) -> str:
    return f"p{project_id}-{'i' if kind == 'issue' else 'm'}{iid}-n{note_id}"


def thread_id(project_id: int, kind: str, iid: int) -> str:
    return f"khr:p{project_id}:{kind}:{iid}"


def socket_sender(sock_path: Path) -> Sender:
    def send(text: str, to: dict[str, Any]) -> None:
        try:
            st = os.stat(sock_path)
        except OSError:
            raise SendNotStarted("CLI socket not found") from None
        if not stat.S_ISSOCK(st.st_mode) or st.st_uid != os.getuid():
            raise SendNotStarted("CLI socket is not a socket owned by this user")
        line = (json.dumps({"text": text, "to": to}) + "\n").encode("utf-8")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(10)
            try:
                s.connect(str(sock_path))
            except OSError:
                raise SendNotStarted("CLI socket refused the connection") from None
            s.sendall(line)
            s.shutdown(socket.SHUT_WR)

    return send


# request.json "mode". A watch-only install (no replyGroupDir, stage A shadow)
# tells the worker never to publish. An install with khr-publisher
# (replyGroupDir set) must not: the worker hands the package off (khr-implement
# step 9), and the publisher's own checks and the gateway decide what is written.
WATCH_ONLY_MODE = "live-watch-only"
LIVE_MODE = "live"


@dataclass
class Request:
    """A request that passed every rule, ready to stage."""

    cand: Candidate
    kind: str
    noteable_path: str
    discussion_id: str
    note: dict[str, Any]
    command: str
    preceding_text: str
    reference: str
    snapshot: dict[str, Any]
    body_sha256: str
    gitlab_url: str
    account: dict[str, Any]
    job: str = ""
    thread: str = ""
    injection_id: str = ""
    # True when khr-publisher publishes this install's jobs (``replyGroupDir``
    # is set). Only then may the job hand off a package; without it the
    # request is watch-only, as in stage A shadow.
    publishing: bool = False
    files: dict[str, str] = field(default_factory=dict)

    def finish(self) -> None:
        c = self.cand
        self.job = job_id(c.project_id, self.kind, c.noteable_iid, c.note_id)
        self.injection_id = secrets.token_hex(16)
        self.thread = thread_id(c.project_id, self.kind, c.noteable_iid)
        request = {
            "source_key": f"live:p{c.project_id}:"
            + (
                f"issue-note:{c.note_id}"
                if self.kind == "issue"
                else f"merge-request-discussion-note:{c.noteable_iid}:{self.discussion_id}:{c.note_id}"
            ),
            "project_id": c.project_id,
            "kind": self.kind,
            "iid": c.noteable_iid,
            "discussion_id": self.discussion_id,
            "note_id": c.note_id,
            "note_created_at": self.note["created_at"],
            "author": {
                "id": self.note["author"]["id"],
                "username": self.note["author"].get("username"),
            },
            "body_sha256": self.body_sha256,
            "command": self.command,
            "model": None,
            "preceding_text": self.preceding_text,
            "mode": LIVE_MODE if self.publishing else WATCH_ONLY_MODE,
            # What verify_source.py re-checks at execution time.
            "fingerprint": {
                "gitlab_url": self.gitlab_url,
                "note_api_path": f"{self.noteable_path}/notes/{c.note_id}",
                "body_sha256": self.body_sha256,
                "author_id": self.note["author"]["id"],
                "account": self.account,
            },
        }
        self.files = {
            "request.json": json.dumps(request, indent=2, sort_keys=True) + "\n",
            "reference-context.md": "<!-- untrusted reference material -->\n"
            + self.reference
            + "\n",
            f"{self.kind}-discussions.json": json.dumps(self.snapshot, indent=2) + "\n",
        }

    def data_sha256(self) -> str:
        return hashlib.sha256(self.files["request.json"].encode("utf-8")).hexdigest()

    def message(self) -> str:
        where = (
            f"issue #{self.cand.noteable_iid}"
            if self.kind == "issue"
            else f"merge request !{self.cand.noteable_iid}"
        )
        label = (
            "Live request"
            if self.publishing
            else "Live request (watch-only: never publish)"
        )
        return (
            f"/khr-implement job={self.job}\n\n"
            f"{label} from "
            f"@{self.note['author'].get('username')} on project {self.cand.project_id} "
            f"{where}.\n"
            f"The request is in /workspace/agent/jobs/{self.job}/request.json.\n"
            f"{token_line(self.injection_id)}"
        )


class Rejected(Exception):
    def __init__(self, reason: str, status: str = "rejected", reply: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.reply = reply


def _evidence(found: dict[str, dict[str, Any]], note_id: int) -> str:
    """The ordered ids of the discussions that hold a note with id <= note_id.

    This is what two traversals must agree on. A discussion with no readable
    note ids counts, so that nothing earlier is left out. The JSON object form
    tells it apart from the older unfiltered list, which is not evidence.
    """
    ids = []
    for did, d in found.items():
        notes = d.get("notes")
        note_ids = [
            n.get("id")
            for n in (notes if isinstance(notes, list) else [])
            if isinstance(n, dict) and isinstance(n.get("id"), int)
        ]
        if not note_ids or min(note_ids) <= note_id:
            ids.append(did)
    return json.dumps({"upTo": note_id, "ids": ids})


def _cand(row: dict[str, Any]) -> Candidate:
    return Candidate(
        project_id=int(row["project_id"]),
        noteable_type=str(row["noteable_type"]),
        noteable_iid=int(row["noteable_iid"]),
        note_id=int(row["note_id"]),
        event_created_at=parse_ts(row["event_created_at"]),
        origin=str(row["origin"]),
    )


# --- the pipeline ------------------------------------------------------------------


class Intake:
    def __init__(
        self,
        config: Config,
        gl: ReadOnlyGitLab,
        store: Store,
        sources: list[EventSource],
        sender: Sender | None,
        log: Callable[..., None],
        out: TextIO = sys.stdout,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        confirmer: InboundConfirmer | None = None,
        uid: int | None = None,
    ):
        self.config = config
        self.gl = gl
        self.store = store
        self.sources = sources
        self.sender = sender
        self.dry_run = sender is None
        self.log = log
        self.out = out
        self.now = now
        self.confirmer = confirmer or InboundConfirmer(
            config.data_dir,
            config.agent_group_id,
            config.channel_type,
            config.platform_id,
            config.thread_policy,
            config.session_privilege,
        )
        self.uid = os.getuid() if uid is None else uid
        self._users: dict[int, dict[str, Any]] = {}
        self.boundary = config.activation_after
        self.would_inject: list[str] = []
        self._found_earlier = False
        # A dry run records no rows; it remembers what it settled here instead.
        self._dry_settled: set[tuple[int, int]] = set()
        self.stop = False

    # -- preconditions --

    def check_state(self) -> None:
        """Refuse a changed boundary or account. Record them on first real use."""
        stored = self.store.meta("activation_after")
        if stored is not None and parse_ts(stored) != self.config.activation_after:
            raise StateError(
                "activationAfter differs from the boundary in the state; "
                "the boundary cannot change once state exists"
            )
        account = self.store.meta("account_id")
        if account is not None and account != str(self.config.user_id):
            raise StateError("the state belongs to another account")
        if not self.dry_run:
            with self.store.tx():
                if stored is None:
                    self.store.set_meta(
                        "activation_after", self.config.activation_after.isoformat()
                    )
                if account is None:
                    self.store.set_meta("account_id", str(self.config.user_id))

    def verify_identity(self) -> None:
        self.gl.set_budget(2)
        me = self.gl.get("/api/v4/user")
        if (
            not isinstance(me, dict)
            or me.get("id") != self.config.user_id
            or me.get("username") != self.config.username
        ):
            raise StateError(
                "the gateway's GitLab identity is not the configured account"
            )

    # -- one poll --

    def poll_once(self) -> dict[str, int]:
        totals = {"candidates": 0, "injected": 0, "rejected": 0, "errors": 0}
        self.check_state()
        if not self.dry_run:
            try:
                staging.check_anchor(self.config.group_dir, self.uid)
            except (staging.UnsafePath, OSError) as exc:
                raise StateError(
                    f"groupDir is not a safe staging anchor: {exc}"
                ) from None
            settled = self.store.reconcile_intents(
                lambda row: self.confirmer.confirmed(
                    row["injection_id"],
                    thread_id(
                        row["project_id"],
                        "issue" if row["noteable_type"] == "Issue" else "mr",
                        row["noteable_iid"],
                    ),
                    parse_ts(row["first_seen"]),
                    0,
                ),
                ack=self.config.reply_group_dir is not None,
            )
            for row, status in settled:
                self.log(
                    status,
                    project=row["project_id"],
                    note=row["note_id"],
                    job=row["job_id"],
                    reason="settled an interrupted injection",
                )
            # Acknowledgements still owed (an interrupted run, a failed queue
            # write), then the jobs the worker started.
            for row in self.store.ack_rows("pending"):
                self._queue_ack(
                    row["project_id"],
                    row["noteable_type"],
                    row["noteable_iid"],
                    row["note_id"],
                )
            self._report_started()
            self._watch()
        self.verify_identity()
        for project_id in self.config.projects:
            if self.stop:
                break
            if not self.dry_run and self._backing_off(project_id):
                continue
            self._poll_project(project_id, totals)
        return totals

    def _poll_project(self, project_id: int, totals: dict[str, int]) -> None:
        cfg = self.config
        failure: GitLabError | None = None
        # 1. Discovery, on its share of the budget. Each page is queued durably.
        self.gl.set_budget(cfg.max_requests - cfg.drain_requests)
        for source in self.sources:
            try:
                source.poll(project_id, self.store)
            except BudgetExceeded:
                self.log("budget-reached", project=project_id, phase="discovery")
                break
            except GitLabError as exc:
                failure = exc
                self.log(
                    "discovery-error",
                    project=project_id,
                    source=source.name,
                    status=exc.status,
                    error=str(exc),
                )
                break
        # 2. Drain the queue on the reserved share, whatever discovery did.
        self.gl.set_budget(cfg.drain_requests + max(0, self.gl.remaining or 0))
        try:
            self._drain(project_id, totals)
        except BudgetExceeded:
            self.log("budget-reached", project=project_id, phase="drain")
        except GitLabError as exc:
            failure = failure or exc
        if failure is not None:
            totals["errors"] += 1
            self._failed(project_id, failure)
            return
        if not self.dry_run:
            self.store.poll_ok(project_id)
        self.log("poll-ok", project=project_id, requests=self.gl.requests)

    def _backing_off(self, project_id: int) -> bool:
        row = self.store.poll_row(project_id, "project")
        return bool(
            row and row["retry_after"] and parse_ts(row["retry_after"]) > self.now()
        )

    def _failed(self, project_id: int, exc: GitLabError) -> None:
        row = self.store.poll_row(project_id, "project")
        failures = int(row["failures"]) if row else 0
        delay = min(MAX_BACKOFF, DEFAULT_INTERVAL * 2 ** min(failures, 6))
        if exc.retry_after is not None:
            delay = max(delay, min(exc.retry_after, 3600))
        until = (self.now() + timedelta(seconds=delay)).isoformat()
        self.log(
            "poll-error",
            project=project_id,
            status=exc.status,
            error=str(exc),
            backoff=delay,
        )
        if not self.dry_run:
            self.store.poll_failed(project_id, str(exc), until)

    def _coverage(self, project_id: int) -> tuple[bool, datetime | None]:
        """(gated, covered until). Ungated when no source reports sweeps."""
        marks = [
            s.covered_until(project_id, self.store)
            for s in self.sources
            if hasattr(s, "covered_until")
        ]
        if not marks:
            return False, None
        if any(m is None for m in marks):
            return True, None
        return True, min(m for m in marks if m is not None)

    def _drain(self, project_id: int, totals: dict[str, int]) -> None:
        """Drain the queue. Runs again while snapshot reconciliation adds work."""
        for _ in range(MAX_DRAIN_PASSES):
            self._found_earlier = False
            self._drain_pass(project_id, totals)
            if not self._found_earlier or self.stop:
                return

    def _lanes_in_turn(self, project_id: int) -> list[dict[str, Any]]:
        """The queue, starting with the lane after the last one served.

        A lane that fails every poll must not use the budget first each time
        and starve the others. So the start rotates across issue and MR lanes,
        from a saved cursor; note order inside each lane does not change.
        """
        rows = self.store.queued(project_id)
        last = self.store.cursor(project_id, DRAIN_CURSOR)
        if not last or not rows:
            return rows
        try:
            kind, iid = json.loads(last)
            mark = (str(kind), int(iid))
        except (TypeError, ValueError):
            return rows
        after = [r for r in rows if (r["noteable_type"], r["noteable_iid"]) > mark]
        return after + [r for r in rows if r not in after]

    def _served(self, cand: Candidate) -> None:
        self.store.save_cursor(
            cand.project_id,
            DRAIN_CURSOR,
            json.dumps([cand.noteable_type, cand.noteable_iid]),
        )

    def _drain_pass(self, project_id: int, totals: dict[str, int]) -> None:
        held: set[tuple[str, int]] = set()
        gated, covered = self._coverage(project_id)
        for row in self._lanes_in_turn(project_id):
            if self.stop:
                return
            cand = _cand(row)
            if (cand.project_id, cand.note_id) in self._dry_settled:
                continue  # a dry run cannot delete durable queue rows
            thread = (cand.noteable_type, cand.noteable_iid)
            if thread in held:
                continue
            if gated and (
                covered is None or covered < cand.event_created_at + RELEASE_MARGIN
            ):
                # Not yet covered by a complete sweep: an earlier note of this
                # thread may still be undiscovered. Hold the lane, in note order.
                held.add(thread)
                continue
            if self.store.get(cand.project_id, cand.note_id) is not None:
                self.store.unqueue(cand.project_id, cand.note_id)
                continue
            totals["candidates"] += 1
            try:
                outcome = self.handle(cand, cand.origin)
            except (BudgetExceeded, SendNotStarted):
                raise
            except Pending as why:
                # Keep later notes of this thread for a later poll, in note order.
                held.add(thread)
                self._served(cand)
                self.log(
                    "pending",
                    project=cand.project_id,
                    note=cand.note_id,
                    reason=str(why),
                )
                continue
            except GitLabError as exc:
                held.add(thread)
                self._served(cand)
                totals["errors"] += 1
                self.log(
                    "candidate-error",
                    project=cand.project_id,
                    note=cand.note_id,
                    status=exc.status,
                    error=str(exc),
                )
                if exc.status == 429 or (exc.status or 0) >= 500:
                    raise
                continue
            self._served(cand)
            totals[outcome] += 1

    def _reject(self, cand: Candidate, rej: Rejected, origin: str) -> None:
        fields: dict[str, Any] = {
            "project": cand.project_id,
            "note": cand.note_id,
            "reason": rej.reason,
            "origin": origin,
        }
        if rej.reply:
            fields["reply"] = rej.reply
        self.log("rejected" if rej.status == "rejected" else rej.status, **fields)
        if self.dry_run:
            self.store.unqueue(cand.project_id, cand.note_id)
            self._dry_settled.add((cand.project_id, cand.note_id))
            print(
                f"skip p{cand.project_id} note {cand.note_id}: {rej.reason}",
                file=self.out,
            )
            return
        self.store.record(
            cand.project_id,
            cand.note_id,
            cand.noteable_type,
            cand.noteable_iid,
            rej.status,
            reason=rej.reason,
        )
        self._queue_reply(cand, rej)

    def _queue_reply(self, cand: Candidate, rej: Rejected) -> None:
        """Queue a fixed reply for khr-publisher, for a rejection the author can fix.

        Written through the staging helpers (host-owned anchor, no links
        followed, temp file plus rename). A failure is logged and never stops
        intake: the rejection itself is already recorded.
        """
        if rej.status != "rejected" or rej.reason not in REPLY_REASONS:
            return
        self._queue(
            cand.project_id,
            cand.noteable_type,
            cand.noteable_iid,
            cand.note_id,
            rej.reason,
            f"p{cand.project_id}-n{cand.note_id}.json",
        )

    def _queue_ack(
        self, project_id: int, noteable_type: str, iid: int, note_id: int
    ) -> None:
        """Queue the acknowledgement of a request that was just injected.

        khr-publisher posts it once, in the install's ``ackStyle`` (the source
        bot's status note at "queued", an "eyes" award, or both), so the author
        knows the bot saw the tag. It is not an answer: the job's own reply
        follows. Only live injections get one; nothing is queued without
        ``replyGroupDir``.
        """
        if self._queue(
            project_id,
            noteable_type,
            iid,
            note_id,
            ACK_REASON,
            f"p{project_id}-n{note_id}-ack.json",
        ):
            self.store.set_ack_state(project_id, note_id, "queued")

    def _report_started(self) -> None:
        """Queue "running" once for each acknowledged request the worker started.

        The worker's ``prepare_job.py`` writes ``targets.json`` in the job
        directory that intake staged. Only its presence is read (``lstat``, no
        link followed); the file is never opened. A request whose job never
        starts stays at "queued".
        """
        if self.config.reply_group_dir is None:
            return
        for row in self.store.ack_rows("queued"):
            if self.stop:
                return
            try:
                st = os.lstat(self.config.jobs_dir / row["job_id"] / "targets.json")
            except (OSError, TypeError, ValueError):
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            if self._queue(
                row["project_id"],
                row["noteable_type"],
                row["noteable_iid"],
                row["note_id"],
                RUNNING_REASON,
                f"p{row['project_id']}-n{row['note_id']}-running.json",
            ):
                self.store.set_ack_state(row["project_id"], row["note_id"], "running")

    # -- the stalled-job watchdog --

    def _watch(self) -> None:
        """Resume, then give up, injected jobs that stopped without an outcome.

        Never in a dry run. Each job is decided on fresh evidence
        (``watchdog.py``); a resume is reserved in the state before its line is
        sent and is never sent twice. A failure here is logged and never stops
        the poll.
        """
        for row in self.store.stall_reply_rows():
            self._queue_stalled(row)  # also when the watchdog was turned off since
        if self.config.stall_minutes <= 0:
            return
        for row in self.store.watch_rows():
            if self.stop:
                return
            try:
                self._watch_one(row)
            except (OSError, sqlite3.Error, StateError, ValueError) as exc:
                self.log(
                    "watch-error",
                    project=row["project_id"],
                    note=row["note_id"],
                    job=row["job_id"],
                    error=type(exc).__name__,
                )

    def _thread_of(self, row: Any) -> str:
        kind = "issue" if row["noteable_type"] == "Issue" else "mr"
        return thread_id(row["project_id"], kind, row["noteable_iid"])

    def _watch_one(self, row: Any) -> None:
        cfg = self.config
        pid, nid, job = row["project_id"], row["note_id"], row["job_id"]
        thread = self._thread_of(row)
        if row["resume_state"] == "intent":
            # An interrupted resume: settle it from the inbound.db, never resend.
            at = _maybe_ts(row["resume_at"])
            ok = (
                bool(row["resume_token"])
                and at is not None
                and self.confirmer.found(row["resume_token"], thread, at)
            )
            self.store.settle_resume(pid, nid, "confirmed" if ok else "uncertain")
            self.log("resume-settled", project=pid, note=nid, job=job, confirmed=ok)
            return
        now = self.now()
        act = watchdog.probe_job(cfg.group_dir, cfg.jobs_parts, job, self.uid, now)
        if act.finished or act.missing or act.busy:
            return
        job_last = act.last  # the job's own files, before the session evidence
        sessions, _ = self.confirmer.route(thread)
        watchdog.probe_sessions(cfg.data_dir, cfg.agent_group_id, sessions, act, now)
        if act.busy:
            return
        resumed_at = None
        if row["resume_state"] in ("confirmed", "uncertain"):
            resumed_at = _maybe_ts(row["resume_at"])
            act.saw(resumed_at, now)  # a line that may have arrived
        if act.last is None:
            return  # no usable evidence (every time in the future)
        idle = now - act.last
        # The last turn ended on a temporary model failure, and nothing happened
        # after it: not the job's own files, not a later resume line.
        failed = act.model_error
        model = (
            cfg.max_model_waits > 0
            and failed is not None
            and (job_last is None or job_last <= failed)
            and (resumed_at is None or resumed_at <= failed)
        )
        waits = row["model_waits"]
        if model and waits < cfg.max_model_waits:
            if idle >= watchdog.model_wait(waits):
                self._resume(row, thread, int(idle.total_seconds()), "model")
            return
        if model:
            # Every model wait is used: give up after one more backoff.
            if idle < watchdog.model_wait(waits):
                return
        else:
            if idle < timedelta(minutes=cfg.stall_minutes):
                return  # recent
            if row["resume_count"] - waits < cfg.max_resumes:
                self._resume(row, thread, int(idle.total_seconds()), "stall")
                return
        if self.store.mark_stalled(
            pid, nid, now_iso(), reply=cfg.reply_group_dir is not None
        ):
            self.log(
                "stalled",
                project=pid,
                note=nid,
                job=job,
                resumes=row["resume_count"],
                modelWaits=waits,
                modelFailure=bool(model),
                idleSeconds=int(idle.total_seconds()),
            )
            fresh = self.store.get(pid, nid)
            if fresh is not None and fresh["stall_reply_state"] == "pending":
                self._queue_stalled(fresh)

    def _resume(self, row: Any, thread: str, idle: int, kind: str) -> None:
        cfg = self.config
        pid, nid, job = row["project_id"], row["note_id"], row["job_id"]
        token = secrets.token_hex(16)
        at = self.now()
        if not self.store.reserve_resume(
            pid, nid, token, at.isoformat(), row["resume_count"], kind
        ):
            return
        if kind == "model":
            n = row["model_waits"] + 1
            why = (
                f"The last turn of this job ended on a temporary model failure "
                f"(rate limit or outage); intake waited and tries again (model wait "
                f"{n} of {cfg.max_model_waits})."
            )
        else:
            n = row["resume_count"] - row["model_waits"] + 1
            why = (
                f"The last turn of this job ended before the job was finished "
                f"(resume {n} of {cfg.max_resumes})."
            )
        text = (
            f"/khr-implement job={job} resume\n\n"
            f"{why} Continue the job from its current "
            f"state, as the workflow says for a resume line.\n"
            f"{token_line(token)}"
        )
        to = {
            "channelType": cfg.channel_type,
            "platformId": cfg.platform_id,
            "threadId": thread,
        }
        try:
            assert self.sender is not None
            self.sender(text, to)
        except SendNotStarted as exc:
            self.store.settle_resume(pid, nid, "not-sent")
            self.log("resume-not-sent", project=pid, note=nid, job=job, error=str(exc))
            return
        except OSError as exc:
            # Part of the line may have gone out: the attempt counts, never resent.
            self.store.settle_resume(pid, nid, "uncertain")
            self.log(
                "resume-uncertain",
                project=pid,
                note=nid,
                job=job,
                error=type(exc).__name__,
            )
            return
        ok = self.confirmer.confirmed(token, thread, at, cfg.confirm_timeout)
        self.store.settle_resume(pid, nid, "confirmed" if ok else "uncertain")
        self.log(
            "resumed" if ok else "resume-uncertain",
            project=pid,
            note=nid,
            job=job,
            kind=kind,
            resume=n,
            idleSeconds=idle,
        )

    def _queue_stalled(self, row: Any) -> None:
        if self._queue(
            row["project_id"],
            row["noteable_type"],
            row["noteable_iid"],
            row["note_id"],
            STALLED_REASON,
            f"p{row['project_id']}-n{row['note_id']}-stalled.json",
        ):
            self.store.set_stall_reply_state(
                row["project_id"], row["note_id"], "queued"
            )

    def _queue(
        self,
        project_id: int,
        noteable_type: str,
        iid: int,
        note_id: int,
        reason: str,
        name: str,
    ) -> bool:
        """Write one ``khr-reply-request/1`` file; False when nothing was queued."""
        anchor = self.config.reply_group_dir
        if anchor is None or self.dry_run:
            return False
        doc = {
            "schema": "khr-reply-request/1",
            "projectId": project_id,
            "noteableType": "issue" if noteable_type == "Issue" else "mr",
            "noteableIid": iid,
            "noteId": note_id,
            "reason": reason,
        }
        try:
            with staging.job_dir(anchor, (), "replies", self.uid) as fd:
                staging.write_at(fd, name, json.dumps(doc, sort_keys=True) + "\n")
        except (staging.UnsafePath, OSError) as exc:
            self.log(
                "reply-queue-error",
                project=project_id,
                note=note_id,
                error=str(exc)[:200],
            )
            return False
        self.log("reply-queued", project=project_id, note=note_id, reason=reason)
        return True

    def handle(self, cand: Candidate, origin: str = "test") -> str:
        """Resolve, gate, stage and inject one candidate. Returns a totals key."""
        try:
            req = self.resolve(cand)
        except Rejected as rej:
            self._reject(cand, rej, origin)
            return "rejected"
        req.finish()
        if self.dry_run:
            self.store.unqueue(cand.project_id, cand.note_id)
            self._dry_settled.add((cand.project_id, cand.note_id))
            self.would_inject.append(req.job)
            print(
                f"would stage {self.config.jobs_dir / req.job} and send to thread {req.thread}",
                file=self.out,
            )
            return "injected"
        return self.inject(req, origin)

    # -- resolve + gate --

    def _user(self, user_id: int) -> dict[str, Any]:
        if user_id not in self._users:
            user = self.gl.get(f"/api/v4/users/{user_id}")
            if not isinstance(user, dict) or user.get("id") != user_id:
                raise GitLabError("user identity mismatch")
            self._users[user_id] = user
        return self._users[user_id]

    def _parent(self, base: str, cand: Candidate) -> dict[str, Any]:
        """The issue or MR. No access is not deletion: hold, never terminal.

        GitLab answers 404 for "no access" as well as for "not there", and
        401 or 403 when a token is swapped or a project turns private. So a
        parent that cannot be read makes the source unavailable: the request
        stays queued, the lane is held, and a later poll tries again.
        """
        try:
            noteable = self.gl.get(base)
        except GitLabError as exc:
            if exc.status in UNAVAILABLE:
                self.log(
                    "source-unavailable",
                    project=cand.project_id,
                    note=cand.note_id,
                    status=exc.status,
                )
                raise Pending(f"source-unavailable (HTTP {exc.status})") from None
            raise
        if (
            not isinstance(noteable, dict)
            or noteable.get("project_id") != cand.project_id
            or noteable.get("iid") != cand.noteable_iid
        ):
            raise GitLabError("issue or merge request identity mismatch")
        return noteable

    def _exact_note(self, base: str, cand: Candidate) -> dict[str, Any]:
        """The trigger note by id.

        A 404 proves deletion only while the issue or MR is readable: the
        parent is read again at once, and an unreadable parent holds instead.
        """
        note_id = cand.note_id
        try:
            note = self.gl.get(f"{base}/notes/{note_id}")
        except GitLabError as exc:
            if exc.status != 404:
                raise
            self._parent(base, cand)  # raises Pending when access is gone
            raise Rejected("deleted", "superseded") from None
        if not isinstance(note, dict) or note.get("id") != note_id:
            raise GitLabError("note identity mismatch")
        return note

    def _discussions(self, cand: Candidate, base: str) -> list[dict[str, Any]]:
        """Read a stable discussion snapshot, resuming across polls.

        Pages are numbered by offset, so a discussion deleted from a page
        already read moves a later one up onto it, and that one is missed.
        So a snapshot counts only when two consecutive complete traversals
        list the same discussion ids in the same order. Only discussions that
        hold a note with id <= the trigger count (``_evidence``): comments
        added after the trigger are not part of its snapshot, so they never
        cause a mismatch, while a missed earlier discussion still does. Each
        page is saved as it is read, with the previous traversal's evidence,
        so a hold survives a restart. A first traversal goes straight on to
        the second, within the page budget; a mismatch holds the lane until
        the next poll.
        """
        key = (cand.project_id, cand.note_id)
        page, blob, previous = self.store.snapshot_progress(*key)
        if previous is not None and not previous.startswith("{"):
            previous = None  # the older, unfiltered form: no evidence
        found: dict[str, dict[str, Any]] = {
            str(d.get("id")): d for d in json.loads(blob)
        }
        if page == 0:
            # Complete only with evidence: the saved ids of the matching
            # traversal. A row without it (an older state file) starts over.
            if previous is not None and previous == _evidence(found, cand.note_id):
                return list(found.values())
            page, found, previous = 1, {}, None
            self.store.save_snapshot_progress(*key, 1, "[]", None)
        fetched = 0
        while True:
            if fetched >= self.config.snapshot_pages:
                raise Pending(f"snapshot continues at page {page}")
            items, next_page = self.gl.page(f"{base}/discussions", None, page)
            for d in items:
                if isinstance(d, dict):
                    # A page shift can repeat a discussion: the latest copy wins.
                    found[str(d.get("id"))] = d
            fetched += 1
            if next_page:
                page = next_page
                self.store.save_snapshot_progress(
                    *key, page, json.dumps(list(found.values())), previous
                )
                continue
            ids = _evidence(found, cand.note_id)
            if previous is not None and previous == ids:
                self.store.save_snapshot_progress(
                    *key, 0, json.dumps(list(found.values())), previous
                )
                return list(found.values())
            changed = previous is not None
            # Start the next traversal; this one is what it must match.
            previous, page, found = ids, 1, {}
            self.store.save_snapshot_progress(*key, 1, "[]", previous)
            if changed:
                self.log(
                    "snapshot-unstable", project=cand.project_id, note=cand.note_id
                )
                raise Pending("discussions changed between traversals; rescanning")

    def _earlier_unseen(
        self, cand: Candidate, discussions: list[dict[str, Any]]
    ) -> list[Candidate]:
        """Earlier notes on this thread that may be requests and have no state row.

        The same pre-checks as a to-do candidate (the thread, the boundary),
        plus the cheap note-level ones: not a system note, not the bot's own,
        and a mention of the account outside code and quotes. Each one is
        queued and then passes every gate in ``resolve`` like any candidate.
        """
        out: list[Candidate] = []
        for d in discussions:
            for n in d.get("notes") or []:
                nid = n.get("id")
                if type(nid) is not int or nid >= cand.note_id or n.get("system"):
                    continue
                if (n.get("author") or {}).get("id") == self.config.user_id:
                    continue
                try:
                    created = parse_ts(n.get("created_at"))
                except (TypeError, ValueError):
                    continue
                if created < self.boundary:
                    continue
                if (
                    self.store.get(cand.project_id, nid) is not None
                    or (cand.project_id, nid) in self._dry_settled
                ):
                    continue
                body = n.get("body") or ""
                if (
                    parse_mention(body, self.config.username, self.config.model_aliases)
                    is None
                ):
                    continue
                out.append(
                    Candidate(
                        cand.project_id,
                        cand.noteable_type,
                        cand.noteable_iid,
                        nid,
                        created,
                        f"snapshot:{cand.note_id}",
                    )
                )
        return sorted(out, key=lambda c: c.note_id)

    def resolve(self, cand: Candidate) -> Request:
        if cand.event_created_at < self.boundary:
            raise Rejected("historical")
        if cand.noteable_type not in ("Issue", "MergeRequest"):
            raise Rejected("unsupported-source")
        kind = "issue" if cand.noteable_type == "Issue" else "mr"
        noun = "issues" if kind == "issue" else "merge_requests"
        base = f"/api/v4/projects/{cand.project_id}/{noun}/{cand.noteable_iid}"
        noteable = self._parent(base, cand)
        # The gate: always the exactly re-read note, never the event's actor.
        note = self._exact_note(base, cand)
        if note.get("system"):
            raise Rejected("system-note")
        try:
            created = parse_ts(note.get("created_at"))
        except (TypeError, ValueError):
            raise Rejected("bad-created-at") from None
        if created < self.boundary:
            raise Rejected("historical")
        author = note.get("author") or {}
        author_id = author.get("id")
        if type(author_id) is not int:
            raise Rejected("no-author")
        if author_id == self.config.user_id:
            raise Rejected("self")
        if self._user(author_id).get("bot"):
            raise Rejected("bot-author")
        allowed = self.config.allow_author_ids
        if allowed is not None and author_id not in allowed:
            raise Rejected("unauthorized")
        body = note.get("body") or ""
        mention = parse_mention(body, self.config.username, self.config.model_aliases)
        if mention is None:
            raise Rejected("no-mention")
        if mention.rejected:
            raise Rejected(mention.rejected)
        if mention.model is not None:
            # Valid syntax, deliberately refused until a per-job model exists.
            raise Rejected("model-override-unsupported", reply=MODEL_OVERRIDE_REPLY)

        discussions = self._discussions(cand, base)
        located = [
            (d, n)
            for d in discussions
            for n in (d.get("notes") or [])
            if n.get("id") == cand.note_id
        ]
        if len(located) != 1:
            # The note exists (read above), so the listing is inconsistent:
            # pages moved while we read them. Start the snapshot again later.
            self.store.clear_snapshot_progress(cand.project_id, cand.note_id)
            raise Pending("trigger missing from the discussion snapshot")
        discussion, _ = located[0]
        missed = self._earlier_unseen(cand, discussions)
        if missed:
            # The to-do lists can skip an entry (pages are numbered by offset,
            # and a to-do completed on page 1 moves the next one up). The
            # snapshot cannot: queue every earlier request on this thread that
            # intake has never seen, and run them first, in note-id order.
            self.store.enqueue(missed)
            self._found_earlier = True
            self.log(
                "snapshot-found-earlier",
                project=cand.project_id,
                note=cand.note_id,
                earlier=[c.note_id for c in missed],
            )
            raise Pending("earlier requests on this thread are not settled yet")

        hunk = None
        position = position_of(note) if kind == "mr" else None
        if position:
            try:
                diffs = list(
                    self.gl.paged(f"{base}/diffs", max_pages=self.config.snapshot_pages)
                )
                hunk = find_hunk(diffs, position)
            except BudgetExceeded:
                raise
            except GitLabError as exc:
                if exc.status is not None:
                    raise
                self.log("hunk-skipped", project=cand.project_id, note=cand.note_id)
        preceding, budget = split_budget(mention.context)
        return Request(
            cand=cand,
            kind=kind,
            noteable_path=base,
            discussion_id=str(discussion.get("id")),
            note=note,
            command=mention.command or "",
            preceding_text=preceding,
            reference=reference_context(kind, noteable, note, hunk, max_chars=budget),
            snapshot=snapshot(discussions, cand.note_id),
            body_sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
            gitlab_url=self.config.gitlab_url,
            account=self.config.account,
            publishing=self.config.reply_group_dir is not None,
        )

    # -- stage + inject + confirm --

    def _unchanged(self, req: Request) -> str | None:
        """Re-read the note just before injection. Returns a supersede reason."""
        try:
            note = self._exact_note(req.noteable_path, req.cand)
        except Rejected:
            return "deleted"
        body = note.get("body") or ""
        if hashlib.sha256(body.encode("utf-8")).hexdigest() != req.body_sha256:
            return "edited"
        if (note.get("author") or {}).get("id") != req.note["author"]["id"]:
            return "author-changed"
        return None

    def _needs_operator(self, c: Candidate, job: str, reason: str) -> str:
        self.store.set_status(c.project_id, c.note_id, "needs-operator", reason=reason)
        self.log(
            "needs-operator",
            project=c.project_id,
            note=c.note_id,
            job=job,
            reason=reason,
        )
        return "errors"

    def inject(self, req: Request, origin: str) -> str:
        c = req.cand
        cfg = self.config
        changed = self._unchanged(req)
        if changed:
            self._reject(c, Rejected(changed, "superseded"), origin)
            return "rejected"
        # 1. Intent first. The key stays queued until a final status.
        self.store.record(
            c.project_id,
            c.note_id,
            c.noteable_type,
            c.noteable_iid,
            "intent",
            job_id=req.job,
            data_sha256=req.data_sha256(),
            injection_id=req.injection_id,
        )
        intent_at = self.now()
        self.log(
            "intent", project=c.project_id, note=c.note_id, job=req.job, origin=origin
        )
        # 2. Stage, never following a link. Nothing is sent yet.
        try:
            staging.stage(cfg.group_dir, cfg.jobs_parts, req.job, req.files, self.uid)
        except staging.AlreadyStaged:
            return self._needs_operator(
                c, req.job, "job already staged outside this state"
            )
        except staging.UnsafePath as exc:
            return self._needs_operator(c, req.job, f"unsafe staging path: {exc}")
        except OSError as exc:
            # Nothing was sent: retry later. Hold the lane meanwhile, so a
            # later note of this issue or MR never runs before this one.
            self.store.delete_intent(c.project_id, c.note_id)
            self.log(
                "stage-failed",
                project=c.project_id,
                note=c.note_id,
                job=req.job,
                error=type(exc).__name__,
            )
            raise Pending(f"staging failed: {type(exc).__name__}") from None
        # 3. Send.
        to = {
            "channelType": cfg.channel_type,
            "platformId": cfg.platform_id,
            "threadId": req.thread,
        }
        try:
            assert self.sender is not None
            self.sender(req.message(), to)
        except SendNotStarted as exc:
            self.store.delete_intent(c.project_id, c.note_id)
            self.log(
                "send-not-started",
                project=c.project_id,
                note=c.note_id,
                job=req.job,
                error=str(exc),
            )
            raise
        except OSError as exc:
            # Part of the line may have gone out. Never resend it automatically.
            return self._needs_operator(
                c, req.job, f"send failed: {type(exc).__name__}"
            )
        # 4. Confirm in the session's inbound.db before calling it injected.
        if not self.confirmer.confirmed(
            req.injection_id, req.thread, intent_at, cfg.confirm_timeout
        ):
            return self._needs_operator(
                c, req.job, "sent but not confirmed in the session inbound.db"
            )
        try:
            staging.mark_injected(
                cfg.group_dir, cfg.jobs_parts, req.job, now_iso(), self.uid
            )
        except OSError as exc:
            self.log(
                "marker-failed",
                project=c.project_id,
                job=req.job,
                error=type(exc).__name__,
            )
        # The acknowledgement is owed in the same transaction as "injected",
        # so a crash or a failed queue write never loses it (drained each poll).
        self.store.set_status(
            c.project_id,
            c.note_id,
            "injected",
            ack_state="pending" if cfg.reply_group_dir is not None else None,
        )
        self.log(
            "injected",
            project=c.project_id,
            note=c.note_id,
            job=req.job,
            thread=req.thread,
            origin=origin,
        )
        self._queue_ack(c.project_id, c.noteable_type, c.noteable_iid, c.note_id)
        return "injected"


# --- commands ----------------------------------------------------------------------


def build(
    config: Config, store: Store, sender: Sender | None, log, out, transport=None
) -> Intake:
    gl = ReadOnlyGitLab(config.gitlab_url, transport=transport)
    source = TodoSource(
        gl,
        max_pages=config.max_pages,
        done_interval_seconds=config.done_interval,
        log=log,
    )
    return Intake(config, gl, store, [source], sender, log, out)


def cmd_poll(
    config: Config, args: argparse.Namespace, out: TextIO, log, transport=None
) -> int:
    if args.dry_run:
        store = Store(config.state_dir, readonly=True)
        try:
            intake = build(config, store, None, log, out, transport)
            totals = intake.poll_once()
        finally:
            store.close()
        print(
            f"dry run: {len(intake.would_inject)} would be injected; nothing written or sent",
            file=out,
        )
        return 1 if totals["errors"] else 0
    with instance_lock(config.state_dir):
        store = Store(config.state_dir)
        try:
            intake = build(
                config, store, socket_sender(config.cli_socket), log, out, transport
            )
            if args.once:
                totals = intake.poll_once()
                log("poll-done", **totals)
                return 1 if totals["errors"] else 0
            return daemon(intake, config, log)
        finally:
            store.close()


def daemon(intake: Intake, config: Config, log) -> int:
    def stop(signum: int, _frame: Any) -> None:
        intake.stop = True
        log("stopping", signal=signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    failures = 0
    log("started", projects=len(config.projects), interval=config.interval)
    while not intake.stop:
        delay = config.interval
        try:
            totals = intake.poll_once()
            log("poll-done", **totals)
            failures = 0
        except (StateError, ConfigError, ReadOnlyError) as exc:
            log("fatal", error=str(exc))
            return 2
        except (GitLabError, SendNotStarted) as exc:
            failures += 1
            delay = min(MAX_BACKOFF, config.interval * 2 ** min(failures, 6))
            retry = getattr(exc, "retry_after", None)
            if retry is not None:
                delay = max(delay, min(retry, 3600))
            log(
                "poll-failed",
                error=str(exc),
                status=getattr(exc, "status", None),
                backoff=delay,
            )
        deadline = time.monotonic() + delay * random.uniform(0.8, 1.2)
        while not intake.stop and time.monotonic() < deadline:
            time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
    log("stopped")
    return 0


def cmd_import(
    config: Config, args: argparse.Namespace, out: TextIO, root: Path | None
) -> int:
    manifest = Path(args.manifest)
    check_outside_repo(manifest, "the manifest", root)
    raw = manifest.read_bytes()
    doc = handover.validate(raw, config.account, config.activation_after)
    with instance_lock(config.state_dir):
        store = Store(config.state_dir)
        try:
            counts = handover.apply(store, doc)
        finally:
            store.close()
    print(
        json.dumps({"imported": str(manifest.name), **counts}, sort_keys=True), file=out
    )
    return 0


UNVERIFIED = "recorded by source; state unverified"


def source_publications(store: Store) -> dict[str, Any]:
    """The source bot's open Draft MRs and unpushed work. Listed only, never acted on."""
    rows = [
        dict(r)
        for r in store.db.execute(
            "SELECT job_id, project_id, repository, topic_branch, target_branch, "
            "committed_sha, pushed, merge_request_iid, status FROM source_publications "
            "ORDER BY job_id, project_id, repository"
        )
    ]
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        r["pushed"] = bool(r["pushed"])
    return {
        "counts": counts,
        "draftMergeRequests": [
            {**r, "note": UNVERIFIED} for r in rows if r["status"] == "mr-open"
        ],
        "unpushed": [
            {**r, "note": UNVERIFIED}
            for r in rows
            if r["status"] == "unpushed" or not r["pushed"]
        ],
    }


def cmd_status(config: Config, out: TextIO) -> int:
    store = Store(config.state_dir, readonly=True)
    try:
        polls: dict[str, Any] = {}
        for row in store.poll_rows():
            if row["scan"] == "project":
                polls[str(row["project_id"])] = {
                    "lastOk": row["last_ok"],
                    "lastError": row["last_error"],
                    "failures": row["failures"],
                    "retryAfter": row["retry_after"],
                }
        report = {
            "activationAfter": store.meta("activation_after"),
            "counts": store.counts(),
            "queued": store.queue_size(),
            "lastPoll": polls,
            "needsOperator": [
                {
                    k: r[k]
                    for k in ("project_id", "note_id", "job_id", "reason", "updated_at")
                }
                for r in store.by_status("needs-operator")
            ],
            "handoverOpen": [
                {
                    k: r[k]
                    for k in (
                        "project_id",
                        "note_id",
                        "noteable_type",
                        "noteable_iid",
                        "job_id",
                        "handover_state",
                    )
                }
                for r in store.by_status("handover-open")
            ],
            "handoverImports": [
                dict(r)
                for r in store.db.execute(
                    "SELECT state_sha256, deployment_id, exported_at, imported_at, requests "
                    "FROM handover_imports ORDER BY imported_at"
                )
            ],
            "sourcePublications": source_publications(store),
            "pendingReplies": store.db.execute(
                "SELECT COUNT(*) FROM pending_replies"
            ).fetchone()[0],
            "watchdog": store.watch_summary(),
        }
    finally:
        store.close()
    print(json.dumps(report, indent=2, sort_keys=True), file=out)
    return 0


def cmd_dismiss(config: Config, args: argparse.Namespace, out: TextIO) -> int:
    with instance_lock(config.state_dir):
        store = Store(config.state_dir)
        try:
            row = store.get(args.project_id, args.note_id)
            if row is None or row["status"] != "needs-operator":
                print("no needs-operator item with that key", file=out)
                return 1
            store.set_status(
                args.project_id,
                args.note_id,
                "dismissed",
                reason=f"dismissed by operator: {args.reason}"[:300],
            )
            print(
                json.dumps(
                    row_dict(store.get(args.project_id, args.note_id)), sort_keys=True
                ),
                file=out,
            )
        finally:
            store.close()
    return 0


def main(
    argv: list[str] | None = None,
    out: TextIO = sys.stdout,
    err: TextIO = sys.stderr,
    root: Path | None = None,
    transport=None,
) -> int:
    os.umask(0o077)
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--config", required=True, help="install-local JSON config, outside the repo"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("poll", help="poll GitLab and inject new requests")
    p.add_argument("--once", action="store_true", help="one poll, then exit")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="list what would be injected; write and send nothing (implies --once)",
    )
    i = sub.add_parser("import-handled", help="load the source bot's handover manifest")
    i.add_argument("--manifest", required=True)
    sub.add_parser("status", help="counts, last poll per project, open items")
    d = sub.add_parser(
        "dismiss", help="close a needs-operator item after checking its thread"
    )
    d.add_argument("--project-id", type=int, required=True)
    d.add_argument("--note-id", type=int, required=True)
    d.add_argument("--reason", default="checked")
    args = ap.parse_args(argv)
    log = make_logger(err)
    root = root if root is not None else repo_root()
    try:
        config = load_config(Path(args.config).expanduser(), root)
        if args.cmd == "poll":
            # Before anything else: never read GitLab around the gateway.
            require_gateway(os.environ, config.gitlab_url, direct=config.direct_gitlab)
            return cmd_poll(config, args, out, log, transport)
        if args.cmd == "import-handled":
            return cmd_import(config, args, out, root)
        if args.cmd == "status":
            return cmd_status(config, out)
        return cmd_dismiss(config, args, out)
    except (ConfigError, StateError, handover.ManifestError, ReadOnlyError) as exc:
        log("refused", cmd=args.cmd, error=str(exc))
        return 2
    except (GitLabError, SendNotStarted) as exc:
        log("failed", cmd=args.cmd, error=str(exc), status=getattr(exc, "status", None))
        return 1


if __name__ == "__main__":
    sys.exit(main())
