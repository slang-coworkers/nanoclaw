"""Rejections the author can fix are queued for khr-publisher's fixed reply."""

from __future__ import annotations

import json
import unittest

import world  # noqa: F401  (sets sys.path)
from intake import REPLY_REASONS, ConfigError
from test_pipeline import Base, cand
from world import PID, Env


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
