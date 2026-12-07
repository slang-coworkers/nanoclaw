"""SQLite state for the shadow comparison (standard library only).

``<stateDir>/shadow.sqlite3``, mode 0600 in a 0700 directory, ``journal_mode=DELETE``
and ``synchronous=FULL``, like intake's state. ``<stateDir>/shadow.lock`` holds an
exclusive ``flock`` for ``collect``, ``compare`` and ``run``.

- ``pairs``: one row per ``(project_id, note_id)``: the thread, both sides'
  normalized snapshots (JSON) and their fingerprint (SHA-256 of the canonical
  JSON of both sides).
- ``verdicts``: the comparison of a pair at a fingerprint. ``final`` rows are
  never recomputed while the fingerprint is the same, so a re-run neither
  re-reads GitLab for them nor asks the judge again.
- ``threads``: the issue or MR threads known to hold requests, each with a
  note cursor (the newest note id seen by the last complete read) and, while a
  read is under way, its progress (next notes page, the source account's
  notes read so far with their author ids, and every GET answer of the MR
  reads), bound to a collection identity. A run that stops at the request
  budget resumes there; a different identity or ``--refresh`` starts over.
- ``meta``: ``collect-cursor`` (the last item served and, after a budget
  stop, the interrupted item the next run starts with) and ``discover`` (the
  discovery window and its next events page), so no item starves another.

A verdict's fingerprint is the pair's fingerprint combined with the policy
digest (thresholds, prose extensions, source identity, judge settings, every
script and ``POLICY_VERSION``), so a policy or code change re-compares every pair.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS pairs (
  project_id INTEGER NOT NULL,
  note_id INTEGER NOT NULL,
  thread TEXT NOT NULL,
  ours TEXT,
  eric TEXT,
  fingerprint TEXT NOT NULL,
  PRIMARY KEY (project_id, note_id)
);
CREATE TABLE IF NOT EXISTS verdicts (
  project_id INTEGER NOT NULL,
  note_id INTEGER NOT NULL,
  fingerprint TEXT NOT NULL,
  status TEXT NOT NULL,
  source TEXT NOT NULL,
  dimensions TEXT NOT NULL,
  reasons TEXT NOT NULL,
  judge_attempts INTEGER NOT NULL DEFAULT 0,
  judge_error TEXT,
  final INTEGER NOT NULL,
  PRIMARY KEY (project_id, note_id)
);
CREATE TABLE IF NOT EXISTS threads (
  project_id INTEGER NOT NULL,
  kind TEXT NOT NULL,
  iid INTEGER NOT NULL,
  cursor INTEGER NOT NULL DEFAULT 0,
  progress TEXT,
  PRIMARY KEY (project_id, kind, iid)
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class StateError(RuntimeError):
    pass


def fingerprint(ours: Any, eric: Any) -> str:
    data = json.dumps(
        {"ours": ours, "eric": eric}, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def verdict_fingerprint(pair_fingerprint: str, policy: str) -> str:
    return hashlib.sha256(f"{pair_fingerprint}:{policy}".encode()).hexdigest()


def _private_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink() or not path.is_dir():
        raise StateError(f"{path} is not a directory")
    os.chmod(path, 0o700)


class Store:
    def __init__(self, state_dir: Path, readonly: bool = False):
        self.path = state_dir / "shadow.sqlite3"
        self.lock_fd: int | None = None
        if readonly:
            if not self.path.is_file():
                self.con = sqlite3.connect(":memory:")
                self.con.executescript(SCHEMA)
                return
            self.con = sqlite3.connect(f"file:{self.path.resolve()}?mode=ro", uri=True)
            return
        _private_dir(state_dir)
        fd = os.open(
            state_dir / "shadow.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600
        )
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            raise StateError("another shadow process holds the lock") from None
        self.lock_fd = fd
        if not self.path.exists():
            os.close(
                os.open(
                    self.path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
                )
            )
        os.chmod(self.path, 0o600)
        self.con = sqlite3.connect(self.path)
        self.con.execute("PRAGMA journal_mode=DELETE")
        self.con.execute("PRAGMA synchronous=FULL")
        self.con.executescript(SCHEMA)
        self.con.commit()

    def close(self) -> None:
        self.con.close()
        if self.lock_fd is not None:
            os.close(self.lock_fd)
            self.lock_fd = None

    # --- pairs -----------------------------------------------------------------

    def pairs(self) -> dict[tuple[int, int], dict[str, Any]]:
        out = {}
        for pid, note, thread, ours, eric, fp in self.con.execute(
            "SELECT project_id, note_id, thread, ours, eric, fingerprint FROM pairs "
            "ORDER BY project_id, note_id"
        ):
            out[(pid, note)] = {
                "thread": json.loads(thread),
                "ours": json.loads(ours) if ours else None,
                "eric": json.loads(eric) if eric else None,
                "fingerprint": fp,
            }
        return out

    def save_pairs(self, pairs: dict[tuple[int, int], dict[str, Any]]) -> None:
        with self.con:
            for (pid, note), p in sorted(pairs.items()):
                if p["ours"] is None and p["eric"] is None:
                    for table in ("pairs", "verdicts"):
                        self.con.execute(
                            f"DELETE FROM {table} WHERE project_id = ? AND note_id = ?",
                            (pid, note),
                        )
                    continue
                self.con.execute(
                    "INSERT INTO pairs (project_id, note_id, thread, ours, eric, fingerprint) "
                    "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (project_id, note_id) DO UPDATE SET "
                    "thread = excluded.thread, ours = excluded.ours, eric = excluded.eric, "
                    "fingerprint = excluded.fingerprint",
                    (
                        pid,
                        note,
                        json.dumps(p["thread"], sort_keys=True),
                        json.dumps(p["ours"], sort_keys=True)
                        if p["ours"] is not None
                        else None,
                        json.dumps(p["eric"], sort_keys=True)
                        if p["eric"] is not None
                        else None,
                        fingerprint(p["ours"], p["eric"]),
                    ),
                )

    # --- threads ---------------------------------------------------------------

    def threads(self) -> dict[tuple[int, str, int], dict[str, Any]]:
        return {
            (pid, kind, iid): {
                "cursor": cursor,
                "progress": json.loads(progress) if progress else None,
            }
            for pid, kind, iid, cursor, progress in self.con.execute(
                "SELECT project_id, kind, iid, cursor, progress FROM threads"
            )
        }

    def add_threads(self, threads: set[tuple[int, str, int]]) -> None:
        with self.con:
            self.con.executemany(
                "INSERT OR IGNORE INTO threads (project_id, kind, iid) VALUES (?, ?, ?)",
                sorted(threads),
            )

    def set_thread(
        self,
        key: tuple[int, str, int],
        progress: dict | None,
        cursor: int | None = None,
    ) -> None:
        with self.con:
            self.con.execute(
                "INSERT OR IGNORE INTO threads (project_id, kind, iid) VALUES (?, ?, ?)",
                key,
            )
            self.con.execute(
                "UPDATE threads SET progress = ?, cursor = COALESCE(?, cursor) "
                "WHERE project_id = ? AND kind = ? AND iid = ?",
                (
                    json.dumps(progress, sort_keys=True) if progress else None,
                    cursor,
                    *key,
                ),
            )

    # --- meta ------------------------------------------------------------------

    def get_meta(self, key: str) -> str | None:
        row = self.con.execute(
            "SELECT value FROM meta WHERE key = ?", (key,)
        ).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self.con:
            self.con.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    # --- verdicts --------------------------------------------------------------

    def verdicts(self) -> dict[tuple[int, int], dict[str, Any]]:
        out = {}
        for row in self.con.execute(
            "SELECT project_id, note_id, fingerprint, status, source, dimensions, reasons, "
            "judge_attempts, judge_error, final FROM verdicts ORDER BY project_id, note_id"
        ):
            out[(row[0], row[1])] = {
                "fingerprint": row[2],
                "status": row[3],
                "source": row[4],
                "dimensions": json.loads(row[5]),
                "reasons": json.loads(row[6]),
                "judgeAttempts": row[7],
                "judgeError": row[8],
                "final": bool(row[9]),
            }
        return out

    def save_verdict(self, key: tuple[int, int], v: dict[str, Any]) -> None:
        with self.con:
            self.con.execute(
                "INSERT INTO verdicts (project_id, note_id, fingerprint, status, source, "
                "dimensions, reasons, judge_attempts, judge_error, final) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (project_id, note_id) "
                "DO UPDATE SET fingerprint = excluded.fingerprint, status = excluded.status, "
                "source = excluded.source, dimensions = excluded.dimensions, "
                "reasons = excluded.reasons, judge_attempts = excluded.judge_attempts, "
                "judge_error = excluded.judge_error, final = excluded.final",
                (
                    key[0],
                    key[1],
                    v["fingerprint"],
                    v["status"],
                    v["source"],
                    json.dumps(v["dimensions"], sort_keys=True),
                    json.dumps(v["reasons"]),
                    v["judgeAttempts"],
                    v["judgeError"],
                    int(v["final"]),
                ),
            )
