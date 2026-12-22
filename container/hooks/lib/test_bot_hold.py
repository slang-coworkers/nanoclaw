"""Tests for gate-bot-hold.sh and lib/bot_hold.py, with a fake gh on PATH.

Item 5 of o/r carries the no-bot label; item 6 does not; item 99 cannot be read. The current
branch's pull request is 5, and comment 77 belongs to item 5.
"""

import json
import os
import subprocess
import tempfile
import unittest

HOOKS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(HOOKS, "gate-bot-hold.sh")

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(" ".join(a) + "\n")
labels = {"5": ["bug", "No-Bot"], "6": ["bug"]}
if a[0] == "api":
    ep = a[1].replace("{owner}/{repo}", "o/r")
    if ep.endswith("/comments/77"):
        print(json.dumps({"url": "https://api.github.com/repos/o/r/issues/5"}))
        sys.exit(0)
    n = ep.rsplit("/", 1)[-1]
else:  # pr view [<branch>]
    n = "5" if len(a) < 3 or a[2].startswith("-") else {"fix-6": "6"}.get(a[2], "99")
if n not in labels:
    print("HTTP 404: Not Found", file=sys.stderr)
    sys.exit(1)
print(json.dumps({"labels": labels[n], "url": "https://github.com/o/r/issues/" + n}))
'''


class BotHoldGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        bin_dir = os.path.join(self.tmp.name, "bin")
        os.mkdir(bin_dir)
        gh = os.path.join(bin_dir, "gh")
        with open(gh, "w") as f:
            f.write(FAKE_GH)
        os.chmod(gh, 0o755)
        self.log = os.path.join(self.tmp.name, "gh.log")
        self.env = {"PATH": bin_dir + os.pathsep + os.environ["PATH"], "FAKE_GH_LOG": self.log, "HOME": self.tmp.name}

    def tearDown(self):
        self.tmp.cleanup()

    def run_gate(self, tool, tool_input):
        hook = json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": self.tmp.name})
        p = subprocess.run(["bash", GATE], input=hook, env=self.env, capture_output=True, text=True, check=False)
        return p.returncode, p.stderr.strip()

    def bash(self, command):
        return self.run_gate("Bash", {"command": command})

    def gh_calls(self):
        return open(self.log).read().splitlines() if os.path.exists(self.log) else []

    def assert_held(self, result):
        code, err = result
        self.assertEqual(code, 2, err)
        self.assertIn("BOT HOLD: https://github.com/o/r/issues/5 has the no-bot label", err)
        self.assertEqual(len(err.splitlines()), 1)

    def test_refuses_gh_writes_on_a_held_item(self):
        self.assert_held(self.bash("gh issue comment 5 --body-file /tmp/c.md"))
        self.assert_held(self.bash("gh issue close https://github.com/o/r/issues/5 -c done"))
        self.assert_held(self.bash("gh pr review -r 5 -b 'needs work'"))
        self.assert_held(self.bash("gh pr merge -s -d 5"))
        self.assert_held(self.bash("cd /work && gh pr comment -b 'pushed a fix'"))

    def test_refuses_gh_api_writes_on_a_held_item(self):
        self.assert_held(self.bash("gh api repos/{owner}/{repo}/issues/5/comments -f body=hi"))
        self.assert_held(self.bash('N=5; gh api -X PATCH "repos/o/r/issues/$N" -f state=closed'))
        self.assert_held(self.bash("gh api -X POST repos/o/r/pulls/5/reviews --input review.json"))
        self.assert_held(self.bash("gh api -X DELETE repos/o/r/issues/comments/77"))

    def test_refuses_github_mcp_writes_on_a_held_item(self):
        self.assert_held(self.run_gate("mcp__github__add_issue_comment",
                                       {"owner": "o", "repo": "r", "issue_number": 5, "body": "hi"}))

    def test_allows_writes_on_an_item_without_the_label(self):
        self.assertEqual(self.bash("gh issue comment 6 -b hi")[0], 0)
        self.assertEqual(self.bash("gh pr comment fix-6 -b hi")[0], 0)
        self.assertEqual(self.bash("gh api repos/o/r/issues/6/labels -f 'labels[]=bug'")[0], 0)

    def test_allows_reads_without_asking_github(self):
        self.assertEqual(self.bash("gh issue view 5 --comments")[0], 0)
        self.assertEqual(self.bash("gh api repos/o/r/issues/5 --jq .labels")[0], 0)
        self.assertEqual(self.run_gate("mcp__github__get_issue", {"owner": "o", "repo": "r", "issue_number": 5})[0], 0)
        self.assertEqual(self.bash("git push origin HEAD && echo done")[0], 0)
        self.assertEqual(self.gh_calls(), [])

    def test_refuses_a_write_whose_labels_cannot_be_read(self):
        code, err = self.bash("gh issue comment 99 -b hi")
        self.assertEqual(code, 2)
        self.assertIn("BOT HOLD CHECK FAILED", err)
        self.assertIn("HTTP 404", err)

    def test_off_switch(self):
        self.env["BOT_HOLD_GATE"] = "0"
        self.assertEqual(self.bash("gh issue comment 5 -b hi")[0], 0)


if __name__ == "__main__":
    unittest.main()
