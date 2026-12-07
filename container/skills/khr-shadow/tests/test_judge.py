from __future__ import annotations

import sys
import time
import unittest

import helpers
from judge import DEFAULT_COMMAND, run_judge, validate


def cmd(mode):
    return [sys.executable, str(helpers.FAKE_JUDGE), mode, "{out}"]


class Judge(unittest.TestCase):
    def test_same_and_different(self):
        v = run_judge(cmd("same"), "prompt", 20)
        self.assertEqual((v.verdict, v.error), ("same", None))
        self.assertTrue(v.reasons)
        self.assertEqual(run_judge(cmd("different"), "p", 20).verdict, "different")
        self.assertEqual(run_judge(cmd("unsure"), "p", 20).verdict, "unsure")

    def test_failures_are_undecided(self):
        for mode, error in (
            ("badjson", "invalid-json"),
            ("extra", "bad-shape"),
            ("badverdict", "bad-verdict"),
            ("exit1", "exit-1"),
            ("noout", "no-output"),
        ):
            v = run_judge(cmd(mode), "p", 20)
            self.assertEqual((v.verdict, v.error), (None, error), mode)

    def test_timeout(self):
        start = time.monotonic()
        v = run_judge(cmd("sleep"), "p", 1)
        self.assertEqual((v.verdict, v.error), (None, "timeout"))
        self.assertLess(time.monotonic() - start, 15)

    def test_missing_binary(self):
        self.assertEqual(run_judge(["/nonexistent/judge"], "p", 5).error, "not-started")

    def test_default_command_shape(self):
        self.assertEqual(DEFAULT_COMMAND[:4], ["codex", "exec", "-s", "read-only"])
        self.assertIn("--output-schema", DEFAULT_COMMAND)
        self.assertEqual(DEFAULT_COMMAND[-1], "-")  # prompt on stdin, which is a file

    def test_validate(self):
        self.assertIsNone(validate({"verdict": "same", "reasons": []}).verdict)
        self.assertIsNone(validate({"verdict": "same", "reasons": [""]}).verdict)
        self.assertIsNone(validate(["same"]).verdict)


if __name__ == "__main__":
    unittest.main()
