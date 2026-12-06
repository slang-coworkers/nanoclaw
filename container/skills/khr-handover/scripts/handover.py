"""Read a backup of the source bot's SQLite state and write a handover manifest.

    python3 handover.py inspect --state PATH
    python3 handover.py export --state PATH --out PATH [--deployment-id ID]
        [--account-username NAME] [--account-id N] [--activation-after TIME]

Host-side operator tool. Run it at cutover, after the source service is drained
and stopped and its state is backed up. It never contacts GitLab and never
writes to the backup.

Reading:

- the backup is copied once into a private temporary directory while it is
  hashed (SHA-256), so the bytes that are parsed are the bytes that are hashed;
- the copy is opened read-only and immutable, and ``PRAGMA integrity_check``
  must return ``ok``;
- the schema must be exactly the one the current source code creates: the same
  tables with the same columns, and only known metadata keys. Anything else is
  refused, with the missing or unknown parts named.

Mapping: every job maps to one manifest state (see SKILL.md). An unknown state,
an unsupported source kind, a malformed job id or an orphan row is an error.
Superseded inbox dispositions become ``superseded`` requests without a job.

Output (``export`` only): a JSON file, mode 0600, written to a temporary file
in the target directory, fsynced, then linked into place. It refuses a path
inside a git checkout and an existing file. The manifest holds ids, states,
branch names, MR iids and reply markers only: never request text, note bodies,
errors, URLs or tokens.

``inspect`` prints a JSON summary with the same rule. Exit codes: 0 success,
2 refusal or problems found.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import urllib.parse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate_manifest import (
    DEPLOYMENT,
    ISSUE_JOB_ID,
    MR_JOB_ID,
    REPLY_MARKER_PATTERN,
    SCHEMA,
    validate,
)

# The exact schema the current source code creates: table -> columns.
EXPECTED_SCHEMA: dict[str, tuple[str, ...]] = {
    "metadata": ("key", "value"),
    "jobs": (
        "source_key",
        "source_kind",
        "todo_id",
        "project_id",
        "issue_iid",
        "author_id",
        "issue_url",
        "command",
        "state",
        "error",
        "result_json",
        "targets_json",
        "author_username",
        "trigger_url",
        "discussion_id",
        "source_created_at",
        "lane_key",
        "change_set_id",
        "source_body_hash",
        "source_reply_completed",
        "created_at",
        "updated_at",
        "model",
        "reasoning_effort",
    ),
    "project_poll_state": (
        "project_id",
        "source_kind",
        "cursor",
        "failures",
        "retry_after",
        "degraded_reason",
        "updated_at",
    ),
    "publications": (
        "source_key",
        "project_id",
        "repository",
        "project_path",
        "target_branch",
        "base_commit",
        "topic_branch",
        "committed_sha",
        "pushed_at",
        "mr_iid",
        "mr_url",
        "source_reply_completed",
        "last_error",
        "terminal_failure",
        "updated_at",
    ),
    "notifications": (
        "source_key",
        "kind",
        "body",
        "marker",
        "state",
        "attempts",
        "last_error",
        "created_at",
        "updated_at",
    ),
    "job_status": (
        "source_key",
        "body",
        "marker",
        "job_status",
        "agent_status",
        "job_root",
        "note_id",
        "revision",
        "sent_revision",
        "delivered_job_status",
        "delivered_agent_status",
        "agent_attempted_at",
        "retry_after",
        "attempts",
        "last_error",
    ),
    "inbox_notifications": (
        "account_id",
        "project_id",
        "todo_id",
        "target_type",
        "target_iid",
        "target_url",
        "action",
        "source_key",
        "disposition",
        "cleanup_state",
        "attempts",
        "retry_after",
        "last_error",
        "created_at",
        "updated_at",
    ),
}
METADATA_KEYS = {"inbox_activation_after", "inbox_account_id", "inbox_deployment_id"}


def _schema_name() -> str:
    canonical = json.dumps(
        {table: sorted(cols) for table, cols in EXPECTED_SCHEMA.items()},
        sort_keys=True,
        separators=(",", ":"),
    )
    return "khrbot-state/" + hashlib.sha256(canonical.encode()).hexdigest()[:12]


SOURCE_SCHEMA = _schema_name()

# Source job state -> manifest state. Anything not listed is an error.
STATE_MAP: dict[str, str] = {
    "complete": "done",
    "failed": "failed",
    "rejected": "rejected",
    "queued": "queued",
    "claimed": "running",
    "preparing": "running",
    "running": "running",
    "publishing": "publish-pending",
}
TERMINAL_STATES = {"complete", "failed", "rejected"}

NOTEABLE_BY_KIND = {
    "issue-note": "Issue",
    "merge-request-discussion-note": "MergeRequest",
}
# "partial" is queued after retryable publication failures and stays after a
# later success; the job then also gets a "complete" or "failed" reply.
NOTIFICATION_KINDS = {"complete", "failed", "rejected", "partial"}
NOTIFICATION_STATES = {"pending", "sent"}
INBOX_DISPOSITIONS = {
    "captured",
    "unresolved",
    "queued",
    "unsupported",
    "description-or-unanchored",
    "historical",
    "not-command",
    "superseded",
    "unauthorized",
}
INBOX_OPEN = {"captured", "unresolved"}

# The job-id forms and the marker pattern are shared with the validator, which
# requires the manifest to carry REPLY_MARKER_PATTERN exactly.
_MARKER_RE = re.compile(REPLY_MARKER_PATTERN)
_SAFE_ID = re.compile(DEPLOYMENT)
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_USERNAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")

MAX_STATE_BYTES = 4 << 30


class HandoverError(Exception):
    """A refusal. The message names ids and parts only, never row text."""


def marker_for(kind: str, job_id: str) -> str:
    """Build a reply marker the way the source bot does."""
    return f"<!-- khrbot:{kind}:{job_id} -->"


# --- reading ---------------------------------------------------------------


def copy_and_hash(state: Path, dest: Path) -> str:
    """Copy ``state`` to ``dest`` (mode 0600) and return the copy's SHA-256."""
    if not state.is_file():
        raise HandoverError(f"state file not found: {state}")
    digest = hashlib.sha256()
    total = 0
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with open(state, "rb") as src, os.fdopen(fd, "wb") as out:
        while chunk := src.read(1 << 20):
            total += len(chunk)
            if total > MAX_STATE_BYTES:
                raise HandoverError("state file is larger than 4 GiB")
            digest.update(chunk)
            out.write(chunk)
    if total == 0:
        raise HandoverError("state file is empty")
    return digest.hexdigest()


def open_readonly(path: Path) -> sqlite3.Connection:
    uri = "file:" + urllib.parse.quote(str(path)) + "?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("PRAGMA integrity_check").fetchall()
    except sqlite3.DatabaseError as exc:
        conn.close()
        raise HandoverError(
            f"state file is not a readable SQLite database: {exc}"
        ) from None
    result = [str(row[0]) for row in rows]
    if result != ["ok"]:
        conn.close()
        raise HandoverError("integrity_check failed: " + "; ".join(result[:5])[:300])
    return conn


def check_schema(conn: sqlite3.Connection) -> None:
    tables = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        if not str(row[0]).startswith("sqlite_")
    }
    problems: list[str] = []
    missing = sorted(set(EXPECTED_SCHEMA) - tables)
    unknown = sorted(tables - set(EXPECTED_SCHEMA))
    if missing:
        problems.append(f"missing tables {missing}")
    if unknown:
        problems.append(f"unknown tables {unknown}")
    for table in sorted(set(EXPECTED_SCHEMA) & tables):
        cols = {str(row[1]) for row in conn.execute(f'PRAGMA table_info("{table}")')}
        want = set(EXPECTED_SCHEMA[table])
        if want - cols:
            problems.append(f"table {table}: missing columns {sorted(want - cols)}")
        if cols - want:
            problems.append(f"table {table}: unknown columns {sorted(cols - want)}")
    if not problems:
        keys = {str(row[0]) for row in conn.execute("SELECT key FROM metadata")}
        if keys - METADATA_KEYS:
            problems.append(f"unknown metadata keys {sorted(keys - METADATA_KEYS)}")
    if problems:
        raise HandoverError(
            "unsupported source schema (expected "
            + SOURCE_SCHEMA
            + "): "
            + "; ".join(problems)
        )


def _metadata(conn: sqlite3.Connection) -> dict[str, str]:
    return {
        str(r["key"]): str(r["value"])
        for r in conn.execute("SELECT key, value FROM metadata")
    }


def _parse_job_id(
    job_id: str, kind: str
) -> tuple[str, int, int, int | None, str | None]:
    """Return (deployment, projectId, noteId, mrIid, discussionId) from a source job id."""
    if kind == "issue-note":
        m = ISSUE_JOB_ID.fullmatch(job_id)
        if m:
            return m[1], int(m[2]), int(m[3]), None, None
    elif kind == "merge-request-discussion-note":
        m = MR_JOB_ID.fullmatch(job_id)
        if m:
            return m[1], int(m[2]), int(m[5]), int(m[3]), m[4]
    raise ValueError("job id does not match its source kind")


def _inbox_target(row: sqlite3.Row) -> tuple[int, str, int, int] | None:
    """Return (projectId, targetType, targetIid, noteId) of a to-do, or None."""
    target_type = str(row["target_type"])
    iid = row["target_iid"]
    if target_type not in ("Issue", "MergeRequest") or type(iid) is not int or iid <= 0:
        return None
    fragment = urllib.parse.urlsplit(str(row["target_url"])).fragment
    anchor = re.fullmatch(r"note_([0-9]+)", fragment)
    if not anchor:
        return None
    return row["project_id"], target_type, iid, int(anchor[1])


def _aware(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


class Collected:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.requests: dict[tuple[int, int], dict[str, Any]] = {}
        self.pending: set[tuple[int, str, int, str, str]] = set()
        self.source_states: Counter[str] = Counter()
        self.manifest_states: Counter[str] = Counter()
        self.publications: list[dict[str, Any]] = []
        self.inbox: Counter[str] = Counter()
        self.deployments: set[str] = set()
        self.metadata: dict[str, str] = {}
        self.inbox_accounts: set[int] = set()
        self.open_inbox = 0


def collect(conn: sqlite3.Connection) -> Collected:
    c = Collected()
    c.metadata = _metadata(conn)
    jobs: dict[str, dict[str, Any]] = {}
    for row in conn.execute("SELECT * FROM jobs ORDER BY source_key"):
        job_id = str(row["source_key"])
        kind = str(row["source_kind"])
        state = str(row["state"])
        c.source_states[state] += 1
        label = f"job {job_id[:200]!r}"
        noteable = NOTEABLE_BY_KIND.get(kind)
        if noteable is None:
            c.errors.append(f"{label}: unsupported source kind {kind[:40]!r}")
            continue
        mapped = STATE_MAP.get(state)
        if mapped is None:
            c.errors.append(f"{label}: unknown job state {state[:40]!r}")
            continue
        try:
            deployment, project_id, note_id, mr_iid, discussion = _parse_job_id(
                job_id, kind
            )
        except ValueError:
            c.errors.append(
                f"{label}: job id does not have the source format for {kind}"
            )
            continue
        if not _MARKER_RE.fullmatch(marker_for("ack", job_id)):
            c.errors.append(f"{label}: job id is outside the marker pattern")
            continue
        iid = row["issue_iid"]
        if row["project_id"] != project_id or type(iid) is not int or iid <= 0:
            c.errors.append(f"{label}: project id or iid differs from the job id")
            continue
        if discussion is not None and (
            iid != mr_iid or row["discussion_id"] != discussion
        ):
            c.errors.append(f"{label}: MR iid or discussion id differs from the job id")
            continue
        c.deployments.add(deployment)
        c.manifest_states[mapped] += 1
        key = (project_id, note_id)
        if key in c.requests:
            c.errors.append(
                f"{label}: second job for project {project_id} note {note_id}"
            )
            continue
        jobs[job_id] = {
            "projectId": project_id,
            "noteableType": noteable,
            "noteableIid": iid,
            "noteId": note_id,
        }
        c.requests[key] = {
            "projectId": project_id,
            "noteableType": noteable,
            "noteableIid": iid,
            "noteId": note_id,
            "jobId": job_id,
            "state": mapped,
            "replyNoteId": None,
            "topicBranch": None,
            "mergeRequestIid": None,
            "_sourceState": state,
        }
    by_job = {req["jobId"]: req for req in c.requests.values() if req["jobId"]}

    def target(job_id: str, what: str) -> dict[str, Any] | None:
        if job_id in jobs:
            return jobs[job_id]
        c.errors.append(f"{what} row for an unknown or rejected job {job_id[:200]!r}")
        return None

    # Status notes: the acceptance note that the source edits through each milestone.
    for row in conn.execute("SELECT * FROM job_status ORDER BY source_key"):
        job_id = str(row["source_key"])
        t = target(job_id, "job_status")
        if t is None:
            continue
        if str(row["marker"]) != marker_for("ack", job_id):
            c.errors.append(
                f"job {job_id!r}: status marker differs from the source format"
            )
            continue
        note_id = row["note_id"]
        if note_id is not None:
            if type(note_id) is not int or note_id <= 0:
                c.errors.append(
                    f"job {job_id!r}: status note id is not a positive integer"
                )
                continue
            by_job[job_id]["replyNoteId"] = note_id
        if row["revision"] != row["sent_revision"]:
            c.pending.add(
                (
                    t["projectId"],
                    job_id,
                    t["noteableIid"],
                    t["noteableType"],
                    str(row["marker"]),
                )
            )

    # Final replies: the outbox. 'pending' rows were not yet confirmed on GitLab.
    for row in conn.execute("SELECT * FROM notifications ORDER BY source_key, kind"):
        job_id = str(row["source_key"])
        t = target(job_id, "notifications")
        if t is None:
            continue
        kind = str(row["kind"])
        state = str(row["state"])
        if kind not in NOTIFICATION_KINDS:
            c.errors.append(f"job {job_id!r}: unknown reply kind {kind[:40]!r}")
            continue
        if state not in NOTIFICATION_STATES:
            c.errors.append(f"job {job_id!r}: unknown reply state {state[:40]!r}")
            continue
        if str(row["marker"]) != marker_for(kind, job_id):
            c.errors.append(
                f"job {job_id!r}: reply marker differs from the source format"
            )
            continue
        if state == "pending":
            c.pending.add(
                (
                    t["projectId"],
                    job_id,
                    t["noteableIid"],
                    t["noteableType"],
                    str(row["marker"]),
                )
            )

    # Publications: one row per (job, target project). A continuation job may
    # use a different topic branch per repository.
    seen_pubs: set[tuple[str, int]] = set()
    for row in conn.execute(
        "SELECT * FROM publications ORDER BY source_key, project_id, repository"
    ):
        job_id = str(row["source_key"])
        if target(job_id, "publications") is None:
            continue
        where = f"job {job_id!r} publication in project {row['project_id']}"
        pub_project = row["project_id"]
        mr = row["mr_iid"]
        sha = row["committed_sha"]
        texts = {k: row[k] for k in ("repository", "topic_branch", "target_branch")}
        if type(pub_project) is not int or pub_project <= 0:
            c.errors.append(f"{where}: project id is not a positive integer")
            continue
        if mr is not None and (type(mr) is not int or mr <= 0):
            c.errors.append(f"{where}: MR iid is not a positive integer")
            continue
        if (job_id, pub_project) in seen_pubs:
            c.errors.append(f"{where}: second publication for the same job and project")
            continue
        seen_pubs.add((job_id, pub_project))
        if (
            mr is not None
            and row["pushed_at"] is None
            and not int(row["terminal_failure"] or 0)
        ):
            c.errors.append(f"{where}: MR recorded without a push")
            continue
        if any(not isinstance(v, str) or not v for v in texts.values()):
            c.errors.append(f"{where}: empty repository or branch name")
            continue
        if sha is not None and not (isinstance(sha, str) and _SHA.fullmatch(sha)):
            c.errors.append(f"{where}: committed sha is not a hex object id")
            continue
        c.publications.append(
            {
                "jobId": job_id,
                "projectId": pub_project,
                "repository": texts["repository"],
                "topicBranch": texts["topic_branch"],
                "targetBranch": texts["target_branch"],
                "committedSha": sha or None,
                "pushed": row["pushed_at"] is not None,
                "mergeRequestIid": mr,
                "status": publication_status(row),
            }
        )
        req = by_job[job_id]
        if pub_project == req["projectId"]:
            req["topicBranch"] = texts["topic_branch"]
            req["mergeRequestIid"] = mr

    # Inbox: superseded dispositions become requests without a job.
    for row in conn.execute(
        "SELECT * FROM inbox_notifications ORDER BY project_id, todo_id, account_id"
    ):
        disposition = str(row["disposition"])
        c.inbox[disposition] += 1
        c.inbox_accounts.add(row["account_id"])
        todo = f"todo {row['todo_id']} in project {row['project_id']}"
        if disposition not in INBOX_DISPOSITIONS:
            c.errors.append(f"{todo}: unknown inbox disposition {disposition[:40]!r}")
            continue
        linked = row["source_key"]
        if disposition == "queued" or (
            disposition in INBOX_OPEN and linked is not None
        ):
            # A linked job must be the job for this exact to-do target.
            job = jobs.get(str(linked)) if linked is not None else None
            if job is None:
                c.errors.append(f"{todo}: {disposition} without a known job")
                continue
            anchored = _inbox_target(row)
            if anchored is None or anchored != (
                job["projectId"],
                job["noteableType"],
                job["noteableIid"],
                job["noteId"],
            ):
                c.errors.append(
                    f"{todo}: linked job {str(linked)[:200]!r} is for a different "
                    "project, target or note"
                )
            continue
        if disposition in INBOX_OPEN:
            c.open_inbox += 1
            continue
        if disposition != "superseded":
            continue
        target_type = str(row["target_type"])
        iid = row["target_iid"]
        if (
            target_type not in ("Issue", "MergeRequest")
            or type(iid) is not int
            or iid <= 0
        ):
            c.errors.append(f"{todo}: superseded item has no Issue or MR target")
            continue
        fragment = urllib.parse.urlsplit(str(row["target_url"])).fragment
        anchor = re.fullmatch(r"note_([0-9]+)", fragment)
        if not anchor:
            c.errors.append(f"{todo}: superseded item has no exact note anchor")
            continue
        project_id = row["project_id"]
        note_id = int(anchor[1])
        key = (project_id, note_id)
        existing = c.requests.get(key)
        if existing is not None:
            if existing["state"] != "superseded":
                c.errors.append(
                    f"{todo}: superseded, but job {existing['jobId']!r} exists for the same note"
                )
            elif (existing["noteableType"], existing["noteableIid"]) != (
                target_type,
                iid,
            ):
                c.errors.append(f"{todo}: superseded twice with different targets")
            continue
        c.manifest_states["superseded"] += 1
        c.requests[key] = {
            "projectId": project_id,
            "noteableType": target_type,
            "noteableIid": iid,
            "noteId": note_id,
            "jobId": None,
            "state": "superseded",
            "replyNoteId": None,
            "topicBranch": None,
            "mergeRequestIid": None,
            "_sourceState": "inbox:superseded",
        }
    if c.open_inbox:
        c.errors.append(
            f"{c.open_inbox} inbox item(s) are captured or unresolved without a job; "
            "let the source drain or resolve them first, then take a new backup"
        )
    return c


def publication_status(row: sqlite3.Row) -> str:
    """Map source publication columns to the manifest status (see SKILL.md)."""
    if int(row["terminal_failure"] or 0):
        return "failed"
    if row["mr_iid"] is not None:
        return "mr-open"
    if row["pushed_at"] is not None:
        return "pushed"
    return "unpushed"


# --- building --------------------------------------------------------------


def resolve_identity(
    c: Collected, args: argparse.Namespace
) -> tuple[str, dict[str, Any], str]:
    """Return (deploymentId, account, activationAfter). Flags never override state."""
    meta = c.metadata
    deployment = meta.get("inbox_deployment_id")
    flag = getattr(args, "deployment_id", None)
    if deployment is not None and flag is not None and flag != deployment:
        raise HandoverError(
            "--deployment-id differs from the deployment id in the state"
        )
    deployment = deployment or flag
    if deployment is None:
        raise HandoverError("the state has no deployment id; pass --deployment-id")
    if not _SAFE_ID.fullmatch(deployment):
        raise HandoverError("deployment id must match [A-Za-z0-9._-]+")
    foreign = sorted(c.deployments - {deployment})
    if foreign:
        raise HandoverError(f"jobs belong to other deployment ids: {foreign[:5]}")

    state_id = meta.get("inbox_account_id")
    flag_id = getattr(args, "account_id", None)
    if state_id is not None:
        if not re.fullmatch(r"[1-9][0-9]*", state_id):
            raise HandoverError("the account id in the state is not a positive integer")
        if flag_id is not None and flag_id != int(state_id):
            raise HandoverError("--account-id differs from the account id in the state")
        user_id = int(state_id)
    elif flag_id is not None:
        user_id = flag_id
    else:
        raise HandoverError("the state has no account id; pass --account-id")
    if user_id <= 0:
        raise HandoverError("account id must be a positive integer")
    if c.inbox_accounts - {user_id}:
        raise HandoverError("inbox rows belong to another account")
    username = getattr(args, "account_username", None)
    if username is None:
        raise HandoverError(
            "the state holds no account username; pass --account-username"
        )
    if not _USERNAME.fullmatch(username):
        raise HandoverError("--account-username is not a GitLab username")

    boundary = meta.get("inbox_activation_after")
    flag_after = getattr(args, "activation_after", None)
    if boundary is not None:
        parsed = _aware(boundary)
        if parsed is None:
            raise HandoverError(
                "the activation boundary in the state lacks a time zone"
            )
        if flag_after is not None:
            flag_parsed = _aware(flag_after)
            if flag_parsed is None or flag_parsed != parsed:
                raise HandoverError(
                    "--activation-after differs from the state's boundary"
                )
    elif flag_after is not None:
        if _aware(flag_after) is None:
            raise HandoverError(
                "--activation-after needs an ISO-8601 time with a time zone"
            )
        boundary = flag_after
    else:
        raise HandoverError(
            "the state has no activation boundary; pass --activation-after"
        )
    return deployment, {"username": username, "userId": user_id}, boundary


def build_manifest(
    c: Collected, sha: str, args: argparse.Namespace, exported_at: str
) -> dict[str, Any]:
    if c.errors:
        raise HandoverError(
            f"{len(c.errors)} problem(s) in the state: " + "; ".join(c.errors[:10])
        )
    deployment, account, boundary = resolve_identity(c, args)
    requests = [
        {k: v for k, v in req.items() if not k.startswith("_")}
        for _, req in sorted(c.requests.items())
    ]
    pending = [
        {
            "projectId": p,
            "noteableType": t,
            "noteableIid": iid,
            "jobId": job,
            "marker": marker,
        }
        for p, job, iid, t, marker in sorted(c.pending)
    ]
    manifest = {
        "schema": SCHEMA,
        "source": {
            "deploymentId": deployment,
            "stateSha256": sha,
            "exportedAt": exported_at,
            "sourceSchema": SOURCE_SCHEMA,
        },
        "activationAfter": boundary,
        "account": account,
        "requests": requests,
        "pendingReplies": pending,
        "publications": sorted(
            c.publications,
            key=lambda p: (p["jobId"], p["projectId"], p["repository"]),
        ),
        "replyMarkerPattern": REPLY_MARKER_PATTERN,
    }
    problems = validate(manifest)
    if problems:
        raise HandoverError("manifest failed validation: " + "; ".join(problems[:10]))
    return manifest


def read_state(state: Path) -> tuple[str, Collected]:
    work = Path(tempfile.mkdtemp(prefix="khr-handover-"))
    try:
        os.chmod(work, 0o700)
        copy = work / "state.sqlite3"
        sha = copy_and_hash(state, copy)
        conn = open_readonly(copy)
        try:
            check_schema(conn)
            collected = collect(conn)
        finally:
            conn.close()
        return sha, collected
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --- writing ---------------------------------------------------------------


def _repo_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".git").exists():
            return parent
    return None


def check_out_path(out: Path) -> Path:
    """Return the resolved output path, or refuse."""
    if os.path.lexists(out):
        raise HandoverError(f"refusing to overwrite an existing path: {out}")
    parent = out.parent.resolve()
    if not parent.is_dir():
        raise HandoverError(f"output directory does not exist: {parent}")
    resolved = parent / out.name
    repo = _repo_root()
    if repo is not None and resolved.is_relative_to(repo.resolve()):
        raise HandoverError(
            "refusing to write the manifest inside the repository checkout"
        )
    for ancestor in (parent, *parent.parents):
        if (ancestor / ".git").exists():
            raise HandoverError(
                f"refusing to write the manifest inside a git checkout: {ancestor}"
            )
    return resolved


def write_atomic(out: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".khr-handover-", dir=out.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        # link() is a rename that never replaces an existing file.
        os.link(tmp, out)
    except FileExistsError:
        raise HandoverError(f"refusing to overwrite an existing path: {out}") from None
    finally:
        os.unlink(tmp)
    dir_fd = os.open(out.parent, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def render(manifest: dict[str, Any]) -> bytes:
    return (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")


# --- commands --------------------------------------------------------------


def inspect(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    sha, c = read_state(Path(args.state))
    open_jobs = sorted(
        req["jobId"]
        for req in c.requests.values()
        if req["_sourceState"] not in TERMINAL_STATES and req["jobId"] is not None
    )
    summary = {
        "sourceSchema": SOURCE_SCHEMA,
        "stateSha256": sha,
        "deploymentId": c.metadata.get("inbox_deployment_id"),
        "accountUserId": c.metadata.get("inbox_account_id"),
        "activationAfter": c.metadata.get("inbox_activation_after"),
        "jobsBySourceState": dict(sorted(c.source_states.items())),
        "requestsByManifestState": dict(sorted(c.manifest_states.items())),
        "inboxByDisposition": dict(sorted(c.inbox.items())),
        "openWork": {
            "nonTerminalJobs": open_jobs,
            "pendingReplies": [
                {"projectId": p, "jobId": job, "marker": marker}
                for p, job, _iid, _t, marker in sorted(c.pending)
            ],
            "publications": sorted(
                c.publications,
                key=lambda p: (p["jobId"], p["projectId"], p["repository"]),
            ),
            "inboxWithoutJob": c.open_inbox,
        },
        "problems": c.errors,
        "warnings": c.warnings,
    }
    return (2 if c.errors else 0), summary


def export(args: argparse.Namespace) -> dict[str, Any]:
    out = check_out_path(Path(args.out))
    sha, c = read_state(Path(args.state))
    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = build_manifest(c, sha, args, exported_at)
    write_atomic(out, render(manifest))
    return {
        "status": "exported",
        "out": str(out),
        "stateSha256": sha,
        "requests": len(manifest["requests"]),
        "pendingReplies": len(manifest["pendingReplies"]),
        "warnings": c.warnings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspect")
    i.add_argument("--state", required=True)
    e = sub.add_parser("export")
    e.add_argument("--state", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--deployment-id")
    e.add_argument("--account-username")
    e.add_argument("--account-id", type=int)
    e.add_argument("--activation-after")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "inspect":
            code, summary = inspect(args)
            print("KHR_HANDOVER=" + json.dumps(summary, sort_keys=True))
            return code
        result = export(args)
    except (HandoverError, OSError, sqlite3.Error) as exc:
        print(
            "KHR_HANDOVER="
            + json.dumps({"status": "refused", "error": str(exc)[:2000]})
        )
        return 2
    print("KHR_HANDOVER=" + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
