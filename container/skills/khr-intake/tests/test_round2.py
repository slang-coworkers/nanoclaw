"""Regressions for the second review round: one test class per issue."""

from __future__ import annotations

import copy
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import verify_source
from intake import ConfigError, main
from test_handover import GOOD
from test_pipeline import Base
from world import PID, FakeHost, set_todos, todo

TOKEN_PREFIX = "khr-injection: "


class AncestorSwapTests(Base):
    """Issue 1: no component below the group folder is resolved by path."""

    def setUp(self) -> None:
        super().setUp()
        group = self.env.dir / "group"
        self.env.config_doc["jobsDir"] = str(group / "incoming" / "jobs")
        self.outside = self.env.dir / "outside"
        (self.outside / "jobs").mkdir(parents=True)
        set_todos(self.env.routes, [todo(1, 11)])

    def test_swapped_intermediate_directory_needs_operator(self) -> None:
        # The agent replaces <group>/incoming with a link to a place it chose.
        (self.env.dir / "group" / "incoming").symlink_to(self.outside)
        it = self.intake()
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual(row["status"], "needs-operator")
        self.assertIn("unsafe staging path", row["reason"])
        self.assertEqual(list((self.outside / "jobs").iterdir()), [])
        self.assertEqual(self.env.sent, [])

    def test_real_intermediate_directory_works(self) -> None:
        it = self.intake()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "injected")
        job = self.env.dir / "group" / "incoming" / "jobs" / "p7-i5-n11"
        self.assertTrue((job / "request.json").is_file())

    def test_swapped_anchor_is_refused(self) -> None:
        group = self.env.dir / "group"
        shutil.rmtree(group)
        group.symlink_to(self.outside)
        from state import StateError

        with self.assertRaises(StateError):
            self.intake().poll_once()
        self.assertEqual(list((self.outside / "jobs").iterdir()), [])


class StrictConfirmationTests(Base):
    """Issue 2: only this injection's own waking CLI row in its session confirms."""

    def setUp(self) -> None:
        super().setUp()
        self.env.config_doc["confirmTimeoutSeconds"] = 0
        set_todos(self.env.routes, [todo(1, 11)])

    def outcome(self, plant) -> str:
        def sender(text: str, to: dict) -> None:
            self.env.sent.append((text, to))
            token = text.split("\n")[-1]
            self.assertTrue(token.startswith(TOKEN_PREFIX))
            plant(text, token, to)

        it = self.intake(sender=sender)
        it.poll_once()
        return it.store.get(PID, 11)["status"]

    def cli(self, text: str) -> dict:
        return {"text": text, "sender": "cli", "senderId": "cli:local"}

    def test_exact_row_confirms(self) -> None:
        status = self.outcome(
            lambda text, tok, to: self.env.host.write(to, self.cli(text))
        )
        self.assertEqual(status, "injected")

    def test_look_alike_rows_never_confirm(self) -> None:
        old = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        cases = {
            "quoted token": lambda text, tok, to: self.env.host.write(
                to, self.cli(f"earlier:\n> {tok}")
            ),
            "token mid-text": lambda text, tok, to: self.env.host.write(
                to, self.cli(f"{text}\nand more")
            ),
            "other thread": lambda text, tok, to: self.env.host.write(
                {**to, "threadId": "khr:p7:issue:6"}, self.cli(text)
            ),
            "context-only row": lambda text, tok, to: self.env.host.write(
                to, self.cli(text), trigger=0
            ),
            "old row": lambda text, tok, to: self.env.host.write(
                to, self.cli(text), when=old
            ),
            "other sender": lambda text, tok, to: self.env.host.write(
                to, {"text": text, "sender": "alice", "senderId": "gitlab:1"}
            ),
            "not a chat row": lambda text, tok, to: self.env.host.write(
                to, self.cli(text), kind="system"
            ),
            "other job's token": lambda text, tok, to: self.env.host.write(
                to, self.cli(text.rsplit("\n", 1)[0] + "\n" + TOKEN_PREFIX + "f" * 32)
            ),
        }
        for name, plant in cases.items():
            with self.subTest(name):
                self.tearDown()
                self.setUp()
                self.assertEqual(self.outcome(plant), "needs-operator")

    def test_row_in_another_agent_groups_session_never_confirms(self) -> None:
        def plant(text: str, tok: str, to: dict) -> None:
            path = self.env.dir / "data" / "v2-sessions" / "ag-2" / "sess-x"
            path.mkdir(parents=True)
            db = sqlite3.connect(path / "inbound.db")
            db.execute(
                "CREATE TABLE messages_in (id TEXT, seq INTEGER, kind TEXT, "
                "timestamp TEXT, status TEXT, trigger INTEGER, platform_id TEXT, "
                "channel_type TEXT, thread_id TEXT, content TEXT)"
            )
            db.execute(
                "INSERT INTO messages_in VALUES ('m', 2, 'chat', ?, 'pending', 1, "
                "?, ?, ?, ?)",
                (
                    datetime.now(timezone.utc).isoformat(),
                    to["platformId"],
                    to["channelType"],
                    to["threadId"],
                    json.dumps(self.cli(text)),
                ),
            )
            db.commit()
            db.close()
            central = sqlite3.connect(self.env.dir / "data" / "v2.db")
            central.execute(
                "INSERT INTO sessions VALUES ('sess-x', 'ag-2', 'mg-1', NULL)"
            )
            central.commit()
            central.close()

        self.assertEqual(self.outcome(plant), "needs-operator")

    def test_per_thread_session_mode(self) -> None:
        shutil.rmtree(self.env.dir / "data")
        self.env.host = FakeHost(
            self.env.dir / "data",
            "dashboard",
            "dashboard:khr",
            session_mode="per-thread",
        )
        # A row in the right thread but in another thread's session fails.
        status = self.outcome(
            lambda text, tok, to: self.env.host.write(
                to, self.cli(text), session_thread="khr:p7:issue:6"
            )
        )
        self.assertEqual(status, "needs-operator")
        self.tearDown()
        self.setUp()
        shutil.rmtree(self.env.dir / "data")
        self.env.host = FakeHost(
            self.env.dir / "data",
            "dashboard",
            "dashboard:khr",
            session_mode="per-thread",
        )
        status = self.outcome(
            lambda text, tok, to: self.env.host.write(to, self.cli(text))
        )
        self.assertEqual(status, "injected")

    def test_each_injection_has_its_own_token(self) -> None:
        set_todos(self.env.routes, [todo(1, 11), todo(2, 24)])
        self.env.config_doc["confirmTimeoutSeconds"] = 1
        self.intake().poll_once()
        tokens = [text.split("\n")[-1] for text, _ in self.env.sent]
        self.assertEqual(len(set(tokens)), 2)
        self.assertTrue(all(len(t) == len(TOKEN_PREFIX) + 32 for t in tokens))


class SweepOrderTests(Base):
    """Issue 3: a follow-up never runs before an earlier note found later."""

    def test_n24_waits_for_n11_across_polls(self) -> None:
        self.env.config_doc["maxPagesPerScan"] = 1
        set_todos(
            self.env.routes,
            [
                todo(1, 24),  # pending, read in the first poll
                todo(2, 11, state="done", action="directly_addressed"),  # read last
            ],
        )
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.env.sent, [])  # n24 is queued but not released
        self.assertEqual(it.store.queue_size(), 1)
        for _ in range(4):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])

    def test_nothing_released_before_the_first_complete_sweep(self) -> None:
        self.env.config_doc["maxPagesPerScan"] = 3
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.env.sent, [])
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_recent_todo_waits_for_a_later_sweep(self) -> None:
        recent = datetime.now(timezone.utc).isoformat()
        set_todos(self.env.routes, [todo(1, 11, when=recent)])
        it = self.intake()
        it.poll_once()
        # The sweep started before the to-do's time plus the clock margin.
        self.assertEqual(self.env.sent, [])
        self.assertEqual(it.store.queue_size(), 1)


class SweepProgressTests(Base):
    """Issue 4: every list advances across polls, whatever the budget."""

    def test_one_request_per_poll_still_completes_a_sweep(self) -> None:
        self.env.config_doc["maxRequestsPerProject"] = 200
        self.env.config_doc["drainRequests"] = 199
        set_todos(self.env.routes, [todo(i, 11) for i in range(1, 4)])
        it = self.intake()
        steps = []
        for _ in range(10):
            it.poll_once()
            steps.append(json.loads(it.store.cursor(PID, "todo-sweep") or "{}"))
        todo_reads = [u for u in self.env.fake.requests if "/api/v4/todos?" in u]
        for state in ("pending", "done"):
            for action in ("mentioned", "directly_addressed"):
                self.assertTrue(
                    any(
                        f"state={state}" in u and f"action={action}" in u
                        for u in todo_reads
                    ),
                    (state, action),
                )
        self.assertTrue(any(s.get("coveredUntil") for s in steps))
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_discovery_budget_below_one_is_refused(self) -> None:
        for drain in (200, 250):
            self.env.config_doc["maxRequestsPerProject"] = 200
            self.env.config_doc["drainRequests"] = drain
            with self.assertRaises(ConfigError):
                self.env.config()


class ReplayVerifyTests(unittest.TestCase):
    """Issue 5: replay jobs pass step 0; live jobs without a fingerprint do not."""

    def run_verify(self, request: dict) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "request.json").write_text(json.dumps(request), "utf-8")
            out = io.StringIO()
            code = verify_source.main(["--job", tmp], out, transport=None)
        return code, out.getvalue().strip()

    def test_replay_is_reported_and_continues(self) -> None:
        for key in ("source", "mode"):
            with self.subTest(key):
                self.assertEqual(
                    self.run_verify({key: "replay-dry-run"}), (0, "KHR_SOURCE_REPLAY")
                )

    def test_live_request_without_fingerprint_fails_closed(self) -> None:
        for request in (
            {"mode": "live-watch-only"},
            {"source": "intake"},
            {"source": "replay-dry-run-x"},
            {},
        ):
            with self.subTest(request=request):
                self.assertEqual(
                    self.run_verify(request),
                    (2, "KHR_SOURCE_UNVERIFIED reason=bad-request-json"),
                )


class ManifestOrderTests(unittest.TestCase):
    """Issue 6: an older manifest never rolls back newer state."""

    def setUp(self) -> None:
        from world import Env

        self.env = Env()
        self.a = copy.deepcopy(GOOD)
        self.b = copy.deepcopy(GOOD)
        self.b["source"]["exportedAt"] = "2026-11-21T00:00:00Z"
        self.b["source"]["stateSha256"] = "b" * 64
        self.b["requests"][1]["state"] = "done"
        self.b["pendingReplies"] = []

    def tearDown(self) -> None:
        self.env.cleanup()

    def cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        code = main(
            ["--config", str(self.env.write_config()), *argv],
            out=out,
            err=self.env.log_out,
            root=None,
            transport=self.env.fake,
        )
        return code, out.getvalue()

    def import_(self, doc: dict) -> tuple[int, str]:
        path = self.env.dir / "handover.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        return self.cli("import-handled", "--manifest", str(path))

    def status(self) -> dict:
        return json.loads(self.cli("status")[1])

    def test_a_then_b_then_a(self) -> None:
        self.assertEqual(self.import_(self.a)[0], 0)
        self.assertEqual(self.import_(self.b)[0], 0)
        after_b = self.status()
        self.assertEqual(after_b["handoverOpen"], [])
        self.assertEqual(after_b["pendingReplies"], 0)
        code, _ = self.import_(self.a)
        self.assertEqual(code, 2)
        self.assertIn("older", self.env.log_out.getvalue())
        self.assertEqual(self.status(), after_b)
        # The same snapshot again changes nothing.
        code, out = self.import_(self.b)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["recorded"], 0)
        self.assertEqual(self.status(), after_b)

    def test_same_time_other_state_is_refused(self) -> None:
        self.assertEqual(self.import_(self.a)[0], 0)
        other = copy.deepcopy(self.a)
        other["source"]["stateSha256"] = "c" * 64
        self.assertEqual(self.import_(other)[0], 2)

    def test_order_is_per_deployment(self) -> None:
        self.assertEqual(self.import_(self.b)[0], 0)
        # Another deployment's older manifest is judged on its own history.
        other = copy.deepcopy(self.a)
        other["source"]["deploymentId"] = "dep-2"
        for req in other["requests"]:
            if req["jobId"]:
                req["jobId"] = req["jobId"].replace("dep-1", "dep-2")
        for rep in other["pendingReplies"]:
            rep["jobId"] = rep["jobId"].replace("dep-1", "dep-2")
            rep["marker"] = rep["marker"].replace("dep-1", "dep-2")
        for pub in other["publications"]:
            pub["jobId"] = pub["jobId"].replace("dep-1", "dep-2")
        other["source"]["stateSha256"] = "d" * 64
        code, _ = self.import_(other)
        self.assertEqual(code, 0, self.env.log_out.getvalue())


if __name__ == "__main__":
    unittest.main()
