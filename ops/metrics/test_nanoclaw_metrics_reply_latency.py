"""collect_reply_latency: how long a person waits for the bot, read from a synthetic webhook_inbox.

Consider a reviewer who drafts two inline comments on a bot PR at 09:00, submits the review at 12:00, and
the bot pushes a fix at 12:15. The wait is 15 minutes, not 3 h 15 min, and the review counts once.
Run: python3 -m unittest discover -s ops/metrics -p 'test_*.py'
"""
from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = 1_796_750_000.0  # 2026-12-08T17:13:20Z
H = 3600
BOT = {"login": "nv-slang-bot[bot]", "type": "Bot"}
BOT_USER = {"login": "nv-slang-bot", "type": "User"}
ALICE = {"login": "alice", "type": "User"}
RABBIT = {"login": "coderabbitai[bot]", "type": "Bot"}
SLANG = {"full_name": "shader-slang/slang"}
SLANGPY = {"full_name": "shader-slang/slangpy"}
FORK = {"full_name": "alice/slang", "fork": True}


def _load(nc_dir):
    os.environ["NANOCLAW_DIR"] = nc_dir
    spec = importlib.util.spec_from_file_location("nanoclaw_metrics", os.path.join(HERE, "nanoclaw-metrics.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def issue_opened(num, user, t, repo=SLANG, labels=()):
    return "issues", {"action": "opened", "repository": repo,
                      "issue": {"number": num, "user": user, "created_at": iso(t),
                                "labels": [{"name": n} for n in labels]}}


def issue_comment(num, user, t, repo=SLANG, pr_author=None, action="created", body="@nv-slang-bot can you look?"):
    issue = {"number": num, "user": pr_author or ALICE}
    if pr_author is not None:
        issue["pull_request"] = {"url": "x"}
    return "issue_comment", {"action": action, "repository": repo, "issue": issue,
                             "comment": {"user": user, "created_at": iso(t), "body": body}}


def review(num, user, t, rid, pr_author=BOT, state="commented", body=""):
    return "pull_request_review", {"action": "submitted", "repository": SLANG,
                                   "pull_request": {"number": num, "user": pr_author},
                                   "review": {"id": rid, "user": user, "submitted_at": iso(t), "state": state,
                                              "body": body}}


def review_comment(num, user, t, rid, pr_author=BOT):
    return "pull_request_review_comment", {"action": "created", "repository": SLANG,
                                           "pull_request": {"number": num, "user": pr_author},
                                           "comment": {"user": user, "created_at": iso(t),
                                                       "pull_request_review_id": rid}}


def closed(num, t, kind="issues", repo=SLANG):
    key = "issue" if kind == "issues" else "pull_request"
    return kind, {"action": "closed", "repository": repo, key: {"number": num, "closed_at": iso(t)}}


def bot_push(num, t, repo=SLANG, sender=BOT):
    return "pull_request", {"action": "synchronize", "repository": repo, "sender": sender,
                            "pull_request": {"number": num, "user": BOT, "updated_at": iso(t)}}


class ReplyLatency(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.tmp.name, "data"))
        self.db = os.path.join(self.tmp.name, "data", "v2.db")
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE webhook_inbox (delivery_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, "
                    "raw_body TEXT NOT NULL, processed_at TEXT)")
        con.execute("CREATE INDEX idx_webhook_inbox_processed ON webhook_inbox(processed_at)")
        con.commit()
        con.close()
        self.n = 0
        self.mod = _load(self.tmp.name)
        self.state = {}

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, delivery, processed=None):
        """Insert one delivery; it is processed a few seconds after its own event time unless stated."""
        event_type, body = delivery
        self.n += 1
        con = sqlite3.connect(self.db)
        con.execute("INSERT INTO webhook_inbox VALUES (?, ?, ?, ?)",
                    (f"d{self.n}", event_type, json.dumps(body), iso(processed or NOW - H)))
        con.commit()
        con.close()

    def run_collector(self, now=NOW):
        self.mod._out.clear()
        self.mod.collect_reply_latency(self.state, now_s=now)
        points = {}
        for line in self.mod._out:
            head, fields = line.split(" ", 1)
            tags = dict(kv.split("=", 1) for kv in head.split(",")[1:])
            points[(tags["metric"], tags["window"], tags["repo"])] = {
                k: int(v.rstrip("i")) for k, v in (kv.split("=", 1) for kv in fields.split(","))}
        return points

    def test_first_reply_ignores_other_bots_and_skip_labels(self):
        self.add(issue_opened(1, ALICE, NOW - 5 * H))
        self.add(issue_comment(1, RABBIT, NOW - 5 * H + 30))
        self.add(issue_comment(1, BOT, NOW - 5 * H + 600))
        self.add(issue_opened(2, ALICE, NOW - 4 * H, labels=("GoodFirstBug",)))
        self.add(issue_opened(3, RABBIT, NOW - 4 * H))
        p = self.run_collector()
        self.assertEqual(p[("L1", "1d", "all")], {"answered": 1, "late_24h": 0, "waiting": 0, "p50_s": 600,
                                                   "p90_s": 600, "p99_s": 600})
        self.assertEqual(p[("L1", "7d", "shader-slang/slang")]["answered"], 1)

    def test_unanswered_issue_is_waiting_then_late(self):
        self.add(issue_opened(1, ALICE, NOW - 2 * H))
        self.add(issue_opened(2, ALICE, NOW - 30 * H, repo=SLANGPY))
        p = self.run_collector()
        self.assertEqual(p[("L1", "1d", "all")], {"answered": 0, "late_24h": 0, "waiting": 1})
        self.assertEqual(p[("L1", "7d", "all")], {"answered": 0, "late_24h": 1, "waiting": 1})
        self.assertEqual(p[("L1", "7d", "shader-slang/slangpy")]["late_24h"], 1)

    def test_reply_after_a_day_is_late_but_still_timed(self):
        self.add(issue_opened(1, ALICE, NOW - 50 * H))
        self.add(issue_comment(1, BOT, NOW - 20 * H))
        p = self.run_collector()
        self.assertEqual(p[("L1", "7d", "all")]["late_24h"], 1)
        self.assertEqual(p[("L1", "7d", "all")]["p50_s"], 30 * H)
        self.assertEqual(p[("L1", "1d", "shader-slang/slang")], {"answered": 0, "late_24h": 0, "waiting": 0})

    def test_issue_follow_up_counts_only_a_mention_of_the_bot(self):
        self.add(issue_opened(1, ALICE, NOW - 6 * H))
        self.add(issue_comment(1, BOT, NOW - 6 * H + 60))
        self.add(issue_comment(1, ALICE, NOW - 3 * H))
        self.add(issue_comment(1, BOT, NOW - 3 * H + 120, action="edited"))
        self.add(issue_comment(1, BOT, NOW - 3 * H + 300))
        # People talking to each other, or quoting an old ask, do not wait for the bot.
        self.add(issue_comment(1, ALICE, NOW - 2 * H, body="@bob does this match what you saw?"))
        self.add(issue_comment(1, ALICE, NOW - 2 * H, body="> @nv-slang-bot can you fix it?\n\nSame here."))
        self.add(issue_comment(1, ALICE, NOW - 2 * H, body="Run `@nv-slang-bot fix` when ready."))
        p = self.run_collector()
        self.assertEqual(p[("L2", "1d", "all")]["answered"], 1)
        self.assertEqual(p[("L2", "1d", "all")]["p50_s"], 300)
        self.assertEqual(p[("L2", "1d", "all")]["waiting"], 0)

    def test_review_counts_once_from_its_submit_time(self):
        submitted = NOW - 5 * H
        self.add(review_comment(7, ALICE, submitted - 3 * H, rid=70))
        self.add(review_comment(7, ALICE, submitted - 3 * H + 60, rid=70))
        self.add(review(7, ALICE, submitted, rid=70))
        self.add(bot_push(7, submitted + 900))
        self.add(review(7, ALICE, NOW - 4 * H, rid=71, state="approved"))  # bare approval asks nothing
        self.add(review(8, ALICE, NOW - 4 * H, rid=80, pr_author=ALICE, body="lgtm?"))  # not a bot PR
        p = self.run_collector()
        self.assertEqual(p[("L3", "1d", "all")], {"answered": 1, "late_24h": 0, "waiting": 0, "p50_s": 900,
                                                   "p90_s": 900, "p99_s": 900})

    def test_push_by_the_bot_user_account_answers_a_review(self):
        # Some PR branches get the bot's fix through the nv-slang-bot user account's token, not the App's.
        self.add(review(7, ALICE, NOW - 5 * H, rid=70))
        self.add(bot_push(7, NOW - 5 * H + 600, sender=BOT_USER))
        p = self.run_collector()
        self.assertEqual(p[("L3", "1d", "all")]["answered"], 1)
        self.assertEqual(p[("L3", "1d", "all")]["p50_s"], 600)

    def test_pr_thread_comment_on_bot_pr_only(self):
        self.add(issue_comment(9, ALICE, NOW - 3 * H, pr_author=BOT))
        self.add(issue_comment(9, BOT, NOW - 3 * H + 240))
        self.add(issue_comment(10, ALICE, NOW - 3 * H, pr_author=ALICE))
        p = self.run_collector()
        self.assertEqual(p[("L4", "1d", "all")]["answered"], 1)
        self.assertEqual(p[("L4", "1d", "all")]["p50_s"], 240)
        self.assertEqual(p[("L2", "1d", "all")]["answered"], 0)

    def test_closing_the_thread_ends_the_wait(self):
        # "Closing in favor of #12" on a bot PR asks nothing, and the bot's later note does not answer it.
        self.add(issue_comment(9, ALICE, NOW - 30 * H, pr_author=BOT))
        self.add(closed(9, NOW - 30 * H + 5, kind="pull_request"))
        self.add(issue_comment(9, BOT, NOW - 29 * H))
        # A question left unanswered for 30 h before its close is still late.
        self.add(issue_opened(1, ALICE, NOW - 50 * H))
        self.add(closed(1, NOW - 20 * H))
        # A close before the ask, then a reopen, does not end the new wait.
        self.add(closed(2, NOW - 6 * H))
        self.add(issue_opened(2, ALICE, NOW - 5 * H))
        p = self.run_collector()
        self.assertEqual(p[("L4", "7d", "all")], {"answered": 0, "late_24h": 0, "waiting": 0})
        self.assertEqual(p[("L1", "7d", "all")], {"answered": 0, "late_24h": 1, "waiting": 1})

    def test_forks_are_not_counted(self):
        self.add(issue_opened(1, ALICE, NOW - 2 * H, repo=FORK))
        self.add(issue_opened(2, ALICE, NOW - 2 * H))
        p = self.run_collector()
        self.assertEqual(p[("L1", "1d", "all")]["waiting"], 1)
        self.assertNotIn(("L1", "1d", "alice/slang"), p)

    def test_state_of_an_older_version_is_read_again(self):
        self.add(closed(9, NOW - 30 * H + 5, kind="pull_request"), processed=NOW - 30 * H)
        self.state = {"reply_latency": {"events": {"d0": [NOW - 30 * H, "shader-slang/slang", 9, "pr_comment"]},
                                        "cursor": iso(NOW - H), "bot_in": {"shader-slang/slang#1": NOW - 40 * 24 * H}}}
        p = self.run_collector()
        self.assertEqual(p[("L4", "7d", "all")]["late_24h"], 0)
        self.assertEqual(sorted(self.state["reply_latency"]), ["cursor", "events", "version"])
        self.assertNotIn("d0", self.state["reply_latency"]["events"])

    def test_incremental_runs_read_only_new_deliveries(self):
        self.add(issue_opened(1, ALICE, NOW - 2 * H), processed=NOW - 2 * H)
        p = self.run_collector()
        self.assertEqual(p[("L1", "1d", "all")]["waiting"], 1)
        cursor = self.state["reply_latency"]["cursor"]
        self.add(issue_comment(1, BOT, NOW - 10), processed=NOW - 5)
        p = self.run_collector(now=NOW + 60)
        self.assertEqual(p[("L1", "1d", "all")], {"answered": 1, "late_24h": 0, "waiting": 0, "p50_s": 2 * H - 10,
                                                   "p90_s": 2 * H - 10, "p99_s": 2 * H - 10})
        self.assertGreater(self.state["reply_latency"]["cursor"], cursor)
        p = self.run_collector(now=NOW + 120)
        self.assertEqual(p[("L1", "1d", "all")]["answered"], 1)

    def test_old_events_are_pruned_from_state(self):
        self.add(issue_opened(1, ALICE, NOW - 9 * 24 * H), processed=NOW - H)
        p = self.run_collector()
        self.assertEqual(self.state["reply_latency"]["events"], {})
        self.assertEqual(p[("L1", "7d", "all")], {"answered": 0, "late_24h": 0, "waiting": 0})


if __name__ == "__main__":
    unittest.main()
