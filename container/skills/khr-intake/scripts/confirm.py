"""Confirm that the host accepted an injected line, by reading the session DB.

A successful ``sendall()`` only says the bytes left this process. The CLI
socket sends no acknowledgement. The host's router writes each accepted message
as a ``messages_in`` row in the target session's ``inbound.db``
(docs/db-session.md §2.1). So intake confirms there, read-only.

Each injection carries a unique id. Intake stores it with the intent and ends
the sent text with the line ``khr-injection: <id>`` (``token_line``). A row
confirms the injection only when all of these hold:

1. It is in the session that the router would pick for this line, worked
   out as ``src/router.ts`` does (``routeInbound`` → ``deliverToAgent`` →
   ``resolveSession``), from the central DB (``<dataDir>/v2.db``, read-only)
   and the target channel's thread facts (``ThreadPolicy``):

   - the messaging group is the one with the configured channel type and
     platform id, and ``instance`` equal to the channel type (intake sends no
     instance);
   - threading is on when the wiring's ``threads`` column (NULL inherits the
     channel's declared default for a DM or a group chat) asks for it AND the
     channel adapter supports threads (``resolveThreadPolicy``). When it is
     off, the router drops the thread: the row's ``thread_id`` is NULL;
   - the session mode is the wiring's ``session_mode``, except that
     threading on in a group chat (``is_group`` not 0) makes it
     ``per-thread`` unless it is ``agent-shared``;
   - ``per-thread``: the session of this messaging group and the effective
     thread (for a ``dashboard`` channel with no such session, the agent
     group's session for that thread: the router's cross-channel fallback);
     ``shared``: the session of this messaging group with no thread;
     ``agent-shared``: the agent group's newest session (not a ``system:``
     task lane);
   - every lookup uses the filters and order of ``src/db/sessions.ts``
     (``findSessionForAgent``, ``findSessionByAgentThread``,
     ``findSessionByAgentGroup``): only ``status = 'active'`` sessions of the
     sender's privilege (``sessionPrivilege``), one row each. So a closed
     session or a session of the other privilege never stops the fallback.
     The router's ``gh-issue``/``gh-pr`` thread collapse does not apply:
     intake's threads are ``khr:…``.

2. Its ``channel_type`` and ``platform_id`` are this line's, and its
   ``thread_id`` is the effective thread (NULL when threading is off).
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
from dataclasses import dataclass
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


@dataclass(frozen=True)
class ThreadPolicy:
    """The target channel's thread facts, which live in adapter code, not the DB.

    ``supports_threads`` is the adapter's capability; ``dm`` and ``group`` are
    its declared ``threads`` defaults (``ChannelDefaults``). An adapter with no
    declaration falls back to its capability in both contexts
    (``fallbackChannelDefaults``). The dashboard adapter declares
    ``supportsThreads: true`` and no defaults, so all three are true.
    """

    supports_threads: bool
    dm: bool
    group: bool

    @classmethod
    def for_channel(cls, channel_type: str) -> ThreadPolicy:
        if channel_type == "dashboard":
            return cls(True, True, True)
        raise ValueError(f"no known thread policy for channel {channel_type!r}")

    def enabled(self, wiring_threads: int | None, is_group: bool) -> bool:
        """``resolveThreadPolicy`` in src/channels/channel-defaults.ts."""
        inherited = self.group if is_group else self.dm
        wanted = inherited if wiring_threads is None else wiring_threads != 0
        return wanted and self.supports_threads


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
        policy: ThreadPolicy | None = None,
        privilege: str = "open",
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.data_dir = data_dir
        self.agent_group_id = agent_group_id
        self.channel_type = channel_type
        self.platform_id = platform_id
        self.policy = policy or ThreadPolicy.for_channel(channel_type)
        if privilege not in ("open", "closed"):
            raise ValueError("privilege is open or closed")
        self.privilege = privilege
        self.sleep = sleep
        self.clock = clock

    def route(self, thread: str) -> tuple[list[str], str | None]:
        """(session ids, effective thread) for a line to ``thread``, as the router."""
        central = self.data_dir / "v2.db"
        if not central.is_file():
            return [], None
        db = _ro(central)
        db.row_factory = sqlite3.Row
        try:
            wiring = db.execute(
                "SELECT m.id AS mg, m.is_group, w.session_mode, w.threads "
                "FROM messaging_groups m "
                "JOIN messaging_group_agents w ON w.messaging_group_id = m.id "
                "WHERE m.channel_type = ? AND m.platform_id = ? AND m.instance = ? "
                "AND w.agent_group_id = ?",
                (
                    self.channel_type,
                    self.platform_id,
                    self.channel_type,
                    self.agent_group_id,
                ),
            ).fetchone()
            if wiring is None:
                return [], None
            is_group = bool(wiring["is_group"])
            threads_on = self.policy.enabled(wiring["threads"], is_group)
            effective = thread if threads_on else None
            mode = wiring["session_mode"] or "shared"
            if threads_on and mode != "agent-shared" and is_group:
                mode = "per-thread"
            group, mg, priv = self.agent_group_id, wiring["mg"], self.privilege
            # The lookups of src/db/sessions.ts, with their filters (active
            # status, the sender's privilege) and their order, one row each.
            if mode == "agent-shared":
                # findSessionByAgentGroup
                rows = db.execute(
                    "SELECT id FROM sessions WHERE agent_group_id = ? "
                    "AND status = 'active' AND NOT (messaging_group_id IS NULL "
                    "AND thread_id IS NOT NULL AND thread_id LIKE 'system:%') "
                    "AND privilege = ? ORDER BY created_at DESC LIMIT 1",
                    (group, priv),
                ).fetchall()
            else:
                # findSessionForAgent; shared mode looks up with no thread.
                lookup = None if mode == "shared" else effective
                rows = db.execute(
                    "SELECT id FROM sessions WHERE agent_group_id = ? "
                    "AND messaging_group_id = ? AND thread_id IS ? "
                    "AND status = 'active' AND privilege = ? LIMIT 1",
                    (group, mg, lookup, priv),
                ).fetchall()
                if not rows and lookup is not None and self.channel_type == "dashboard":
                    # The router's cross-channel fallback: findSessionByAgentThread.
                    rows = db.execute(
                        "SELECT id FROM sessions WHERE agent_group_id = ? "
                        "AND thread_id = ? AND status = 'active' AND privilege = ? "
                        "ORDER BY created_at ASC, id ASC LIMIT 1",
                        (group, lookup, priv),
                    ).fetchall()
            return [str(r[0]) for r in rows], effective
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
        sessions, effective = self.route(thread)
        for session in sessions:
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
                    "AND thread_id IS ? AND instr(content, ?) > 0",
                    (self.channel_type, self.platform_id, effective, injection_id),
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
