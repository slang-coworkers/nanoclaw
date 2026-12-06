"""Confirm that the host accepted an injected line, by reading the session DB.

A successful ``sendall()`` only says the bytes left this process. The CLI
socket sends no acknowledgement. The host's router writes each accepted message
as a ``messages_in`` row in the target session's ``inbound.db``
(docs/db-session.md §2.1). So intake confirms there, read-only:

1. In the central DB (``<dataDir>/v2.db``), find the sessions of the messaging
   group that the injection routes to: ``messaging_groups.channel_type`` and
   ``platform_id`` (docs/db-central.md, ``sessions`` and ``messaging_groups``).
2. Open each session's ``<dataDir>/v2-sessions/<agent_group_id>/<session_id>/inbound.db``
   with ``mode=ro`` and look for a ``messages_in`` row with the same channel
   type and platform id whose content holds this job's command line.
3. Poll until a row appears or the timeout passes.

Every database is opened read-only. Nothing here writes.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

POLL_SECONDS = 0.25


def _ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)


def job_needles(job: str) -> tuple[str, str]:
    """The command line as raw text and as JSON-escaped text."""
    line = f"/khr-implement job={job}"
    return line + "\n", line + "\\n"


class InboundConfirmer:
    def __init__(
        self,
        data_dir: Path,
        channel_type: str,
        platform_id: str,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.data_dir = data_dir
        self.channel_type = channel_type
        self.platform_id = platform_id
        self.sleep = sleep
        self.clock = clock

    def _sessions(self) -> list[tuple[str, str]]:
        central = self.data_dir / "v2.db"
        if not central.is_file():
            return []
        db = _ro(central)
        try:
            return [
                (str(r[0]), str(r[1]))
                for r in db.execute(
                    "SELECT s.agent_group_id, s.id FROM sessions s "
                    "JOIN messaging_groups m ON m.id = s.messaging_group_id "
                    "WHERE m.channel_type = ? AND m.platform_id = ?",
                    (self.channel_type, self.platform_id),
                )
            ]
        finally:
            db.close()

    def _found(self, job: str) -> bool:
        raw, escaped = job_needles(job)
        for group, session in self._sessions():
            if "/" in group or "/" in session or group in ("", ".", ".."):
                continue
            path = self.data_dir / "v2-sessions" / group / session / "inbound.db"
            if not path.is_file():
                continue
            try:
                db = _ro(path)
            except sqlite3.Error:
                continue
            try:
                row = db.execute(
                    "SELECT 1 FROM messages_in WHERE channel_type = ? "
                    "AND platform_id = ? AND (instr(content, ?) > 0 "
                    "OR instr(content, ?) > 0) LIMIT 1",
                    (self.channel_type, self.platform_id, raw, escaped),
                ).fetchone()
            except sqlite3.Error:
                row = None
            finally:
                db.close()
            if row:
                return True
        return False

    def confirmed(self, job: str, timeout: float) -> bool:
        """True once the job's line is in a session's inbound.db; False after ``timeout``."""
        deadline = self.clock() + timeout
        while True:
            try:
                if self._found(job):
                    return True
            except sqlite3.Error:
                pass
            if self.clock() >= deadline:
                return False
            self.sleep(POLL_SECONDS)
