"""Confirm that the host accepted an injected line, by reading the session DB.

A successful ``sendall()`` only says the bytes left this process. The CLI
socket sends no acknowledgement. The host's router writes each accepted message
as a ``messages_in`` row in the target session's ``inbound.db``
(docs/db-session.md §2.1). So intake confirms there, read-only.

Each injection carries a unique id. Intake stores it with the intent and ends
the sent text with the line ``khr-injection: <id>`` (``token_line``). A row
confirms the injection only when all of these hold:

1. It is in a session that the router would pick for this line. Intake reads
   the central DB (``<dataDir>/v2.db``): the messaging group with the
   configured channel type and platform id, the wiring of the configured agent
   group to it (``messaging_group_agents.session_mode``), and then the
   sessions of that agent group:

   - ``per-thread``: the session for this messaging group and thread (or, for
     a ``dashboard`` channel, the agent group's session for this thread, as
     the router's cross-channel fallback does);
   - ``shared``: the session for this messaging group with no thread;
   - ``agent-shared``: the agent group's sessions.

2. Its ``channel_type``, ``platform_id`` and ``thread_id`` are this line's.
3. It is a waking chat row: ``kind = 'chat'`` and ``trigger = 1``.
4. Its content is the CLI channel's shape, sent by the CLI sender
   (``sender = 'cli'``, ``senderId = 'cli:local'``; src/channels/cli.ts).
5. The last line of its text is exactly this injection's token line. Quoted
   text, a token in the middle of a message, or an older message for the same
   job never match.
6. Its timestamp is not before the intent (with a small clock margin).

Every database is opened read-only. Nothing here writes.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

POLL_SECONDS = 0.25
CLI_SENDER = "cli"
CLI_SENDER_ID = "cli:local"
TOKEN_PREFIX = "khr-injection: "
CLOCK_MARGIN = timedelta(seconds=5)
_SAFE_ID = re.compile(r"^[A-Za-z0-9._:-]+$")
_TOKEN = re.compile(r"^[0-9a-f]{32}$")


def token_line(injection_id: str) -> str:
    if not _TOKEN.match(injection_id):
        raise ValueError("an injection id is 32 lowercase hex characters")
    return TOKEN_PREFIX + injection_id


def _ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)


def _ts(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


class InboundConfirmer:
    def __init__(
        self,
        data_dir: Path,
        agent_group_id: str,
        channel_type: str,
        platform_id: str,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.data_dir = data_dir
        self.agent_group_id = agent_group_id
        self.channel_type = channel_type
        self.platform_id = platform_id
        self.sleep = sleep
        self.clock = clock

    def sessions(self, thread: str) -> list[str]:
        """Session ids the router would use for a line to ``thread``."""
        central = self.data_dir / "v2.db"
        if not central.is_file():
            return []
        db = _ro(central)
        try:
            wiring = db.execute(
                "SELECT m.id, w.session_mode FROM messaging_groups m "
                "JOIN messaging_group_agents w ON w.messaging_group_id = m.id "
                "WHERE m.channel_type = ? AND m.platform_id = ? "
                "AND w.agent_group_id = ?",
                (self.channel_type, self.platform_id, self.agent_group_id),
            ).fetchall()
            ids: list[str] = []
            for mg, mode in wiring:
                if mode == "per-thread":
                    rows = db.execute(
                        "SELECT id FROM sessions WHERE agent_group_id = ? "
                        "AND messaging_group_id = ? AND thread_id = ?",
                        (self.agent_group_id, mg, thread),
                    ).fetchall()
                    if not rows and self.channel_type == "dashboard":
                        rows = db.execute(
                            "SELECT id FROM sessions WHERE agent_group_id = ? "
                            "AND thread_id = ?",
                            (self.agent_group_id, thread),
                        ).fetchall()
                elif mode == "agent-shared":
                    rows = db.execute(
                        "SELECT id FROM sessions WHERE agent_group_id = ?",
                        (self.agent_group_id,),
                    ).fetchall()
                else:
                    rows = db.execute(
                        "SELECT id FROM sessions WHERE agent_group_id = ? "
                        "AND messaging_group_id = ? AND thread_id IS NULL",
                        (self.agent_group_id, mg),
                    ).fetchall()
                ids += [str(r[0]) for r in rows]
            return ids
        finally:
            db.close()

    def _matches(self, content: str, line: str) -> bool:
        try:
            doc = json.loads(content)
        except (TypeError, ValueError):
            return False
        if (
            not isinstance(doc, dict)
            or doc.get("sender") != CLI_SENDER
            or doc.get("senderId") != CLI_SENDER_ID
            or not isinstance(doc.get("text"), str)
        ):
            return False
        lines = doc["text"].split("\n")
        return lines[-1] == line

    def found(self, injection_id: str, thread: str, since: datetime) -> bool:
        line = token_line(injection_id)
        group = self.agent_group_id
        if not _SAFE_ID.match(group) or group in (".", ".."):
            return False
        for session in self.sessions(thread):
            if not _SAFE_ID.match(session) or session in (".", ".."):
                continue
            path = self.data_dir / "v2-sessions" / group / session / "inbound.db"
            if not path.is_file():
                continue
            try:
                db = _ro(path)
            except sqlite3.Error:
                continue
            try:
                rows = db.execute(
                    "SELECT content, timestamp FROM messages_in WHERE kind = 'chat' "
                    "AND trigger = 1 AND channel_type = ? AND platform_id = ? "
                    "AND thread_id = ? AND instr(content, ?) > 0",
                    (self.channel_type, self.platform_id, thread, injection_id),
                ).fetchall()
            except sqlite3.Error:
                rows = []
            finally:
                db.close()
            for content, stamp in rows:
                when = _ts(stamp)
                if when is None or when < since - CLOCK_MARGIN:
                    continue
                if self._matches(content, line):
                    return True
        return False

    def confirmed(
        self, injection_id: str, thread: str, since: datetime, timeout: float
    ) -> bool:
        """True once the line is in the right session; False after ``timeout``."""
        deadline = self.clock() + timeout
        while True:
            try:
                if self.found(injection_id, thread, since):
                    return True
            except sqlite3.Error:
                pass
            if self.clock() >= deadline:
                return False
            self.sleep(POLL_SECONDS)
