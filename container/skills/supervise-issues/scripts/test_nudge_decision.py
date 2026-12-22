#!/usr/bin/env python3
"""Tests for nudge_decision.py — the supervise-nudge decision the hourly gate asks, in the background,
for each chain it newly flags for a nudge: whose move the live thread says it is (bot, human, nobody).

`request` is pure and is tested on a fixed thread. The script runs as the gate starts it: a fake `gh` on
PATH serves the issue, its comments and its reviews; a fake `curl` records the request decide.sh sends
and answers with FAKE_REPLY; decide.sh then appends one line to DECISIONS_LOG.

Run: python3 test_nudge_decision.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "nudge_decision.py"
sys.path.insert(0, str(HERE))
import nudge_decision

THREAD = "gh-issue-acme/widget-7"
REPLY = {"answers": {"next_move": {"type": "choice", "choice": "human", "confidence": 0.9,
                                   "probabilities": {"bot": 0.03, "human": 0.94, "nobody": 0.03}}}}
ISSUE = {"title": "Crash in the parser", "state": "open", "body": "Repro below.<!-- hidden -->",
         "user": {"login": "filer", "type": "User"}, "author_association": "MEMBER", "labels": [{"name": "bug"}]}
CHAIN = {"repo": "acme/widget", "issue": 7, "pr": {"number": 8, "state": "OPEN"},
         "last_outbound_text": "Pushed the fix; waiting on review."}


def comment(login, at, body, kind="User", state=None):
    c = {"user": {"login": login, "type": kind}, "author_association": "MEMBER", "body": body}
    if state:
        c.update(state=state, submitted_at=at)
    else:
        c["created_at"] = at
    return c


class Fakes:
    """A temp dir with a fake gh and curl on PATH, and the environment `ask` runs in."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.log, self.sent, self.calls = self.dir / "decisions.jsonl", self.dir / "sent.json", self.dir / "gh-calls"
        (self.dir / "bin").mkdir()
        self.script("curl", 'cat > "$FAKE_SENT"\nprintf %s "$FAKE_REPLY"\n')
        self.script("gh", 'echo "$*" >> "$FAKE_GH_CALLS"\n[ -n "${FAKE_GH_FAIL:-}" ] && exit 1\n'
                          'case "$2" in */comments*) cat "$FAKE_DIR/comments" ;; */reviews*) cat "$FAKE_DIR/reviews" ;;'
                          ' *) cat "$FAKE_DIR/issue" ;; esac\n')
        self.serve(ISSUE, [comment("filer", "2026-01-02T03:00:00Z", "Still crashes.")],
                   [comment("filer", "2026-01-02T04:00:00Z", "", state="APPROVED")])
        self.env = dict(os.environ, PATH=f"{self.dir / 'bin'}:{os.environ.get('PATH', '')}", DECISIONS_LOG=str(self.log),
                        FAKE_SENT=str(self.sent), FAKE_REPLY=json.dumps(REPLY), FAKE_GH_CALLS=str(self.calls),
                        FAKE_DIR=str(self.dir), NANOCLAW_DECISIONS="shadow", NANOCLAW_DECISION_MODEL="test/model")

    def script(self, name, body):
        path = self.dir / "bin" / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def serve(self, issue, comments, reviews):
        (self.dir / "issue").write_text(json.dumps(issue))
        (self.dir / "comments").write_text("".join(json.dumps(c) + "\n" for c in comments))
        (self.dir / "reviews").write_text("".join(json.dumps(r) + "\n" for r in reviews))

    def logged(self, wait_s=8.0):
        """The decisions.jsonl rows, waiting up to wait_s for the first one."""
        end = time.monotonic() + wait_s
        while time.monotonic() < end and not (self.log.exists() and self.log.read_text().strip()):
            time.sleep(0.05)
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def cleanup(self):
        self.tmp.cleanup()


class Request(unittest.TestCase):
    def data(self, comments):
        return {"thread": THREAD, "chain": CHAIN, "role": "slang-fixer", "issue": ISSUE, "comments": comments,
                "now": "2026-01-03T00:00Z"}

    def test_state_reads_the_thread_oldest_first(self):
        comments = [nudge_decision.entry(c, w) for c, w in (
            (comment("filer", "2026-01-02T03:00:00Z", "Please also cover arrays."), "#7"),
            (comment("nv-slang-bot[bot]", "2026-01-01T00:00:00Z", "Fix in #8.", kind="Bot"), "#7"),
            (comment("github-actions[bot]", "2026-01-02T05:00:00Z", "Automated notice.", kind="Bot"), "PR #8"),
            (comment("filer", "2026-01-02T04:00:00Z", "", state="APPROVED"), "PR #8"))]
        req = nudge_decision.request(self.data(comments))
        state = req["state"]
        self.assertEqual([c["at"] for c in state["comments"]],
                         ["2026-01-01T00:00Z", "2026-01-02T03:00Z", "2026-01-02T04:00Z", "2026-01-02T05:00Z"])
        self.assertEqual([(c["ours"], c["bot"], c["kind"]) for c in state["comments"]],
                         [(True, True, "comment"), (False, False, "comment"), (False, False, "review approved"),
                          (False, True, "comment")])
        self.assertEqual(state["our_pull_requests"], [{"number": 8, "state": "open"}])
        self.assertEqual(state["last_github_activity_by_bot"], "2026-01-01T00:00Z")
        self.assertEqual(state["session_last_message"], CHAIN["last_outbound_text"])
        self.assertEqual(state["body"], "Repro below.")
        self.assertEqual((state["session_role"], state["labels"], state["chain"]), ("slang-fixer", ["bug"], THREAD))
        question = req["questions"]["next_move"]
        self.assertEqual((question["type"], sorted(question["criteria"])), ("choice", ["bot", "human", "nobody"]))

    def test_a_long_thread_keeps_its_first_5_and_last_25_comments_and_cuts_long_bodies(self):
        comments = [nudge_decision.entry(comment("filer", f"2026-01-01T{h:02d}:00:00Z", "x" * 5000), "#7")
                    for h in range(20)] + [nudge_decision.entry(comment("filer", f"2026-01-02T{h:02d}:00:00Z", "y"), "#7")
                                           for h in range(20)]
        state = nudge_decision.request(self.data(comments))["state"]
        self.assertEqual((state["comments_total"], len(state["comments"])), (40, 30))
        self.assertEqual(state["comments"][4]["at"], "2026-01-01T04:00Z")
        self.assertEqual(state["comments"][5]["at"], "2026-01-01T15:00Z")
        self.assertIn(" [...] ", state["comments"][0]["body"])
        self.assertLess(len(state["comments"][0]["body"]), 1300)


@unittest.skipUnless(shutil.which("jq"), "decide.sh needs jq")
class Ask(unittest.TestCase):
    def setUp(self):
        self.fakes = Fakes()

    def tearDown(self):
        self.fakes.cleanup()

    def ask(self, **env):
        stdin = json.dumps({"thread": THREAD, "chain": CHAIN, "role": "slang-fixer"})
        r = subprocess.run([sys.executable, str(SCRIPT)], input=stdin, capture_output=True, text=True,
                           env={**self.fakes.env, **env}, timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_shadow_mode_records_the_answer_next_to_the_nudge(self):
        self.ask()
        rows = self.fakes.logged()
        self.assertEqual(len(rows), 1)
        self.assertEqual({k: rows[0][k] for k in ("workflow", "mode", "current", "ref", "answered")},
                         {"workflow": "supervise-nudge", "mode": "shadow", "current": "nudge", "ref": THREAD,
                          "answered": True})
        sent = json.loads(self.fakes.sent.read_text())
        self.assertEqual(sent["model"], "test/model")
        self.assertEqual([(c["where"], c["kind"]) for c in sent["state"]["comments"]],
                         [("#7", "comment"), ("PR #8", "comment"), ("PR #8", "review approved")])

    def test_decisions_off_reads_nothing_and_records_nothing(self):
        self.ask(NANOCLAW_DECISIONS="off")
        self.assertFalse(self.fakes.calls.exists())
        self.assertEqual(self.fakes.logged(wait_s=0.5), [])

    def test_a_gh_failure_records_nothing(self):
        self.ask(FAKE_GH_FAIL="1")
        self.assertTrue(self.fakes.calls.exists())
        self.assertEqual(self.fakes.logged(wait_s=0.5), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
