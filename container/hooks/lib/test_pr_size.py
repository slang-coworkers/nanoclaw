"""Tests for gate-pr-size.sh and lib/pr_size.py.

Each test runs the hook the way the runtimes do, with the PostToolUse JSON on stdin of
`bash gate-pr-size.sh`, and a fake `gh` first on PATH. The fake records its arguments and
prints a fixture of PR file pages through the hook's own `--jq` filter, as `gh api --paginate
--jq` does for every page, so the count is computed from real GitHub-shaped JSON.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "gate-pr-size.sh")
COMPLIANCE_CHECK = os.path.join(HERE, "..", "..", "skills", "compliance-check", "scripts", "compliance_check.py")
sys.path.insert(0, HERE)
import pr_size

FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_GH_LOG"
[ -n "${FAKE_GH_FAIL:-}" ] && { echo "HTTP 502: Bad Gateway" >&2; exit 1; }
while [ $# -gt 0 ]; do [ "$1" = "--jq" ] && filter="$2"; shift; done
jq -r "$filter" "$FAKE_GH_PAGES"
"""
URL = "https://github.com/o/r/pull/7"
CREATE = "cd /work/r && gh pr create --base main --title t --body-file /tmp/b.md"
# The tool_response shapes: Claude Code's Bash object, and a plain string.
CLAUDE_RESPONSE = {"stdout": URL + "\n", "stderr": "", "interrupted": False}
STRING_RESPONSE = f"Creating pull request for feature into main in o/r\n\n{URL}\n"


class PrSizeHookTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bin_dir = os.path.join(tmp.name, "bin")
        os.mkdir(bin_dir)
        with open(os.path.join(bin_dir, "gh"), "w") as fh:
            fh.write(FAKE_GH)
        os.chmod(os.path.join(bin_dir, "gh"), 0o755)
        self.log = os.path.join(tmp.name, "gh.log")
        self.pages = os.path.join(tmp.name, "pages.json")
        self.env = {k: v for k, v in os.environ.items() if k != "PR_SIZE_WARN_LINES"} | {
            "PATH": bin_dir + os.pathsep + os.environ["PATH"], "FAKE_GH_LOG": self.log, "FAKE_GH_PAGES": self.pages}

    def set_pages(self, *pages: list[tuple[str, int, int]]) -> None:
        with open(self.pages, "w") as fh:
            fh.writelines(json.dumps([{"filename": n, "status": "modified", "additions": a, "deletions": d}
                                      for n, a, d in page]) + "\n" for page in pages)

    def run_hook(self, response: object, command: str = CREATE, env: dict[str, str] | None = None) -> tuple[int, str]:
        payload = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": command},
                   "tool_response": response, "cwd": "/workspace/agent"}
        proc = subprocess.run(["bash", SCRIPT], input=json.dumps(payload), capture_output=True, text=True,
                              env=self.env | (env or {}), check=False)
        return proc.returncode, proc.stderr.strip()

    def gh_calls(self) -> list[str]:
        if not os.path.exists(self.log):
            return []
        with open(self.log) as fh:
            return fh.read().splitlines()

    def test_over_the_limit_warns_for_both_response_shapes(self) -> None:
        self.set_pages([("src/a.py", 90, 10), ("src/b.py", 30, 20)])
        for response in (CLAUDE_RESPONSE, STRING_RESPONSE):
            code, err = self.run_hook(response)
            self.assertEqual(code, 2, response)
            self.assertIn(f"{URL} changes 150 non-test lines, over the limit of 100.", err)
            self.assertIn("Maintainers asked for PRs of about 100 changed lines or less, tests apart.", err)
            self.assertIn("first a foundation PR with no behaviour change, then small PRs, each linking the plan", err)
            self.assertNotIn("week", err)
            self.assertEqual(len(err.splitlines()), 1)
        self.assertTrue(self.gh_calls()[0].startswith("api --paginate repos/o/r/pulls/7/files?per_page=100 --jq "))

    def test_a_curl_post_is_measured_from_its_html_url(self) -> None:
        self.set_pages([("src/a.py", 150, 0)])
        response = {"stdout": json.dumps({"url": "https://api.github.com/repos/o/r/pulls/7", "html_url": URL})}
        code, err = self.run_hook(response, command="curl -s -X POST https://api.github.com/repos/o/r/pulls -d @b.json")
        self.assertEqual(code, 2)
        self.assertIn("150 non-test lines", err)

    def test_under_the_limit_is_silent(self) -> None:
        self.set_pages([("src/a.py", 60, 40)])
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE), (0, ""))

    def test_test_files_do_not_count_on_any_page(self) -> None:
        tests = [("tests/big.py", 400, 0), ("src/test/x.c", 50, 0), ("test_y.py", 50, 0), ("src/y_test.go", 50, 0),
                 ("src/z.test.ts", 50, 0), ("web/w.spec.js", 50, 0)]
        self.set_pages([("src/a.py", 80, 0), *tests[:3]], [*tests[3:], ("src/c.py", 10, 10)])
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE), (0, ""))
        self.set_pages([("src/a.py", 80, 0), *tests[:3]], [*tests[3:], ("src/c.py", 11, 10)])
        code, err = self.run_hook(CLAUDE_RESPONSE)
        self.assertEqual(code, 2)
        self.assertIn("101 non-test lines", err)

    def test_the_test_file_rule_is_the_compliance_reports_rule(self) -> None:
        spec = importlib.util.spec_from_file_location("compliance_check", COMPLIANCE_CHECK)
        cc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cc)
        self.assertEqual(pr_size.TEST_DIR_SEGMENTS, cc.TEST_DIR_SEGMENTS)
        self.assertEqual(pr_size.TEST_DIR_SUFFIXES, cc.TEST_DIR_SUFFIXES)
        self.assertEqual(pr_size.TEST_BASENAME_GLOBS, cc.TEST_BASENAME_GLOBS)
        for path in ("tests/a.py", "a/test/b.c", "test_a.py", "a/b_test.go", "a/b.test.ts", "b.spec.js",
                     "src/a.py", "testing/a.py", "contest.py", "test.py", "src/latest_x.py", "Tests/a.py",
                     "tools/slang-unit-test/a.cpp", "a/unit-tests/b.cpp", "tools/slang-test/main.cpp",
                     "tools/render-test/a.cpp", "tools/test-server/a.cpp", "src/unit-testing/a.cpp"):
            self.assertEqual(pr_size.is_test_path(path), cc.is_test_path(path), path)

    def test_no_pr_url_is_silent_and_reads_nothing(self) -> None:
        self.set_pages([("src/a.py", 500, 0)])
        response = {"stdout": "", "stderr": "pull request create failed: GraphQL: No commits between main and feature"}
        self.assertEqual(self.run_hook(response), (0, ""))
        self.assertEqual(self.gh_calls(), [])

    def test_a_github_failure_is_silent(self) -> None:
        self.set_pages([("src/a.py", 500, 0)])
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE, env={"FAKE_GH_FAIL": "1"}), (0, ""))
        with open(self.pages, "w") as fh:
            fh.write('{"message": "Not Found"}\n')
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE), (0, ""))

    def test_zero_turns_the_warning_off_and_a_count_moves_the_limit(self) -> None:
        self.set_pages([("src/a.py", 150, 0)])
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE, env={"PR_SIZE_WARN_LINES": "0"}), (0, ""))
        self.assertEqual(self.gh_calls(), [])
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE, env={"PR_SIZE_WARN_LINES": "200"}), (0, ""))
        self.assertEqual(self.run_hook(CLAUDE_RESPONSE, env={"PR_SIZE_WARN_LINES": "149"})[0], 2)

    def test_commands_that_do_not_create_a_pr_are_silent(self) -> None:
        self.set_pages([("src/a.py", 150, 0)])
        for command in ("gh pr view 7", "gh pr edit 7 --body x", "gh api repos/o/r/pulls/7/comments -X POST -f body=x"):
            self.assertEqual(self.run_hook(CLAUDE_RESPONSE, command=command), (0, ""), command)
        self.assertEqual(self.gh_calls(), [])


if __name__ == "__main__":
    unittest.main()
