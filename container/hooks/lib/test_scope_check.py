"""Tests for lib/scope_check.py, the shadow scope check that gate-pr-size.sh starts for a new PR.

The end-to-end tests run the script with a fake `gh` and a fake `curl` first on PATH: the fake gh
serves fixture JSON for the PR, its issue and its files (through the script's own `--jq` filter
for the paginated files, as `gh api --paginate --jq` does), and the fake curl answers every
decisions call, so lib/decide.sh logs real rows to a scratch decisions log.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "scope_check.py")
HOOK = os.path.join(HERE, "..", "gate-pr-size.sh")
sys.path.insert(0, HERE)
import scope_check

FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_LOG"
filter=""; path=""
for a in "$@"; do [ "$prev" = --jq ] && filter="$a"; case "$a" in repos/*) path="$a";; esac; prev="$a"; done
case "$path" in
  */pulls/7) cat "$FIX/pr.json" ;;
  */issues/12) cat "$FIX/issue.json" ;;
  */pulls/7/files*) jq -r "$filter" "$FIX/files.json" ;;
  *) exit 1 ;;
esac
"""
FAKE_CURL = "#!/bin/sh\ncat >> \"$FAKE_SENT\"\necho >> \"$FAKE_SENT\"\nprintf %s '{\"answers\":{\"needed\":{\"type\":\"noul\",\"noul\":0.2}}}'\n"
PATCH = "@@ -1,2 +1,3 @@\n a\n+b\n c\n@@ -10,2 +11,2 @@ fn\n x\n y\n@@ -20,1 +21,1 @@\n-old\n+new"
PR = {"title": "Fix #12: a crash", "body": "Fixes #99 too."}
ISSUE = {"number": 12, "title": "A crash", "body": "It crashes."}
FILES = [{"filename": "src/a.cpp", "status": "modified", "patch": PATCH},
         {"filename": "src/gone.cpp", "status": "removed", "patch": "@@ -1 +0,0 @@\n-x"}]


def read_rows(log):
    if not os.path.exists(log):
        return []
    with open(log) as f:
        return [json.loads(line) for line in f]


class PureTest(unittest.TestCase):
    def test_linked_issue_prefers_the_title(self):
        self.assertEqual(scope_check.linked_issue("Fix #12: x", "Fixes #99"), 12)
        self.assertEqual(scope_check.linked_issue("Speed up x", "This PR resolves #34."), 34)
        self.assertIsNone(scope_check.linked_issue("Speed up x", "See #5 for background."))

    def test_hunks_skips_context_only_hunks_and_the_preamble(self):
        hs = scope_check.hunks("diff --git a b\n" + PATCH)
        self.assertEqual([h[0] for h in hs], ["@@ -1,2 +1,3 @@", "@@ -20,1 +21,1 @@"])

    def test_requests_name_each_hunk_and_stop_at_the_cap(self):
        reqs = scope_check.requests(PR, ISSUE, FILES[:1])
        self.assertEqual([r for r, _ in reqs], ["src/a.cpp @@ -1,2 +1,3 @@", "src/a.cpp @@ -20,1 +21,1 @@"])
        state = reqs[0][1]["state"]
        self.assertEqual((state["file"], state["changed_files"]), ("src/a.cpp", ["src/a.cpp"]))
        self.assertTrue(state["issue"].startswith("#12 A crash"))
        self.assertEqual(reqs[0][1]["questions"]["needed"]["type"], "noul")
        many = [{"filename": f"f{i}.cpp", "patch": PATCH} for i in range(20)]
        self.assertEqual(len(scope_check.requests(PR, ISSUE, many)), scope_check.MAX_HUNKS)


class EndToEndTest(unittest.TestCase):
    def run_script(self, pr=PR, decisions="shadow", hook=False):
        tmp = tempfile.mkdtemp()
        for name, body in (("gh", FAKE_GH), ("curl", FAKE_CURL)):
            with open(os.path.join(tmp, name), "w") as f:
                f.write(body)
            os.chmod(os.path.join(tmp, name), 0o755)
        for name, data in (("pr.json", pr), ("issue.json", ISSUE), ("files.json", FILES)):
            with open(os.path.join(tmp, name), "w") as f:
                json.dump(data, f)
        log = os.path.join(tmp, "decisions.jsonl")
        env = {**os.environ, "PATH": tmp + os.pathsep + os.environ["PATH"], "FIX": tmp,
               "FAKE_LOG": os.path.join(tmp, "gh.log"), "FAKE_SENT": os.path.join(tmp, "sent"),
               "NANOCLAW_DECISIONS": decisions, "NANOCLAW_DECISION_MODEL": "m", "DECISIONS_LOG": log}
        env.pop("NANOCLAW_DECISIONS_ACT", None)
        if not hook:
            subprocess.run([sys.executable, SCRIPT, "https://github.com/o/r/pull/7"], env=env, timeout=60, check=True)
            return read_rows(log)
        event = {"tool_name": "Bash", "tool_input": {"command": "gh pr create --title t --body b"},
                 "tool_response": {"stdout": "https://github.com/o/r/pull/7\n"}}
        subprocess.run(["bash", HOOK], input=json.dumps(event), env=env, text=True, timeout=60, check=False)
        for _ in range(100):  # the check runs detached; wait for both rows
            rows = read_rows(log)
            if len(rows) >= 2 or decisions == "off":
                return rows
            time.sleep(0.1)
        return rows

    def test_logs_one_row_per_hunk_of_the_files_left_in_the_pr(self):
        rows = self.run_script()
        self.assertEqual([r["ref"] for r in rows],
                         ["o/r#7 src/a.cpp @@ -1,2 +1,3 @@", "o/r#7 src/a.cpp @@ -20,1 +21,1 @@"])
        self.assertTrue(all(r["workflow"] == "scope-check" and r["current"] == "posted" and r["answered"] for r in rows))

    def test_the_pr_size_hook_starts_the_check_only_when_decisions_are_on(self):
        self.assertEqual(len(self.run_script(hook=True)), 2)
        self.assertEqual(self.run_script(hook=True, decisions="off"), [])

    def test_a_pr_that_names_no_issue_is_not_asked_about(self):
        self.assertEqual(self.run_script(pr={"title": "Tidy up", "body": ""}), [])


if __name__ == "__main__":
    unittest.main()
