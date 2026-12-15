"""Durable intake state: one SQLite file in the state directory.

Why SQLite (standard library ``sqlite3``) and not a jsonl journal:

- the key ``(project_id, note_id)`` is a PRIMARY KEY, so the database itself
  refuses a second row for the same request;
- ``import-handled`` writes hundreds of rows and the boundary in one
  transaction: it applies fully or not at all;
- poll cursors and per-project backoff change every poll. A journal would need
  compaction; here they are single rows updated in place;
- ``status`` reads a consistent view while the daemon runs.

Durability: ``journal_mode=DELETE`` and ``synchronous=FULL``, so a committed
transaction is on disk before the call returns. The file and its rollback
journal are created with mode 0600.

Two work tables sit beside ``requests``:

- ``discovery`` is the durable queue, keyed ``(project_id, note_id)``. A
  source writes each page's candidates in the same transaction as the cursor
  after that page, so a later failure never loses them. A key leaves the queue
  when its request reaches a final status.
- ``snapshot_progress`` holds a partly read discussion list: the next page,
  the discussions read so far, and the ordered discussion ids of the previous
  complete traversal. A snapshot counts as stable (next page 0) only when two
  consecutive complete traversals list the same ids in the same order. The next poll goes on from there.

Request statuses:

| status | meaning |
|---|---|
| ``rejected`` | a rule rejected it (``reason`` says which); never injected |
| ``superseded`` | the note changed or was deleted before injection |
| ``intent`` | injection started; only seen while the process runs |
| ``injected`` | staged, sent once and found in the session inbound.db |
| ``needs-operator`` | injection may or may not have happened; never retried |
| ``dismissed`` | an operator closed a ``needs-operator`` item |
| ``handover-done`` | the source bot finished it (terminal); ignored forever |
| ``handover-open`` | the source bot had it open; never injected automatically |

The stalled-job watchdog (``watchdog.py``) keeps its own columns on an
``injected`` row; the status stays ``injected``:

| column | meaning |
|---|---|
| ``resume_count`` | resume lines reserved for the job (an uncertain send counts), of both kinds |
| ``model_waits`` | of those, the ones sent after a turn ended on a temporary model failure (``maxModelWaits``); the rest count against ``maxResumes`` |
| ``resume_kind`` | the latest resume's kind: ``stall`` or ``model`` |
| ``resume_token`` | the injection id of the latest resume line |
| ``resume_at`` | when the latest resume was reserved |
| ``resume_state`` | ``intent`` (reserved, send not settled), ``confirmed``, ``uncertain`` or ``not-sent`` |
| ``resume_uncertain`` | resume lines of the job that were never confirmed (each may or may not have arrived) |
| ``stalled_at`` | when the job was given up as stalled (terminal) |
| ``stall_reply_state`` | ``pending`` (the failure reply is owed to khr-publisher) or ``queued`` |
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_JOB_DEP = re.compile(r"([A-Za-z0-9._-]+):p[0-9]+:")  # a job id's deployment part
_REPLY_KIND = re.compile(r"<!-- khrbot:([a-z]+):")  # a reply marker's kind

SCHEMA_VERSION = "1"
DB_NAME = "intake.sqlite3"
LOCK_NAME = "intake.lock"

_DDL = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS requests (
  project_id INTEGER NOT NULL,
  note_id INTEGER NOT NULL,
  noteable_type TEXT NOT NULL,
  noteable_iid INTEGER NOT NULL,
  origin TEXT NOT NULL,
  status TEXT NOT NULL,
  reason TEXT,
  job_id TEXT,
  data_sha256 TEXT,
  injection_id TEXT,
  handover_state TEXT,
  handover_json TEXT,
  handover_deployment TEXT,
  ack_state TEXT,
  resume_count INTEGER NOT NULL DEFAULT 0,
  resume_token TEXT,
  resume_at TEXT,
  resume_state TEXT,
  resume_uncertain INTEGER NOT NULL DEFAULT 0,
  model_waits INTEGER NOT NULL DEFAULT 0,
  resume_kind TEXT,
  stalled_at TEXT,
  stall_reply_state TEXT,
  first_seen TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (project_id, note_id)
);
CREATE TABLE IF NOT EXISTS poll_state (
  project_id INTEGER NOT NULL,
  scan TEXT NOT NULL,
  cursor TEXT,
  last_ok TEXT,
  last_error TEXT,
  failures INTEGER NOT NULL DEFAULT 0,
  retry_after TEXT,
  PRIMARY KEY (project_id, scan)
);
CREATE TABLE IF NOT EXISTS handover_imports (
  state_sha256 TEXT PRIMARY KEY,
  deployment_id TEXT NOT NULL,
  exported_at TEXT NOT NULL,
  source_schema TEXT NOT NULL,
  imported_at TEXT NOT NULL,
  requests INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pending_replies (
  project_id INTEGER NOT NULL,
  noteable_type TEXT NOT NULL,
  noteable_iid INTEGER NOT NULL,
  job_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  marker TEXT NOT NULL,
  deployment_id TEXT,
  PRIMARY KEY (project_id, job_id, kind)
);
CREATE TABLE IF NOT EXISTS discovery (
  project_id INTEGER NOT NULL,
  note_id INTEGER NOT NULL,
  noteable_type TEXT NOT NULL,
  noteable_iid INTEGER NOT NULL,
  event_created_at TEXT NOT NULL,
  origin TEXT NOT NULL,
  queued_at TEXT NOT NULL,
  PRIMARY KEY (project_id, note_id)
);
CREATE TABLE IF NOT EXISTS snapshot_progress (
  project_id INTEGER NOT NULL,
  note_id INTEGER NOT NULL,
  next_page INTEGER NOT NULL,
  discussions TEXT NOT NULL,
  previous_ids TEXT,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (project_id, note_id)
);
CREATE TABLE IF NOT EXISTS source_publications (
  job_id TEXT NOT NULL,
  project_id INTEGER NOT NULL,
  repository TEXT NOT NULL,
  topic_branch TEXT NOT NULL,
  target_branch TEXT NOT NULL,
  committed_sha TEXT,
  pushed INTEGER NOT NULL,
  merge_request_iid INTEGER,
  status TEXT NOT NULL,
  imported_at TEXT NOT NULL,
  deployment_id TEXT,
  PRIMARY KEY (job_id, project_id, repository)
);
"""


class StateError(RuntimeError):
    """The state cannot be used as asked (lock held, boundary changed, ...)."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _touch_private(path: Path) -> None:
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    os.close(fd)
    os.chmod(path, 0o600)


class Store:
    """The intake database. ``readonly`` opens an existing file, or an empty memory DB."""

    def __init__(self, state_dir: Path, readonly: bool = False):
        self.state_dir = state_dir
        self.readonly = readonly
        # A read-only store (dry run) keeps queue and snapshot progress in memory.
        self._mem_queue: dict[tuple[int, int], dict[str, Any]] = {}
        self._mem_progress: dict[tuple[int, int], tuple[int, str, str | None]] = {}
        # Durable queue keys a dry run has handled (it cannot delete them).
        self._mem_unqueued: set[tuple[int, int]] = set()
        self._mem_cursors: dict[tuple[int, str], str] = {}
        path = state_dir / DB_NAME
        if readonly:
            if path.exists():
                self.db = sqlite3.connect(
                    f"file:{path}?mode=ro", uri=True, isolation_level=None
                )
            else:
                self.db = sqlite3.connect(":memory:", isolation_level=None)
                self.db.executescript(_DDL)
        else:
            state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            _touch_private(path)
            self.db = sqlite3.connect(path, isolation_level=None)
            self.db.execute("PRAGMA journal_mode=DELETE")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript(_DDL)
            try:
                self._add_missing_columns()
            except StateError:
                self.db.close()
                raise
            if self.meta("schema") is None:
                self.set_meta("schema", SCHEMA_VERSION)
        self.db.row_factory = sqlite3.Row
        if self.meta("schema") not in (None, SCHEMA_VERSION):
            raise StateError("intake state has an unknown schema version")

    def _add_missing_columns(self) -> None:
        """Columns added after a state file was first made (same schema version)."""
        self._rekey_pending_replies()
        for table, column, kind in (
            ("requests", "injection_id", "TEXT"),
            ("requests", "handover_deployment", "TEXT"),
            ("requests", "ack_state", "TEXT"),
            ("requests", "resume_count", "INTEGER NOT NULL DEFAULT 0"),
            ("requests", "resume_token", "TEXT"),
            ("requests", "resume_at", "TEXT"),
            ("requests", "resume_state", "TEXT"),
            ("requests", "resume_uncertain", "INTEGER NOT NULL DEFAULT 0"),
            ("requests", "model_waits", "INTEGER NOT NULL DEFAULT 0"),
            ("requests", "resume_kind", "TEXT"),
            ("requests", "stalled_at", "TEXT"),
            ("requests", "stall_reply_state", "TEXT"),
            ("snapshot_progress", "previous_ids", "TEXT"),
            ("pending_replies", "deployment_id", "TEXT"),
            ("source_publications", "deployment_id", "TEXT"),
        ):
            have = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
            if column not in have:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        self._backfill_deployments()
        # A snapshot completed before the stability check (round 6), or with
        # the older unfiltered evidence (a JSON list), has no usable
        # evidence that two traversals matched: read it again from page 1.
        with self.tx():
            self.db.execute(
                "DELETE FROM snapshot_progress "
                "WHERE next_page = 0 AND (previous_ids IS NULL "
                "OR previous_ids NOT LIKE '{%')"
            )

    def _rekey_pending_replies(self) -> None:
        """Older files keyed pending replies by (project, job): one per job.

        A job can owe an ack and a final reply, so the key now includes the
        reply kind, taken from the marker. SQLite cannot change a primary key
        in place, so the table is rebuilt in one transaction.
        """
        have = {r[1] for r in self.db.execute("PRAGMA table_info(pending_replies)")}
        if "kind" in have:
            return
        with self.tx():
            self.db.execute("ALTER TABLE pending_replies RENAME TO pending_replies_old")
            self.db.execute(
                "CREATE TABLE pending_replies (project_id INTEGER NOT NULL, "
                "noteable_type TEXT NOT NULL, noteable_iid INTEGER NOT NULL, "
                "job_id TEXT NOT NULL, kind TEXT NOT NULL, marker TEXT NOT NULL, "
                "PRIMARY KEY (project_id, job_id, kind))"
            )
            for r in self.db.execute(
                "SELECT project_id, noteable_type, noteable_iid, job_id, marker "
                "FROM pending_replies_old"
            ).fetchall():
                m = _REPLY_KIND.match(str(r[4]))
                self.db.execute(
                    "INSERT OR REPLACE INTO pending_replies(project_id, noteable_type, "
                    "noteable_iid, job_id, kind, marker) VALUES (?, ?, ?, ?, ?, ?)",
                    (r[0], r[1], r[2], r[3], m.group(1) if m else "unknown", r[4]),
                )
            self.db.execute("DROP TABLE pending_replies_old")

    def _backfill_deployments(self) -> None:
        """Give handover rows saved before the deployment column their deployment.

        A job id starts with its deployment (``<dep>:p<project>:…``), and an
        import accepts a job id only when that part equals the manifest's
        ``source.deploymentId``. So a row with a job id has exactly one
        possible deployment; it must also be one that was imported. A handover
        request without a job id (``superseded``) gets the deployment only
        when exactly one deployment was ever imported. Anything else cannot be
        determined, and the state file is refused rather than guessed.
        """
        imported = {
            str(r[0])
            for r in self.db.execute(
                "SELECT DISTINCT deployment_id FROM handover_imports"
            )
        }
        only = next(iter(imported)) if len(imported) == 1 else None

        def owner(job_id: Any, where: str) -> str:
            m = _JOB_DEP.match(str(job_id)) if job_id is not None else None
            dep = m.group(1) if m else only
            if dep is None or dep not in imported:
                raise StateError(
                    f"cannot tell which handover deployment owns a {where} row; "
                    "the state file predates per-deployment handover data. "
                    "Move it aside and import the manifests again"
                )
            return dep

        updates: list[tuple[str, str, tuple[Any, ...]]] = []
        for rowid, job in self.db.execute(
            "SELECT rowid, job_id FROM pending_replies WHERE deployment_id IS NULL"
        ):
            updates.append(("pending_replies", owner(job, "pending reply"), (rowid,)))
        for rowid, job in self.db.execute(
            "SELECT rowid, job_id FROM source_publications WHERE deployment_id IS NULL"
        ):
            updates.append(("source_publications", owner(job, "publication"), (rowid,)))
        for rowid, blob in self.db.execute(
            "SELECT rowid, handover_json FROM requests "
            "WHERE handover_json IS NOT NULL AND handover_deployment IS NULL"
        ):
            try:
                job = json.loads(blob).get("jobId")
            except (TypeError, ValueError, AttributeError):
                job = None
            updates.append(("requests", owner(job, "handover request"), (rowid,)))
        if not updates:
            return
        column = {
            "pending_replies": "deployment_id",
            "source_publications": "deployment_id",
            "requests": "handover_deployment",
        }
        with self.tx():
            for table, dep, (rowid,) in updates:
                self.db.execute(
                    f"UPDATE {table} SET {column[table]} = ? WHERE rowid = ?",
                    (dep, rowid),
                )

    def close(self) -> None:
        self.db.close()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    # --- meta -------------------------------------------------------------------

    def meta(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return None if row is None else row[0]

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO meta(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    def has_state(self) -> bool:
        for table in ("requests", "poll_state", "handover_imports"):
            if self.db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                return True
        return self.meta("activation_after") is not None

    # --- requests ---------------------------------------------------------------

    def get(self, project_id: int, note_id: int) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM requests WHERE project_id = ? AND note_id = ?",
            (project_id, note_id),
        ).fetchone()

    def record(
        self,
        project_id: int,
        note_id: int,
        noteable_type: str,
        noteable_iid: int,
        status: str,
        reason: str | None = None,
        job_id: str | None = None,
        data_sha256: str | None = None,
        injection_id: str | None = None,
    ) -> None:
        """Insert a new intake row. Fails if the key already exists.

        Any status but ``intent`` also takes the key off the discovery queue.
        """
        ts = now_iso()
        with self.tx():
            if status != "intent":
                self._unqueue(project_id, note_id)
            self.db.execute(
                "INSERT INTO requests(project_id, note_id, noteable_type, noteable_iid, "
                "origin, status, reason, job_id, data_sha256, injection_id, "
                "first_seen, updated_at) "
                "VALUES (?, ?, ?, ?, 'intake', ?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    note_id,
                    noteable_type,
                    noteable_iid,
                    status,
                    reason,
                    job_id,
                    data_sha256,
                    injection_id,
                    ts,
                    ts,
                ),
            )

    def set_status(
        self,
        project_id: int,
        note_id: int,
        status: str,
        reason: str | None = None,
        ack_state: str | None = None,
    ) -> None:
        """``ack_state`` (when given) is written in the same transaction."""
        with self.tx():
            self._unqueue(project_id, note_id)
            self.db.execute(
                "UPDATE requests SET status = ?, reason = COALESCE(?, reason), "
                "ack_state = COALESCE(?, ack_state), "
                "updated_at = ? WHERE project_id = ? AND note_id = ?",
                (status, reason, ack_state, now_iso(), project_id, note_id),
            )

    def set_ack_state(self, project_id: int, note_id: int, state: str) -> None:
        """The last job state intake queued for the request's status note."""
        with self.tx():
            self.db.execute(
                "UPDATE requests SET ack_state = ?, updated_at = ? "
                "WHERE project_id = ? AND note_id = ?",
                (state, now_iso(), project_id, note_id),
            )

    def ack_rows(self, state: str) -> list[sqlite3.Row]:
        """Injected live requests whose status note intake last moved to ``state``."""
        return self.db.execute(
            "SELECT * FROM requests WHERE origin = 'intake' AND status = 'injected' "
            "AND ack_state = ? ORDER BY project_id, note_id",
            (state,),
        ).fetchall()

    # --- stalled-job watchdog ---------------------------------------------------

    def has_watch_columns(self) -> bool:
        """False for a read-only open of a state file older than the watchdog."""
        have = {r[1] for r in self.db.execute("PRAGMA table_info(requests)")}
        return {"stalled_at", "resume_uncertain", "model_waits"} <= have

    def watch_rows(self) -> list[sqlite3.Row]:
        """Injected live jobs the watchdog has not given up on, oldest first."""
        return self.db.execute(
            "SELECT * FROM requests WHERE origin = 'intake' AND status = 'injected' "
            "AND job_id IS NOT NULL AND stalled_at IS NULL "
            "ORDER BY project_id, note_id"
        ).fetchall()

    def reserve_resume(
        self,
        project_id: int,
        note_id: int,
        token: str,
        at: str,
        expect: int,
        kind: str = "stall",
    ) -> bool:
        """Reserve the next resume (state ``intent``) before anything is sent.

        ``expect`` is the ``resume_count`` the caller read: a row that moved on
        since (another resume, a stall) is not touched, and False is returned.
        ``kind`` is ``stall`` or ``model`` (also counted in ``model_waits``).
        """
        if kind not in ("stall", "model"):
            raise ValueError(f"bad resume kind {kind!r}")
        with self.tx():
            cur = self.db.execute(
                "UPDATE requests SET resume_count = resume_count + 1, "
                "model_waits = model_waits + ?, resume_kind = ?, "
                "resume_token = ?, resume_at = ?, resume_state = 'intent' "
                "WHERE project_id = ? AND note_id = ? AND status = 'injected' "
                "AND stalled_at IS NULL AND resume_count = ? "
                "AND (resume_state IS NULL OR resume_state != 'intent')",
                (1 if kind == "model" else 0, kind, token, at, project_id, note_id, expect),
            )
            return cur.rowcount == 1

    def settle_resume(self, project_id: int, note_id: int, state: str) -> None:
        """``confirmed`` or ``uncertain``; ``not-sent`` gives the attempt back."""
        if state not in ("confirmed", "uncertain", "not-sent"):
            raise ValueError(f"bad resume state {state!r}")
        back = 1 if state == "not-sent" else 0
        unsure = 1 if state == "uncertain" else 0
        with self.tx():
            # Only an ``intent`` is settled, so an attempt is counted once.
            self.db.execute(
                "UPDATE requests SET resume_state = ?, "
                "resume_count = resume_count - ?, "
                "model_waits = model_waits - "
                "(CASE WHEN resume_kind = 'model' THEN ? ELSE 0 END), "
                "resume_uncertain = resume_uncertain + ? "
                "WHERE project_id = ? AND note_id = ? AND resume_state = 'intent'",
                (state, back, back, unsure, project_id, note_id),
            )

    def mark_stalled(self, project_id: int, note_id: int, at: str, reply: bool) -> bool:
        """Give the job up (terminal). With ``reply``, its failure reply is owed."""
        with self.tx():
            cur = self.db.execute(
                "UPDATE requests SET stalled_at = ?, stall_reply_state = ? "
                "WHERE project_id = ? AND note_id = ? AND status = 'injected' "
                "AND stalled_at IS NULL",
                (at, "pending" if reply else None, project_id, note_id),
            )
            return cur.rowcount == 1

    def stall_reply_rows(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM requests WHERE stall_reply_state = 'pending' "
            "ORDER BY project_id, note_id"
        ).fetchall()

    def set_stall_reply_state(self, project_id: int, note_id: int, state: str) -> None:
        with self.tx():
            self.db.execute(
                "UPDATE requests SET stall_reply_state = ? "
                "WHERE project_id = ? AND note_id = ?",
                (state, project_id, note_id),
            )

    def watch_summary(self) -> dict[str, Any]:
        """Counts and ids for ``status`` (empty for a state file older than the watchdog)."""
        if not self.has_watch_columns():
            return {}
        rows = self.db.execute(
            "SELECT project_id, note_id, job_id, resume_count, resume_uncertain, "
            "model_waits, stalled_at, stall_reply_state FROM requests "
            "WHERE origin = 'intake' "
            "AND (resume_count > 0 OR stalled_at IS NOT NULL) "
            "ORDER BY project_id, note_id"
        ).fetchall()
        return {
            "resumedJobs": sum(1 for r in rows if r["resume_count"] > 0),
            "resumes": sum(r["resume_count"] for r in rows),
            "resumesUncertain": sum(r["resume_uncertain"] for r in rows),
            "modelWaits": sum(r["model_waits"] for r in rows),
            "stalled": [
                {
                    "project_id": r["project_id"],
                    "note_id": r["note_id"],
                    "job_id": r["job_id"],
                    "stalled_at": r["stalled_at"],
                    "reply": r["stall_reply_state"],
                }
                for r in rows
                if r["stalled_at"] is not None
            ],
        }

    def delete_intent(self, project_id: int, note_id: int) -> None:
        """Remove an intent when nothing was sent, so a later poll can retry it."""
        with self.tx():
            self.db.execute(
                "DELETE FROM requests WHERE project_id = ? AND note_id = ? "
                "AND status = 'intent'",
                (project_id, note_id),
            )

    def reconcile_intents(
        self, confirmed: Any = lambda row: False, ack: bool = False
    ) -> list[tuple[sqlite3.Row, str]]:
        """Settle every leftover ``intent``. Call under the lock.

        An intent whose line the host already accepted (``confirmed(row)``)
        becomes ``injected`` (with ``ack``: and owes its acknowledgement,
        ``ack_state`` ``pending``). Every other one becomes ``needs-operator``.
        """
        rows = self.db.execute(
            "SELECT * FROM requests WHERE status = 'intent'"
        ).fetchall()
        settled = []
        for row in rows:
            ok = bool(row["injection_id"]) and confirmed(row)
            status = "injected" if ok else "needs-operator"
            reason = (
                "confirmed after an interruption"
                if ok
                else "interrupted between intent and done"
            )
            self.set_status(
                row["project_id"],
                row["note_id"],
                status,
                reason,
                ack_state="pending" if ok and ack else None,
            )
            settled.append((row, status))
        return settled

    # --- discovery queue --------------------------------------------------------

    def _unqueue(self, project_id: int, note_id: int) -> None:
        self.db.execute(
            "DELETE FROM discovery WHERE project_id = ? AND note_id = ?",
            (project_id, note_id),
        )
        self.db.execute(
            "DELETE FROM snapshot_progress WHERE project_id = ? AND note_id = ?",
            (project_id, note_id),
        )

    def enqueue(
        self,
        cands: list[Any],
        scan: tuple[int, str, str] | None = None,
    ) -> int:
        """Queue candidates and save a scan cursor in one transaction.

        A key that is already queued or already has a request row is skipped.
        Returns the number newly queued.
        """
        added = 0
        if self.readonly:
            if scan is not None:
                self._mem_cursors[(scan[0], scan[1])] = scan[2]
            for c in cands:
                key = (c.project_id, c.note_id)
                durable = self.db.execute(
                    "SELECT 1 FROM discovery WHERE project_id = ? AND note_id = ?", key
                ).fetchone()
                if (
                    key not in self._mem_queue
                    and key not in self._mem_unqueued
                    and durable is None
                    and self.get(*key) is None
                ):
                    self._mem_queue[key] = _cand_row(c, now_iso())
                    added += 1
            return added
        ts = now_iso()
        with self.tx():
            for c in cands:
                if self.get(c.project_id, c.note_id) is not None:
                    continue
                cur = self.db.execute(
                    "INSERT OR IGNORE INTO discovery(project_id, note_id, noteable_type, "
                    "noteable_iid, event_created_at, origin, queued_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    tuple(_cand_row(c, ts).values()),
                )
                added += cur.rowcount
            if scan is not None:
                self.db.execute(
                    "INSERT INTO poll_state(project_id, scan, cursor) VALUES (?, ?, ?) "
                    "ON CONFLICT(project_id, scan) DO UPDATE SET cursor = excluded.cursor",
                    scan,
                )
        return added

    def queued(self, project_id: int) -> list[dict[str, Any]]:
        """The project's queue, one row per key, in lane and note order."""
        rows: dict[tuple[int, int], dict[str, Any]] = {}
        for r in self.db.execute(
            "SELECT * FROM discovery WHERE project_id = ?", (project_id,)
        ):
            row = dict(zip(r.keys(), tuple(r), strict=True))
            key = (row["project_id"], row["note_id"])
            if key not in self._mem_unqueued:
                rows[key] = row
        for key, row in self._mem_queue.items():
            if key[0] == project_id:
                rows.setdefault(key, row)
        return sorted(
            rows.values(),
            key=lambda r: (r["noteable_type"], r["noteable_iid"], r["note_id"]),
        )

    def queue_size(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM discovery").fetchone()[0] + len(
            self._mem_queue
        )

    def unqueue(self, project_id: int, note_id: int) -> None:
        if self.readonly:
            self._mem_queue.pop((project_id, note_id), None)
            self._mem_unqueued.add((project_id, note_id))
            return
        with self.tx():
            self._unqueue(project_id, note_id)

    # --- resumable discussion snapshots -----------------------------------------

    def snapshot_progress(
        self, project_id: int, note_id: int
    ) -> tuple[int, str, str | None]:
        """(next page, discussions JSON, previous traversal's ids JSON).

        Next page 0 means a stable, complete snapshot. With no row:
        ``(1, "[]", None)``.
        """
        mem = self._mem_progress.get((project_id, note_id))
        if mem:
            return mem
        row = self.db.execute(
            "SELECT * FROM snapshot_progress WHERE project_id = ? AND note_id = ?",
            (project_id, note_id),
        ).fetchone()
        if row is None:
            return (1, "[]", None)
        # A read-only open of an older file may lack the column (no migration).
        columns = set(row.keys())  # sqlite3.Row's `in` tests values, not names
        previous = row["previous_ids"] if "previous_ids" in columns else None
        return (int(row["next_page"]), str(row["discussions"]), previous)

    def save_snapshot_progress(
        self,
        project_id: int,
        note_id: int,
        next_page: int,
        discussions: str,
        previous_ids: str | None = None,
    ) -> None:
        if self.readonly:
            self._mem_progress[(project_id, note_id)] = (
                next_page,
                discussions,
                previous_ids,
            )
            return
        with self.tx():
            self.db.execute(
                "INSERT INTO snapshot_progress(project_id, note_id, next_page, "
                "discussions, previous_ids, updated_at) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(project_id, note_id) DO UPDATE SET "
                "next_page = excluded.next_page, discussions = excluded.discussions, "
                "previous_ids = excluded.previous_ids, "
                "updated_at = excluded.updated_at",
                (project_id, note_id, next_page, discussions, previous_ids, now_iso()),
            )

    def clear_snapshot_progress(self, project_id: int, note_id: int) -> None:
        if self.readonly:
            # Cover the durable row too, which a dry run cannot delete.
            self._mem_progress[(project_id, note_id)] = (1, "[]", None)
            return
        with self.tx():
            self.db.execute(
                "DELETE FROM snapshot_progress WHERE project_id = ? AND note_id = ?",
                (project_id, note_id),
            )

    def by_status(self, *statuses: str) -> list[sqlite3.Row]:
        marks = ",".join("?" * len(statuses))
        return self.db.execute(
            f"SELECT * FROM requests WHERE status IN ({marks}) "
            "ORDER BY project_id, note_id",
            statuses,
        ).fetchall()

    def counts(self) -> dict[str, int]:
        return {
            row[0]: row[1]
            for row in self.db.execute(
                "SELECT status, COUNT(*) FROM requests GROUP BY status ORDER BY status"
            )
        }

    # --- poll state -------------------------------------------------------------

    def poll_row(self, project_id: int, scan: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM poll_state WHERE project_id = ? AND scan = ?",
            (project_id, scan),
        ).fetchone()

    def cursor(self, project_id: int, scan: str) -> str | None:
        """A scan's saved cursor JSON (a dry run's lives in memory)."""
        if (project_id, scan) in self._mem_cursors:
            return self._mem_cursors[(project_id, scan)]
        row = self.poll_row(project_id, scan)
        return row["cursor"] if row else None

    def poll_rows(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM poll_state ORDER BY project_id, scan"
        ).fetchall()

    def save_cursor(self, project_id: int, scan: str, cursor: str) -> None:
        if self.readonly:
            self._mem_cursors[(project_id, scan)] = cursor
            return
        with self.tx():
            self.db.execute(
                "INSERT INTO poll_state(project_id, scan, cursor) VALUES (?, ?, ?) "
                "ON CONFLICT(project_id, scan) DO UPDATE SET cursor = excluded.cursor",
                (project_id, scan, cursor),
            )

    def poll_ok(self, project_id: int) -> None:
        with self.tx():
            self.db.execute(
                "INSERT INTO poll_state(project_id, scan, last_ok, failures) "
                "VALUES (?, 'project', ?, 0) ON CONFLICT(project_id, scan) DO UPDATE "
                "SET last_ok = excluded.last_ok, failures = 0, retry_after = NULL",
                (project_id, now_iso()),
            )

    def poll_failed(self, project_id: int, error: str, retry_after: str) -> int:
        with self.tx():
            self.db.execute(
                "INSERT INTO poll_state(project_id, scan, last_error, failures, retry_after) "
                "VALUES (?, 'project', ?, 1, ?) ON CONFLICT(project_id, scan) DO UPDATE "
                "SET last_error = excluded.last_error, failures = failures + 1, "
                "retry_after = excluded.retry_after",
                (project_id, error[:300], retry_after),
            )
        row = self.poll_row(project_id, "project")
        return int(row["failures"]) if row else 1


def _cand_row(c: Any, ts: str) -> dict[str, Any]:
    return {
        "project_id": c.project_id,
        "note_id": c.note_id,
        "noteable_type": c.noteable_type,
        "noteable_iid": c.noteable_iid,
        "event_created_at": c.event_created_at.isoformat(),
        "origin": c.origin,
        "queued_at": ts,
    }


@contextmanager
def instance_lock(state_dir: Path) -> Iterator[None]:
    """Hold the single-instance lock for the state directory, or fail at once."""
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = state_dir / LOCK_NAME
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        os.chmod(path, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StateError("another intake process holds the state lock") from None
        yield
    finally:
        os.close(fd)


def private_files(state_dir: Path) -> dict[str, int]:
    """Mode bits of every file in the state dir (for checks and tests)."""
    return {
        p.name: p.stat().st_mode & 0o777 for p in state_dir.iterdir() if p.is_file()
    }


def row_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return None if row is None else dict(zip(row.keys(), tuple(row), strict=True))
