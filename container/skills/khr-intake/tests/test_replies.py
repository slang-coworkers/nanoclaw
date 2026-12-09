"""Rejections the author can fix are queued for khr-publisher's fixed reply."""

from __future__ import annotations

import json
import unittest

import world  # noqa: F401  (sets sys.path)
from intake import ACK_REASON, REPLY_REASONS, RUNNING_REASON, ConfigError
from test_pipeline import Base, cand
from world import PID, Env, set_todos, todo


class ReplyQueueTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.replies = self.env.dir / "publisher"
        self.replies.mkdir()
        self.env.config_doc["replyGroupDir"] = str(self.replies)

    def queued(self) -> dict[str, dict]:
        q = self.replies / "replies"
        return {p.name: json.loads(p.read_text()) for p in q.glob("*.json")}

    def test_fixable_rejection_is_queued_once(self) -> None:
        it = self.intake()
        self.assertEqual(it.handle(cand(16)), "rejected")
        self.assertEqual(
            self.queued(),
            {
                f"p{PID}-n16.json": {
                    "schema": "khr-reply-request/1",
                    "projectId": PID,
                    "noteableType": "issue",
                    "noteableIid": 5,
                    "noteId": 16,
                    "reason": "empty-command",
                }
            },
        )
        self.assertIn("reply-queued", [e["event"] for e in self.env.events()])

    def test_other_rejections_stay_silent(self) -> None:
        it = self.intake()
        for nid in (12, 13, 14, 15, 18, 19):  # unauthorized, historical, bot, ...
            it.handle(cand(nid))
        self.assertEqual(self.queued(), {})

    def test_model_block_rejections_are_queued(self) -> None:
        it = self.intake()
        it.handle(cand(21))
        it.handle(cand(22))
        reasons = sorted(d["reason"] for d in self.queued().values())
        self.assertEqual(reasons, ["invalid-model-block", "unknown-model"])
        self.assertTrue(set(reasons) <= set(REPLY_REASONS))

    def test_no_queue_without_the_config_key(self) -> None:
        del self.env.config_doc["replyGroupDir"]
        self.intake().handle(cand(16))
        self.assertFalse((self.replies / "replies").exists())

    def test_queue_error_never_stops_intake(self) -> None:
        (self.replies / "replies").symlink_to(self.env.dir)
        self.assertEqual(self.intake().handle(cand(16)), "rejected")
        self.assertIn("reply-queue-error", [e["event"] for e in self.env.events()])
        self.assertEqual(list(self.env.dir.glob("p*-n16.json")), [])


class AckQueueTests(Base):
    """A request intake started is queued for khr-publisher's acknowledgement."""

    def setUp(self) -> None:
        super().setUp()
        self.replies = self.env.dir / "publisher"
        self.replies.mkdir()
        self.env.config_doc["replyGroupDir"] = str(self.replies)

    def queued(self) -> dict[str, dict]:
        q = self.replies / "replies"
        return {p.name: json.loads(p.read_text()) for p in q.glob("*.json")}

    def test_injected_request_queues_one_ack(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "injected")
        self.assertEqual(
            self.queued(),
            {
                f"p{PID}-n11-ack.json": {
                    "schema": "khr-reply-request/1",
                    "projectId": PID,
                    "noteableType": "issue",
                    "noteableIid": 5,
                    "noteId": 11,
                    "reason": ACK_REASON,
                }
            },
        )
        # A second poll injects nothing more and queues nothing more.
        (self.replies / "replies" / f"p{PID}-n11-ack.json").unlink()
        it.poll_once()
        self.assertEqual(self.queued(), {})

    def test_a_failed_ack_queue_write_is_retried(self) -> None:
        (self.replies / "replies").symlink_to(self.env.dir)  # unsafe: refused
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["ack_state"], "pending")
        (self.replies / "replies").unlink()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["ack_state"], "queued")
        self.assertEqual(list(self.queued()), [f"p{PID}-n11-ack.json"])

    def test_rejected_and_dry_run_requests_get_no_ack(self) -> None:
        self.intake().handle(cand(16))  # empty command: its own rejection reply
        self.assertEqual(list(self.queued()), [f"p{PID}-n16.json"])
        set_todos(self.env.routes, [todo(1, 11)])
        dry = self.intake(dry_run=True)
        dry.poll_once()
        self.assertEqual(list(self.queued()), [f"p{PID}-n16.json"])

    def test_no_ack_without_the_config_key(self) -> None:
        del self.env.config_doc["replyGroupDir"]
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "injected")
        self.assertFalse((self.replies / "replies").exists())

    def test_injection_settled_after_a_crash_queues_its_ack(self) -> None:
        it = self.intake()
        it.check_state()
        it.store.record(
            PID, 11, "Issue", 5, "intent", job_id="p7-i5-n11", injection_id="ab" * 16
        )
        it.store.close()

        class Seen:
            def confirmed(self, *args: object) -> bool:
                return True

        it2 = self.intake()
        it2.confirmer = Seen()
        it2.poll_once()
        self.assertEqual(it2.store.get(PID, 11)["status"], "injected")
        self.assertEqual(self.env.sent, [])
        self.assertEqual(list(self.queued()), [f"p{PID}-n11-ack.json"])

    def test_started_job_queues_running_once(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual(row["ack_state"], "queued")
        job = it.config.jobs_dir / row["job_id"]
        it.poll_once()  # the worker has not started: nothing more
        self.assertEqual(list(self.queued()), [f"p{PID}-n11-ack.json"])
        (job / "targets.json").symlink_to(job / "request.json")  # not a file
        it.poll_once()
        self.assertEqual(list(self.queued()), [f"p{PID}-n11-ack.json"])
        (job / "targets.json").unlink()
        (job / "targets.json").write_text("{}")  # prepare_job.py ran
        it.poll_once()
        self.assertEqual(
            self.queued()[f"p{PID}-n11-running.json"],
            {
                "schema": "khr-reply-request/1",
                "projectId": PID,
                "noteableType": "issue",
                "noteableIid": 5,
                "noteId": 11,
                "reason": RUNNING_REASON,
            },
        )
        self.assertEqual(it.store.get(PID, 11)["ack_state"], "running")
        (self.replies / "replies" / f"p{PID}-n11-running.json").unlink()
        it.poll_once()
        self.assertNotIn(f"p{PID}-n11-running.json", self.queued())

    def test_running_is_not_queued_without_an_ack(self) -> None:
        del self.env.config_doc["replyGroupDir"]
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertIsNone(row["ack_state"])
        (it.config.jobs_dir / row["job_id"] / "targets.json").write_text("{}")
        it.poll_once()
        self.assertFalse((self.replies / "replies").exists())


class ReplyConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.cleanup()

    def test_reply_group_dir_is_checked(self) -> None:
        for bad in ("", "relative/dir", 7, str(self.env.dir / "group")):
            self.env.config_doc["replyGroupDir"] = bad
            with self.assertRaises(ConfigError, msg=repr(bad)):
                self.env.config()
        self.env.config_doc["replyGroupDir"] = str(self.env.dir / "publisher")
        self.assertEqual(self.env.config().reply_group_dir, self.env.dir / "publisher")


if __name__ == "__main__":
    unittest.main()
