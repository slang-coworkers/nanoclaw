"""Regressions for the first review round: one test class per finding."""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import staging
import verify_source
import world
from context import CONTEXT_MAX_CHARS
from fake_gitlab import FakeGitLab, Status
from intake import Pending
from state import StateError
from test_pipeline import Base, cand

TOKEN = "0123456789abcdef0123456789abcdef"
TO = {
    "channelType": "dashboard",
    "platformId": "dashboard:khr",
    "threadId": "khr:p7:issue:5",
}
from world import PID, note, set_todos, todo


class StagingSymlinkTests(Base):
    """Finding 1: staging never follows a link the agent planted."""

    def setUp(self) -> None:
        super().setUp()
        self.outside = self.env.dir / "outside"
        self.outside.mkdir()
        self.target = self.outside / "target.txt"
        self.target.write_text("keep me", encoding="utf-8")
        set_todos(self.env.routes, [todo(1, 11)])

    def untouched(self) -> None:
        self.assertEqual(self.target.read_text(encoding="utf-8"), "keep me")
        self.assertEqual(sorted(p.name for p in self.outside.iterdir()), ["target.txt"])

    def status(self, it) -> tuple[str, str]:
        row = it.store.get(PID, 11)
        return (row["status"], row["reason"] or "") if row else ("", "")

    def test_planted_file_symlink_is_replaced_not_followed(self) -> None:
        job = self.env.jobs_dir / "p7-i5-n11"
        job.mkdir(parents=True)
        (job / "request.json").symlink_to(self.target)
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.status(it)[0], "injected")
        self.assertFalse((job / "request.json").is_symlink())
        self.untouched()

    def test_planted_temp_file_symlink_is_never_written(self) -> None:
        job = self.env.jobs_dir / "p7-i5-n11"
        job.mkdir(parents=True)
        (job / ".request.json.0000.tmp").symlink_to(self.target)
        it = self.intake()
        with mock.patch.object(staging.secrets, "token_hex", return_value="0000"):
            it.poll_once()
        # O_EXCL refuses the planted name: no write, no send, retried later.
        self.assertEqual((self.env.sent, it.store.get(PID, 11)), ([], None))
        self.untouched()

    def test_symlinked_jobs_directory_needs_operator(self) -> None:
        self.env.jobs_dir.symlink_to(self.outside)
        it = self.intake()
        it.poll_once()
        status, reason = self.status(it)
        self.assertEqual(status, "needs-operator")
        self.assertIn("unsafe staging path", reason)
        self.assertEqual(self.env.sent, [])
        self.untouched()

    def test_symlinked_job_directory_needs_operator(self) -> None:
        self.env.jobs_dir.mkdir()
        (self.env.jobs_dir / "p7-i5-n11").symlink_to(self.outside)
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.status(it)[0], "needs-operator")
        self.assertEqual(self.env.sent, [])
        self.untouched()

    def test_planted_marker_symlink_needs_operator(self) -> None:
        job = self.env.jobs_dir / "p7-i5-n11"
        job.mkdir(parents=True)
        (job / staging.MARKER).symlink_to(self.target)
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.status(it)[0], "needs-operator")
        self.assertEqual(self.env.sent, [])
        self.untouched()

    def test_wrong_owner_is_refused(self) -> None:
        it = self.intake()
        it.uid = os.getuid() + 1
        with self.assertRaises(StateError) as cm:
            it.poll_once()
        self.assertIn("not owned by the host user", str(cm.exception))
        self.assertEqual(self.env.sent, [])


class ConfirmationTests(Base):
    """Finding 2: injected only after the line is in the session inbound.db."""

    def test_unconfirmed_send_needs_operator_and_never_resends(self) -> None:
        self.env.config_doc["confirmTimeoutSeconds"] = 0
        self.env.host.accepting = False
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual(row["status"], "needs-operator")
        self.assertIn("not confirmed", row["reason"])
        self.assertFalse((self.env.jobs_dir / "p7-i5-n11" / ".injected").exists())
        it.poll_once()
        self.intake().poll_once()
        self.assertEqual(len(self.env.sent), 1)

    def test_confirmed_send_is_injected(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "injected")

    def test_interrupted_intent_found_in_inbound_is_injected(self) -> None:
        it = self.intake()
        it.check_state()
        it.store.record(
            PID, 11, "Issue", 5, "intent", job_id="p7-i5-n11", injection_id=TOKEN
        )
        it.store.close()
        self.env.host.accept(
            f"/khr-implement job=p7-i5-n11\n\nbody\nkhr-injection: {TOKEN}", TO
        )
        set_todos(self.env.routes, [todo(1, 11)])
        it2 = self.intake()
        it2.poll_once()
        self.assertEqual(it2.store.get(PID, 11)["status"], "injected")
        self.assertEqual(self.env.sent, [])

    def test_other_platform_does_not_confirm(self) -> None:
        self.env.config_doc["confirmTimeoutSeconds"] = 0
        set_todos(self.env.routes, [todo(1, 11)])

        def elsewhere(text: str, to: dict) -> None:
            self.env.sent.append((text, to))
            self.env.host.accept(text, {**to, "platformId": "dashboard:other"})

        it = self.intake(sender=elsewhere)
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "needs-operator")


class DiscoveryQueueTests(Base):
    """Finding 3: each page's candidates are queued durably with its cursor."""

    def test_later_scan_failure_keeps_earlier_candidates(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        key = world.todo_key("done", "mentioned")
        self.env.routes[key] = Status(429)
        it = self.intake()
        totals = it.poll_once()
        self.assertEqual(totals["errors"], 1)
        # Queued, not lost; released only after a complete sweep.
        self.assertEqual(it.store.queue_size(), 1)
        self.assertEqual(self.env.sent, [])
        self.env.routes[key] = []
        it.store.poll_ok(PID)  # end the backoff
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_queue_survives_a_restart(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.gl.set_budget(100)
        it.check_state()
        it.sources[0].poll(PID, it.store)  # discovery only, then "crash"
        self.assertEqual(it.store.queue_size(), 1)
        it.store.close()
        set_todos(self.env.routes, [])  # the to-do is gone from the list
        it2 = self.intake()
        it2.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])
        self.assertEqual(it2.store.queue_size(), 0)

    def test_drain_keeps_its_reserved_budget(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 10
        self.env.config_doc["maxRequestsPerProject"] = 22
        self.env.config_doc["drainRequests"] = 20
        set_todos(self.env.routes, [todo(1, 11), todo(2, 12), todo(3, 13), todo(4, 14)])
        it = self.intake()
        for _ in range(6):
            it.poll_once()
        events = self.env.events()
        self.assertIn(
            ("budget-reached", "discovery"),
            [(e["event"], e.get("phase")) for e in events],
        )
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_dry_run_queue_stays_in_memory(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake(dry_run=True)
        it.poll_once()
        self.assertEqual(it.would_inject, ["p7-i5-n11"])
        self.assertFalse(self.env.state_dir.exists())


class MissingTriggerTests(Base):
    """Finding 4: absent from the listing is not deleted; only an exact 404 is."""

    def test_missing_from_listing_but_present_is_retried(self) -> None:
        key = "/api/v4/projects/7/issues/5/discussions"
        full = self.env.routes[key]
        self.env.routes[key] = [d for d in full if d["id"] != "d11"]
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertIsNone(it.store.get(PID, 11))
        self.assertEqual(it.store.queue_size(), 1)
        self.assertIn("pending", [e["event"] for e in self.env.events()])
        self.env.routes[key] = full
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_exact_404_is_superseded_deleted(self) -> None:
        del self.env.routes["/api/v4/projects/7/issues/5/notes/24"]
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.poll_once()
        row = it.store.get(PID, 24)
        self.assertEqual((row["status"], row["reason"]), ("superseded", "deleted"))


class ResumableSnapshotTests(Base):
    """Finding 7: a long discussion list is read over several polls."""

    def test_snapshot_resumes_across_polls(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 2
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        # 15 discussions at 2 per page: 8 pages. Two matching traversals
        # are 16 pages, so 8 polls.
        for _ in range(7):
            it.poll_once()
            self.assertEqual(self.env.sent, [])
            self.assertIsNone(it.store.get(PID, 11))
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])
        reads = self.env.fake.paths().count("/api/v4/projects/7/issues/5/discussions")
        self.assertEqual(reads, 16)  # two traversals, no page read more often
        self.assertEqual(it.store.snapshot_progress(PID, 11), (1, "[]", None))

    def test_page_budget_raises_pending(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 1
        it = self.intake()
        it.check_state()
        it.gl.set_budget(100)
        with self.assertRaises(Pending):
            it.resolve(cand(11))
        self.assertEqual(it.store.snapshot_progress(PID, 11)[0], 2)

    def test_config_value_is_validated(self) -> None:
        from intake import ConfigError

        self.env.config_doc["snapshotPagesPerPoll"] = 0
        with self.assertRaises(ConfigError):
            self.env.config()


class PrecedingBudgetTests(Base):
    """Finding 8: text before the mention counts against the 20,000 chars."""

    def test_long_preceding_text_shares_the_budget(self) -> None:
        long = "P" * 30_000
        notes = self.env.routes["/api/v4/projects/7/issues/5/discussions"]
        big = note(11, world.ALICE, long + " @bot add the new enum")
        notes[1]["notes"] = [big]
        self.env.routes["/api/v4/projects/7/issues/5/notes/11"] = big
        it = self.intake()
        it.check_state()
        it.gl.set_budget(100)
        req = it.resolve(cand(11))
        self.assertLessEqual(
            len(req.preceding_text) + len(req.reference), CONTEXT_MAX_CHARS
        )
        self.assertLess(len(req.preceding_text), len(long))
        snap = [n for d in req.snapshot["discussions"] for n in d["notes"]]
        self.assertIn(long, snap[-1]["body"])  # the snapshot stays uncapped


class VerifySourceTests(unittest.TestCase):
    """Finding 6: the agent re-checks the note before it runs the job."""

    PATH = "/api/v4/projects/7/issues/5/notes/11"

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.job = Path(self.tmp.name)
        self.routes = world.routes()
        self.fake = FakeGitLab(self.routes)
        body = self.routes[self.PATH]["body"]
        import hashlib

        self.fp = {
            "gitlab_url": world.URL,
            "note_api_path": self.PATH,
            "body_sha256": hashlib.sha256(body.encode()).hexdigest(),
            "author_id": world.ALICE,
            "account": {"username": "bot", "userId": world.BOT},
        }
        self.write()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self) -> None:
        (self.job / "request.json").write_text(
            json.dumps({"fingerprint": self.fp}), encoding="utf-8"
        )

    def run_verify(self) -> tuple[int, str]:
        out = io.StringIO()
        code = verify_source.main(["--job", str(self.job)], out, self.fake)
        return code, out.getvalue().strip()

    def edit(self, **fields) -> None:
        self.routes[self.PATH] = {**self.routes[self.PATH], **fields}

    def test_ok(self) -> None:
        self.assertEqual(self.run_verify(), (0, "KHR_SOURCE_OK"))
        self.assertTrue(all(u.startswith(world.URL) for u in self.fake.requests))

    def test_superseded_reasons(self) -> None:
        cases = {
            "edited": {"body": "@bot something else"},
            "author-changed": {"author": {"id": world.MALLORY}},
            "ineligible": {"system": True},
        }
        for reason, fields in cases.items():
            with self.subTest(reason):
                self.setUp()
                self.edit(**fields)
                self.assertEqual(
                    self.run_verify(), (3, f"KHR_SOURCE_SUPERSEDED reason={reason}")
                )

    def test_deleted(self) -> None:
        del self.routes[self.PATH]
        self.assertEqual(self.run_verify(), (3, "KHR_SOURCE_SUPERSEDED reason=deleted"))

    def test_bot_and_self_are_ineligible(self) -> None:
        self.routes[f"/api/v4/users/{world.ALICE}"]["bot"] = True
        self.assertEqual(
            self.run_verify(), (3, "KHR_SOURCE_SUPERSEDED reason=ineligible")
        )
        self.setUp()
        self.fp["account"]["userId"] = world.ALICE
        self.write()
        self.assertEqual(
            self.run_verify(), (3, "KHR_SOURCE_SUPERSEDED reason=ineligible")
        )

    def test_unverified(self) -> None:
        self.routes[self.PATH] = Status(503)
        self.assertEqual(
            self.run_verify(), (2, "KHR_SOURCE_UNVERIFIED reason=gitlab-503")
        )
        (self.job / "request.json").write_text("{}", encoding="utf-8")
        self.assertEqual(
            self.run_verify(), (2, "KHR_SOURCE_UNVERIFIED reason=bad-request-json")
        )

    def test_workflow_runs_it_first(self) -> None:
        workflow = (
            Path(__file__).resolve().parents[3]
            / "workflows"
            / "khr-implement"
            / "WORKFLOW.md"
        ).read_text(encoding="utf-8")
        steps = [ln for ln in workflow.splitlines() if re.match(r"\d+\. ", ln)]
        self.assertIn("verify_source.py", steps[0])


if __name__ == "__main__":
    unittest.main()
