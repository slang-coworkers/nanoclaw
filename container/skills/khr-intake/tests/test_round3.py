"""Regressions for the third review round: one test class per issue."""

from __future__ import annotations

import itertools
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from unittest import mock

import staging
from intake import ConfigError
from test_pipeline import Base
from world import PID, FakeHost, set_todos, todo

THREAD = "khr:p7:issue:5"


class ThreadPolicyTests(Base):
    """Issue 1: confirmation follows the router's thread policy and session mode."""

    def host(self, **kw) -> FakeHost:
        shutil.rmtree(self.env.dir / "data")
        self.env.host = FakeHost(
            self.env.dir / "data", "dashboard", "dashboard:khr", **kw
        )
        return self.env.host

    def injected(self) -> str:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        status = it.store.get(PID, 11)["status"]
        it.store.close()
        self.stores.remove(it.store)
        return status

    def test_every_mode_with_threading_on_and_off(self) -> None:
        modes = ("shared", "per-thread", "agent-shared")
        for mode, threads, is_group in itertools.product(modes, (None, 1, 0), (1, 0)):
            with self.subTest(mode=mode, threads=threads, is_group=is_group):
                self.tearDown()
                self.setUp()
                self.host(session_mode=mode, threads=threads, is_group=is_group)
                self.assertEqual(self.injected(), "injected")

    def test_shared_wiring_with_threading_routes_per_thread(self) -> None:
        # Shared wiring, threading on, group chat: the router picks a
        # per-thread session. A row in the no-thread session does not count.
        host = self.host(session_mode="shared")
        self.assertEqual(host.effective(THREAD), ("per-thread", THREAD))
        self.env.config_doc["confirmTimeoutSeconds"] = 0

        def wrong_session(text: str, to: dict) -> None:
            self.env.sent.append((text, to))
            thread = host.effective(to["threadId"])[1]
            path = host.session(None, "shared") / "inbound.db"
            db = sqlite3.connect(path)
            db.execute(
                "INSERT INTO messages_in VALUES ('x', 2, 'chat', ?, 'pending', 1, "
                "?, ?, ?, ?)",
                (
                    datetime.now(timezone.utc).isoformat(),
                    to["platformId"],
                    to["channelType"],
                    thread,
                    json.dumps(
                        {"text": text, "sender": "cli", "senderId": "cli:local"}
                    ),
                ),
            )
            db.commit()
            db.close()

        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake(sender=wrong_session)
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "needs-operator")

    def test_threading_off_drops_the_thread(self) -> None:
        host = self.host(session_mode="shared", threads=0)
        self.assertEqual(host.effective(THREAD), ("shared", None))
        self.assertEqual(self.injected(), "injected")
        # A row that kept the thread id is not what the router writes.
        self.tearDown()
        self.setUp()
        host = self.host(session_mode="shared", threads=0)
        self.env.config_doc["confirmTimeoutSeconds"] = 0

        def kept_thread(text: str, to: dict) -> None:
            self.env.sent.append((text, to))
            host.write(
                to,
                {"text": text, "sender": "cli", "senderId": "cli:local"},
                row_thread=to["threadId"],
            )

        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake(sender=kept_thread)
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "needs-operator")

    def test_adapter_without_threads(self) -> None:
        self.env.config_doc["channelThreads"] = {
            "supportsThreads": False,
            "dm": True,
            "group": True,
        }
        self.host(session_mode="shared", supports_threads=False)
        self.assertEqual(self.injected(), "injected")

    def test_declared_defaults_off(self) -> None:
        self.env.config_doc["channelThreads"] = {
            "supportsThreads": True,
            "dm": False,
            "group": False,
        }
        self.host(session_mode="shared", declared_threads=False)
        self.assertEqual(self.injected(), "injected")

    def test_channel_threads_config(self) -> None:
        self.env.config_doc["channelType"] = "slack"
        with self.assertRaises(ConfigError):
            self.env.config()
        self.env.config_doc["channelThreads"] = {"supportsThreads": True}
        with self.assertRaises(ConfigError):
            self.env.config()
        self.env.config_doc["channelThreads"] = {
            "supportsThreads": True,
            "dm": False,
            "group": True,
        }
        self.assertTrue(self.env.config().thread_policy.group)


class StagingFailureHoldsLaneTests(Base):
    """Issue 2: a retryable staging failure keeps note order in the thread."""

    def test_n24_waits_for_a_failed_n11(self) -> None:
        set_todos(self.env.routes, [todo(1, 11), todo(2, 24)])
        real = staging.stage
        calls: list[str] = []

        def flaky(anchor, parts, job, files, uid=None):
            calls.append(job)
            if job == "p7-i5-n11" and calls.count(job) == 1:
                raise OSError("disk full")
            return real(anchor, parts, job, files, uid)

        it = self.intake()
        with mock.patch.object(staging, "stage", flaky):
            it.poll_once()
            self.assertEqual(self.env.sent, [])
            self.assertIsNone(it.store.get(PID, 11))
            self.assertIsNone(it.store.get(PID, 24))
            self.assertIn("stage-failed", [e["event"] for e in self.env.events()])
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])


class PersistedProjectInitTests(Base):
    """Issue 3: a fresh process spends its budget on the saved sweep."""

    def test_fresh_one_request_instances_make_progress(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 10
        self.env.config_doc["maxRequestsPerProject"] = 15
        self.env.config_doc["drainRequests"] = 14
        set_todos(self.env.routes, [todo(1, 11)])
        for _ in range(8):
            it = self.intake()  # a new process: new store, new source
            it.poll_once()
            it.store.close()
            self.stores.remove(it.store)
        self.assertEqual(self.jobs(), ["p7-i5-n11"])
        lists = {
            u.split("?", 1)[1] for u in self.env.fake.requests if "/api/v4/todos?" in u
        }
        self.assertEqual(len({tuple(sorted(q.split("&"))) for q in lists}), 4)


class DrainFloorTests(Base):
    """Issue 4: option (a), a drain budget that one resolution segment fits in."""

    def test_reproduced_config_is_refused(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 10
        self.env.config_doc["maxRequestsPerProject"] = 2
        self.env.config_doc["drainRequests"] = 1
        with self.assertRaises(ConfigError) as cm:
            self.env.config()
        self.assertIn("at least 14", str(cm.exception))

    def test_floor_follows_snapshot_pages(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 2
        self.env.config_doc["maxRequestsPerProject"] = 7
        self.env.config_doc["drainRequests"] = 5
        with self.assertRaises(ConfigError):
            self.env.config()
        self.env.config_doc["drainRequests"] = 6
        self.env.config()

    def test_drain_at_the_floor_finishes_an_inline_mr_note(self) -> None:
        # The heaviest path: resumed discussions, then diff pages for the hunk.
        self.env.config_doc["snapshotPagesPerPoll"] = 1
        self.env.config_doc["maxRequestsPerProject"] = 6
        self.env.config_doc["drainRequests"] = 5
        set_todos(self.env.routes, [todo(1, 30, kind="MergeRequest", iid=8)])
        it = self.intake()
        for _ in range(12):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-m8-n30"])

    def test_drain_at_the_floor_finishes_a_long_issue_snapshot(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 2
        self.env.config_doc["maxRequestsPerProject"] = 7
        self.env.config_doc["drainRequests"] = 6
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        for _ in range(16):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])
