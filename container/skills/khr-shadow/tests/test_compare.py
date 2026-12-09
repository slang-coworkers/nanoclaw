from __future__ import annotations

import unittest

import helpers  # noqa: F401
from compare import DEFAULT_THRESHOLDS, decide

BASE = "a" * 40


def side(
    outcome="changed",
    files=None,
    tests="pass",
    state="final",
    base=BASE,
    complete=True,
    conflicts=(),
):
    repos = {}
    for (repo, path), lines in (files or {}).items():
        entry = repos.setdefault(
            repo,
            {
                "base": base,
                "complete": complete,
                "reason": None if complete else "x",
                "files": {},
            },
        )
        entry["files"][path] = {
            "op": "modified",
            "opaque": None,
            "hunks": [{"oldStart": 10, "lines": list(lines)}],
        }
    return {
        "state": state,
        "outcome": outcome,
        "tests": tests,
        "repos": repos,
        "conflicts": list(conflicts),
    }


def run(ours, eric):
    return decide(ours, eric, DEFAULT_THRESHOLDS)


F = ("grp/docs", "ch/a.adoc")
A = {
    F: [
        " The value",
        "-must be greater than zero",
        "+must be greater than one",
        " here.",
    ]
}


class Decide(unittest.TestCase):
    def test_code_whitespace_difference_is_not_a_match(self):
        # Codex r2 finding 1.
        c = ("grp/tools", "src/x.py")
        ours = {c: ['-    return "a b"', '+    return "ab"']}
        eric = {c: ['-    return "a b"', '+    return "a  b"']}
        self.assertEqual(run(side(files=ours), side(files=eric))[0], "undecided")
        self.assertEqual(run(side(files=ours), side(files=ours))[0], "match")

    def test_a_rewrap_is_undecided_for_the_judge(self):
        # Round 6: no reflow; a re-wrapped paragraph is a difference.
        inplace = {F: [" The value must", "-be zero here", "+be one here", " today."]}
        rewrap = {
            F: [
                "-The value must",
                "-be zero here",
                "-today.",
                "+The value must be",
                "+one here today.",
            ]
        }
        status, _, reasons = run(side(files=inplace), side(files=rewrap))
        self.assertEqual(status, "undecided")
        self.assertTrue(any("edits differ" in r for r in reasons))
        self.assertEqual(run(side(files=rewrap), side(files=rewrap))[0], "match")

    def test_a_conflicting_source_reply_is_undecided(self):
        # Codex r2 finding 4.
        status, dims, _ = run(side("no-change"), side("no-change", conflicts=["x"]))
        self.assertEqual((status, dims["conflicts"]), ("undecided", ["x"]))

    def test_one_sided_and_pending(self):
        self.assertEqual(run(None, side())[0], "eric-only")
        self.assertEqual(run(None, side(state="pending"))[0], "eric-pending")
        self.assertEqual(run(side(), None)[0], "ours-only")
        self.assertEqual(run(side(state="pending"), None)[0], "ours-pending")
        self.assertEqual(run(side(state="pending"), side())[0], "ours-pending")
        self.assertEqual(run(side(), side(state="pending"))[0], "eric-pending")

    def test_outcomes(self):
        self.assertEqual(run(side("failed"), side("failed"))[0], "match")
        status, dims, _ = run(side("changed", A), side("no-change"))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "outcome"))
        self.assertEqual(run(side("rejected"), side("failed"))[0], "mismatch")
        self.assertEqual(run(side("no-change"), side("failed"))[0], "undecided")

    def test_equal_no_change_with_contradictory_tests_mismatch(self):
        # Codex finding 9 (second half).
        status, dims, _ = run(
            side("no-change", tests="pass"), side("no-change", tests="fail")
        )
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "tests"))

    def test_identical_located_edits_on_same_base_match(self):
        self.assertEqual(run(side(files=A), side(files=A))[0], "match")

    def test_different_base_never_matches(self):
        status, _, reasons = run(side(files=A), side(files=A, base="b" * 40))
        self.assertEqual(status, "undecided")
        self.assertIn("different base", reasons[0])

    def test_incomplete_never_matches(self):
        status, _, reasons = run(side(files=A), side(files=A, complete=False))
        self.assertEqual(status, "undecided")
        self.assertIn("incomplete", reasons[0])

    def test_must_versus_may_is_not_a_match(self):
        # Codex finding 2: high similarity alone must not match.
        long = "Applications {} call this command only after the example object was created and bound."
        ours = {F: ["+" + long.format("must")]}
        eric = {F: ["+" + long.format("may")]}
        status, dims, reasons = run(side(files=ours), side(files=eric))
        self.assertEqual(status, "undecided")
        self.assertGreater(dims["similarity"], 0.85)
        self.assertTrue(any("edits differ" in r for r in reasons))

    def test_same_word_swap_in_other_sentence_is_not_a_match(self):
        # Codex finding 1.
        ctx = [" Call vkCmdAlpha with count one.", " Call vkCmdBeta with count one."]
        ours = {
            F: [
                "-Call vkCmdAlpha with count one.",
                "+Call vkCmdAlpha with count two.",
                ctx[1],
            ]
        }
        eric = {
            F: [
                ctx[0],
                "-Call vkCmdBeta with count one.",
                "+Call vkCmdBeta with count two.",
            ]
        }
        self.assertNotEqual(run(side(files=ours), side(files=eric))[0], "match")

    def test_different_identifiers_mismatch(self):
        ours = {F: ["+Call vkCmdAlphaThing here."]}
        eric = {F: ["+Call vkCmdBetaThing here."]}
        status, dims, _ = run(side(files=ours), side(files=eric))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "identifiers"))
        self.assertEqual(dims["identifiers"]["onlyOurs"], ["vkCmdAlphaThing"])

    def test_different_repos_mismatch(self):
        eric = {("grp/other", "ch/a.adoc"): A[F]}
        status, dims, _ = run(side(files=A), side(files=eric))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "repos"))

    def test_tests_pass_vs_fail_mismatch(self):
        status, dims, _ = run(side(files=A, tests="pass"), side(files=A, tests="fail"))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "tests"))
        self.assertEqual(
            run(side(files=A, tests="pass"), side(files=A, tests="none"))[0], "match"
        )

    def test_unverified_tests_against_fail_never_match(self):
        # Identical edits, but our checks never covered what Eric's failed on.
        status, dims, reasons = run(
            side(files=A, tests="unverified"), side(files=A, tests="fail")
        )
        self.assertEqual(status, "undecided")
        self.assertNotIn("decidedBy", dims)
        self.assertIn("tests: ours unverified, eric fail", reasons)
        status, _, _ = run(
            side("no-change", tests="unverified"), side("no-change", tests="fail")
        )
        self.assertEqual(status, "undecided")
        # Not a contradiction either: the other dimensions still decide.
        eric = {("grp/other", "ch/a.adoc"): A[F]}
        status, dims, _ = run(
            side(files=A, tests="unverified"), side(files=eric, tests="fail")
        )
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "repos"))

    def test_incomplete_side_never_mismatches_on_files(self):
        ours = side(files={("grp/docs", "other.adoc"): ["+x"]}, complete=False)
        status, _, _reasons = run(ours, side(files=A))
        self.assertEqual(status, "undecided")


if __name__ == "__main__":
    unittest.main()


class CodexRound5(unittest.TestCase):
    def test_r5_1_a_lone_final_cr_is_a_real_byte(self):
        from diffnorm import parse_git_diff

        def diff(new: bytes) -> dict:
            text = (
                b"diff --git a/run.sh b/run.sh\n--- a/run.sh\n+++ b/run.sh\n"
                b"@@ -1 +1 @@\n-printf old\n\\ No newline at end of file\n"
                b"+" + new + b"\n\\ No newline at end of file\n"
            )
            files, problems = parse_git_diff(text)
            self.assertEqual(problems, [])
            return {"op": "modified", "opaque": None, "hunks": files["run.sh"].hunks}

        def with_files(change):
            s = side()
            s["repos"] = {
                "grp/tools": {
                    "base": BASE,
                    "complete": True,
                    "files": {"run.sh": change},
                }
            }
            return s

        a, b = diff(b"printf new"), diff(b"printf new\r")
        self.assertEqual(run(with_files(a), with_files(b))[0], "undecided")
        self.assertEqual(run(with_files(a), with_files(a))[0], "match")

    def test_r5_1_the_final_newline_is_an_edit_and_crlf_still_equalizes(self):
        c = ("grp/tools", "x.c")
        add_eol = {c: ["-int x;", "\\ No newline at end of file", "+int x;"]}
        # Adding the final newline is a real change: the file is substantive.
        self.assertNotEqual(run(side(files=add_eol), side(files={}))[0], "match")
        crlf = {c: ["-int x;\r", "+int y;\r"]}
        lf = {c: ["-int x;", "+int y;"]}
        self.assertEqual(run(side(files=crlf), side(files=lf))[0], "match")

    def test_r5_2_an_uninspectable_mr_in_a_failed_reply_is_undecided(self):
        from ericside import group_replies, summarize_replies
        from test_markers import ISSUE, _reply, daemon_reply

        mr = (
            "docs",
            "https://gitlab.example.org/grp/docs/-/merge_requests/7",
            "created",
        )
        body = daemon_reply(
            mrs=(mr,),
            failures=("tools: permanent failure",),
            status="completed with permanent publication failures",
        )
        # The configured URL carries the default port: the MR is still ours to inspect.
        found, _ = group_replies([_reply(1, "failed", body)], ISSUE, None)
        eric = summarize_replies(found[5], "gitlab.example.org:443", ISSUE)
        self.assertEqual((eric["foreignLinks"], eric["conflicts"]), (0, []))
        self.assertEqual(eric["outcome"], "changed")
        # Another host's MR cannot be inspected: never equal to our early failure.
        eric = summarize_replies(found[5], "gitlab.other.example", ISSUE)
        self.assertIn("an MR link we cannot inspect", eric["conflicts"])
        ours = side("failed", tests="none")
        self.assertEqual(run(ours, eric)[0], "undecided")

    def test_r5_6_alignment_work_is_bounded(self):
        import time

        old = ("a b " * 40000).rstrip()
        new = ("b a " * 40000).rstrip()
        same = {F: [f"-{old}", f"+{new}"]}
        spaced = {F: [f"-{old}", f"+{new} "]}
        start = time.monotonic()
        self.assertEqual(run(side(files=same), side(files=same))[0], "match")
        self.assertEqual(run(side(files=same), side(files=spaced))[0], "undecided")
        self.assertLess(time.monotonic() - start, 2.0)
        big = {F: ["-x", "+y"] * 3000}  # more lines than maxAlignTokens
        status, _, reasons = run(side(files=big), side(files=big))
        self.assertEqual(status, "undecided")
        self.assertIn("too-large-to-align", " ".join(reasons))
