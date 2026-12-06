"""khr live intake, watch-only: find new bot requests on GitLab and inject them.

    python3 -I intake.py --config <install-local config.json> poll --once [--dry-run]
    python3 -I intake.py --config <config> poll            # daemon loop
    python3 -I intake.py --config <config> import-handled --manifest <handover.json>
    python3 -I intake.py --config <config> status
    python3 -I intake.py --config <config> dismiss --project-id P --note-id N

A host-side operator process, not an agent. It reads GitLab with GET only,
through the install's credential gateway, and never writes to GitLab: it does
not mark to-dos done and posts nothing.

One poll, for each configured project:

    source -> resolve -> gate -> stage -> inject

- source: candidate notes from an ``EventSource`` (today: the to-do list);
- resolve: re-read the note from its issue or MR discussions;
- gate: the bounded-context rules in container/spines/khr/PORT.md;
- stage: write the job inputs into the agent group's jobs directory;
- inject: send one routed line over the install's CLI socket.

Every request is keyed by ``(project_id, note_id)`` and injected at most once,
even across crashes: the intent is committed before staging, and ``injected``
after the send. A leftover intent becomes ``needs-operator``, never a resend.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import signal
import socket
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
from context import find_hunk, position_of, reference_context, snapshot
from gitlab_read import BudgetExceeded, GitLabError, ReadOnlyError, ReadOnlyGitLab
from mention import DEFAULT_MODEL_ALIASES, parse_mention
from sources import Candidate, EventSource, TodoSource, parse_ts
from state import StateError, Store, instance_lock, now_iso, row_dict

DEFAULT_INTERVAL = 15
MAX_BACKOFF = 900
_CONFIG_KEYS = {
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
    "intervalSeconds",
    "maxRequestsPerProject",
    "maxPagesPerScan",
    "doneIntervalSeconds",
    "modelAliases",
}


class ConfigError(ValueError):
    pass


class SendNotStarted(OSError):
    """The socket could not be reached: nothing was sent."""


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
    data, which the checkout's .gitignore excludes and the agent mounts.
    """
    if root is None:
        return
    resolved = path.resolve()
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
    interval: float = DEFAULT_INTERVAL
    max_requests: int = 200
    max_pages: int = 5
    done_interval: int = DEFAULT_INTERVAL
    model_aliases: frozenset[str] = DEFAULT_MODEL_ALIASES
    raw_activation: str = ""

    @property
    def account(self) -> dict[str, Any]:
        return {"username": self.username, "userId": self.user_id}


def _pos_int(doc: dict[str, Any], key: str, default: int) -> int:
    value = doc.get(key, default)
    if type(value) is not int or value <= 0:
        raise ConfigError(f"{key} must be a positive integer")
    return value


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
    for key in ("channelType", "platformId", "cliSocket", "stateDir", "jobsDir"):
        if not isinstance(doc[key], str) or not doc[key]:
            raise ConfigError(f"{key} must be a non-empty string")
    state_dir = Path(doc["stateDir"]).expanduser()
    jobs_dir = Path(doc["jobsDir"]).expanduser()
    check_outside_repo(state_dir, "stateDir", root)
    check_outside_repo(jobs_dir, "jobsDir", root, allow_groups=True)
    aliases = doc.get("modelAliases")
    if aliases is not None and (
        not isinstance(aliases, list)
        or not all(isinstance(a, str) and a for a in aliases)
    ):
        raise ConfigError("modelAliases must be a list of names")
    interval = doc.get("intervalSeconds", DEFAULT_INTERVAL)
    if (
        not isinstance(interval, (int, float))
        or isinstance(interval, bool)
        or interval < 5
    ):
        raise ConfigError("intervalSeconds must be a number >= 5")
    try:
        ReadOnlyGitLab(doc["gitlabUrl"], transport=lambda url: ([], {}))
    except ReadOnlyError as exc:
        raise ConfigError(str(exc)) from None
    return Config(
        gitlab_url=doc["gitlabUrl"],
        username=account["username"],
        user_id=account["userId"],
        projects=list(projects),
        allow_author_ids=allowed,
        activation_after=activation,
        cli_socket=Path(doc["cliSocket"]).expanduser(),
        channel_type=doc["channelType"],
        platform_id=doc["platformId"],
        state_dir=state_dir,
        jobs_dir=jobs_dir,
        interval=float(interval),
        max_requests=_pos_int(doc, "maxRequestsPerProject", 200),
        max_pages=_pos_int(doc, "maxPagesPerScan", 5),
        done_interval=_pos_int(doc, "doneIntervalSeconds", DEFAULT_INTERVAL),
        model_aliases=frozenset(a.lower() for a in aliases)
        if aliases
        else DEFAULT_MODEL_ALIASES,
        raw_activation=str(doc["activationAfter"]),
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


@dataclass
class Request:
    """A request that passed every rule, ready to stage."""

    cand: Candidate
    kind: str
    noteable_path: str
    discussion_id: str
    note: dict[str, Any]
    command: str
    model: str | None
    preceding_text: str
    reference: str
    snapshot: dict[str, Any]
    body_sha256: str = ""
    job: str = ""
    thread: str = ""
    files: dict[str, str] = field(default_factory=dict)

    def finish(self) -> None:
        c = self.cand
        self.job = job_id(c.project_id, self.kind, c.noteable_iid, c.note_id)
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
            "note_api_path": f"{self.noteable_path}/notes/{c.note_id}",
            "note_created_at": self.note["created_at"],
            "author": {
                "id": self.note["author"]["id"],
                "username": self.note["author"].get("username"),
            },
            "body_sha256": self.body_sha256,
            "command": self.command,
            "model": self.model,
            "preceding_text": self.preceding_text,
            "mode": "live-watch-only",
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
            else (f"merge request !{self.cand.noteable_iid}")
        )
        model = f" Model: {self.model}." if self.model else ""
        return (
            f"/khr-implement job={self.job}\n\n"
            f"Live request (watch-only: never publish) from "
            f"@{self.note['author'].get('username')} on project {self.cand.project_id} "
            f"{where}.{model}\n"
            f"The request is in /workspace/agent/jobs/{self.job}/request.json."
        )


class Rejected(Exception):
    def __init__(self, reason: str, status: str = "rejected"):
        super().__init__(reason)
        self.reason = reason
        self.status = status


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
        self._users: dict[int, dict[str, Any]] = {}
        self.boundary = config.activation_after
        self.would_inject: list[str] = []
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
            for row in self.store.reconcile_intents():
                self.log(
                    "needs-operator",
                    project=row["project_id"],
                    note=row["note_id"],
                    job=row["job_id"],
                    reason="interrupted between intent and done",
                )
        self.verify_identity()
        for project_id in self.config.projects:
            if self.stop:
                break
            if not self.dry_run and self._backing_off(project_id):
                continue
            self.gl.set_budget(self.config.max_requests)
            try:
                for source in self.sources:
                    self._project(project_id, source, totals)
                if not self.dry_run:
                    self.store.poll_ok(project_id)
                self.log("poll-ok", project=project_id, requests=self.gl.requests)
            except BudgetExceeded:
                # Progress is saved; the next poll continues.
                self.log("budget-reached", project=project_id)
            except GitLabError as exc:
                totals["errors"] += 1
                self._failed(project_id, exc)
        return totals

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

    def _project(
        self, project_id: int, source: EventSource, totals: dict[str, int]
    ) -> None:
        cands = sorted(
            source.poll(project_id),
            key=lambda c: (c.noteable_type, c.noteable_iid, c.note_id),
        )
        held: set[tuple[str, int]] = set()
        for cand in cands:
            if self.stop:
                return
            thread = (cand.noteable_type, cand.noteable_iid)
            if (
                thread in held
                or self.store.get(cand.project_id, cand.note_id) is not None
            ):
                continue
            totals["candidates"] += 1
            try:
                outcome = self.handle(cand, source.name)
            except (BudgetExceeded, SendNotStarted):
                raise
            except GitLabError as exc:
                if exc.status == 404:
                    self._reject(
                        cand, Rejected("note-not-found", "superseded"), source.name
                    )
                    continue
                # Keep later notes of this thread for a later poll, in note order.
                held.add(thread)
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
            totals[outcome] += 1

    def _reject(self, cand: Candidate, rej: Rejected, source: str) -> None:
        self.log(
            "rejected" if rej.status == "rejected" else rej.status,
            project=cand.project_id,
            note=cand.note_id,
            reason=rej.reason,
            source=source,
            origin=cand.origin,
        )
        if self.dry_run:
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

    def handle(self, cand: Candidate, source: str = "test") -> str:
        """Resolve, gate, stage and inject one candidate. Returns a totals key."""
        try:
            req = self.resolve(cand)
        except Rejected as rej:
            self._reject(cand, rej, source)
            return "rejected"
        req.finish()
        if self.dry_run:
            self.would_inject.append(req.job)
            print(
                f"would stage {self.config.jobs_dir / req.job} and send to thread {req.thread}",
                file=self.out,
            )
            return "injected"
        return self.inject(req, source)

    # -- resolve + gate --

    def _user(self, user_id: int) -> dict[str, Any]:
        if user_id not in self._users:
            user = self.gl.get(f"/api/v4/users/{user_id}")
            if not isinstance(user, dict) or user.get("id") != user_id:
                raise GitLabError("user identity mismatch")
            self._users[user_id] = user
        return self._users[user_id]

    def resolve(self, cand: Candidate) -> Request:
        if cand.event_created_at < self.boundary:
            raise Rejected("historical")
        if cand.noteable_type not in ("Issue", "MergeRequest"):
            raise Rejected("unsupported-source")
        kind = "issue" if cand.noteable_type == "Issue" else "mr"
        noun = "issues" if kind == "issue" else "merge_requests"
        base = f"/api/v4/projects/{cand.project_id}/{noun}/{cand.noteable_iid}"
        noteable = self.gl.get(base)
        if (
            not isinstance(noteable, dict)
            or noteable.get("project_id") != cand.project_id
            or noteable.get("iid") != cand.noteable_iid
        ):
            raise GitLabError("issue or merge request identity mismatch")
        discussions = list(self.gl.paged(f"{base}/discussions"))
        located = [
            (d, n)
            for d in discussions
            for n in (d.get("notes") or [])
            if n.get("id") == cand.note_id
        ]
        if not located:
            raise Rejected("note-not-found", "superseded")
        if len(located) != 1:
            raise Rejected("note-ambiguous")
        discussion, note = located[0]
        # The gate: always the re-fetched note, never the event's actor.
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
        hunk = None
        position = position_of(note) if kind == "mr" else None
        if position:
            try:
                hunk = find_hunk(list(self.gl.paged(f"{base}/diffs")), position)
            except BudgetExceeded:
                raise
            except GitLabError as exc:
                if exc.status is not None:
                    raise
                self.log("hunk-skipped", project=cand.project_id, note=cand.note_id)
        req = Request(
            cand=cand,
            kind=kind,
            noteable_path=base,
            discussion_id=str(discussion.get("id")),
            note=note,
            command=mention.command or "",
            model=mention.model,
            preceding_text=mention.context,
            reference=reference_context(kind, noteable, note, hunk),
            snapshot=snapshot(discussions, cand.note_id),
            body_sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
        )
        return req

    # -- stage + inject --

    def _unchanged(self, req: Request) -> str | None:
        """Re-read the note just before injection. Returns a supersede reason."""
        try:
            note = self.gl.get(f"{req.noteable_path}/notes/{req.cand.note_id}")
        except GitLabError as exc:
            if exc.status == 404:
                return "deleted"
            raise
        if not isinstance(note, dict):
            return "deleted"
        body = note.get("body") or ""
        if hashlib.sha256(body.encode("utf-8")).hexdigest() != req.body_sha256:
            return "edited"
        if (note.get("author") or {}).get("id") != req.note["author"]["id"]:
            return "author-changed"
        return None

    def inject(self, req: Request, source: str) -> str:
        c = req.cand
        changed = self._unchanged(req)
        if changed:
            self._reject(c, Rejected(changed, "superseded"), source)
            return "rejected"
        job_root = self.config.jobs_dir / req.job
        if (job_root / ".injected").exists():
            self.store.record(
                c.project_id,
                c.note_id,
                c.noteable_type,
                c.noteable_iid,
                "needs-operator",
                reason="job already staged outside this state",
                job_id=req.job,
            )
            self.log(
                "needs-operator",
                project=c.project_id,
                note=c.note_id,
                job=req.job,
                reason="job already staged outside this state",
            )
            return "errors"
        # 1. Intent first.
        self.store.record(
            c.project_id,
            c.note_id,
            c.noteable_type,
            c.noteable_iid,
            "intent",
            job_id=req.job,
            data_sha256=req.data_sha256(),
        )
        self.log(
            "intent",
            project=c.project_id,
            note=c.note_id,
            job=req.job,
            source=source,
            origin=c.origin,
        )
        # 2. Stage. Nothing is sent yet, so a failure here can be retried.
        try:
            stage(job_root, req.files)
        except OSError as exc:
            self.store.delete_intent(c.project_id, c.note_id)
            self.log(
                "stage-failed",
                project=c.project_id,
                note=c.note_id,
                job=req.job,
                error=type(exc).__name__,
            )
            return "errors"
        # 3. Send.
        to = {
            "channelType": self.config.channel_type,
            "platformId": self.config.platform_id,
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
            self.store.set_status(
                c.project_id,
                c.note_id,
                "needs-operator",
                reason=f"send failed: {type(exc).__name__}",
            )
            self.log(
                "needs-operator",
                project=c.project_id,
                note=c.note_id,
                job=req.job,
                reason="send failed",
                error=type(exc).__name__,
            )
            return "errors"
        # 4. Done.
        try:
            marker = job_root / ".injected"
            marker.write_text(now_iso() + "\n", encoding="utf-8")
            marker.chmod(0o640)
        except OSError:
            pass
        self.store.set_status(c.project_id, c.note_id, "injected")
        self.log(
            "injected",
            project=c.project_id,
            note=c.note_id,
            job=req.job,
            thread=req.thread,
            source=source,
        )
        return "injected"


def stage(job_root: Path, files: dict[str, str]) -> None:
    job_root.mkdir(parents=True, exist_ok=True, mode=0o750)
    for name, content in files.items():
        path = job_root / name
        tmp = job_root / f".{name}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o640)
        os.replace(tmp, path)


# --- commands ----------------------------------------------------------------------


def build(
    config: Config, store: Store, sender: Sender | None, log, out, transport=None
) -> Intake:
    gl = ReadOnlyGitLab(config.gitlab_url, transport=transport)
    source = TodoSource(
        gl,
        None if sender is None else store,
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
        "unpushed": [r for r in rows if r["status"] == "unpushed" or not r["pushed"]],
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
