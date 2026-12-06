"""Regressions for the fourth review round: session status and privilege."""

from __future__ import annotations

import shutil

from intake import ConfigError
from test_pipeline import Base
from world import PID, FakeHost, set_todos, todo

THREAD = "khr:p7:issue:5"


class SessionFilterTests(Base):
    """Confirmation skips closed and other-privilege sessions, as the router does."""

    def host(self, **kw) -> FakeHost:
        shutil.rmtree(self.env.dir / "data")
        self.env.host = FakeHost(
            self.env.dir / "data", "dashboard", "dashboard:khr", **kw
        )
        return self.env.host

    def status(self) -> str:
        self.env.config_doc["confirmTimeoutSeconds"] = 0
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        return it.store.get(PID, 11)["status"]

    def inbound_rows(self, sid: str) -> int:
        import sqlite3

        path = self.env.dir / "data" / "v2-sessions" / "ag-1" / sid / "inbound.db"
        db = sqlite3.connect(path)
        try:
            return db.execute("SELECT COUNT(*) FROM messages_in").fetchone()[0]
        finally:
            db.close()

    def test_closed_session_falls_back_to_the_cross_channel_session(self) -> None:
        host = self.host(session_mode="per-thread")
        host.add_session("sess-old", THREAD, status="closed")
        host.add_session("sess-a2a", THREAD, mg="mg-other")
        self.assertEqual(self.status(), "injected")
        # The router wrote the line into the active cross-channel session.
        self.assertEqual(self.inbound_rows("sess-a2a"), 1)
        self.assertEqual(self.inbound_rows("sess-old"), 0)

    def test_other_privilege_session_is_skipped(self) -> None:
        host = self.host(session_mode="per-thread")
        host.add_session("sess-closed-priv", THREAD, privilege="closed")
        self.assertEqual(self.status(), "injected")
        self.assertEqual(self.inbound_rows("sess-closed-priv"), 0)

    def test_other_privilege_session_with_cross_channel_fallback(self) -> None:
        host = self.host(session_mode="per-thread")
        host.add_session("sess-closed-priv", THREAD, privilege="closed")
        host.add_session("sess-a2a", THREAD, mg="mg-other")
        self.assertEqual(self.status(), "injected")
        self.assertEqual(self.inbound_rows("sess-a2a"), 1)

    def test_shared_mode_skips_a_closed_session(self) -> None:
        host = self.host(session_mode="shared", threads=0)
        host.add_session("sess-old", None, status="closed")
        self.assertEqual(self.status(), "injected")
        self.assertEqual(self.inbound_rows("sess-old"), 0)

    def test_agent_shared_takes_the_newest_active_session(self) -> None:
        host = self.host(session_mode="agent-shared")
        host.add_session("sess-old", None, created_at="2026-12-01T00:00:00Z")
        host.add_session("sess-new", None, created_at="2026-12-02T00:00:00Z")
        host.add_session(
            "sess-closed", None, status="closed", created_at="2026-12-03T00:00:00Z"
        )
        self.assertEqual(self.status(), "injected")
        self.assertEqual(self.inbound_rows("sess-new"), 1)

    def test_closed_privilege_install(self) -> None:
        host = self.host(session_mode="per-thread", privilege="closed")
        host.add_session("sess-open", THREAD, privilege="open")
        self.env.config_doc["sessionPrivilege"] = "closed"
        self.assertEqual(self.status(), "injected")
        self.assertEqual(self.inbound_rows("sess-open"), 0)

    def test_wrong_privilege_config_fails_closed(self) -> None:
        # The host routes the CLI sender to an open session, but the config
        # says closed: never confirmed, so needs-operator, never a resend.
        self.host(session_mode="per-thread")
        self.env.config_doc["sessionPrivilege"] = "closed"
        self.assertEqual(self.status(), "needs-operator")
        self.assertEqual(len(self.env.sent), 1)

    def test_privilege_config_values(self) -> None:
        self.env.config_doc["sessionPrivilege"] = "admin"
        with self.assertRaises(ConfigError):
            self.env.config()
