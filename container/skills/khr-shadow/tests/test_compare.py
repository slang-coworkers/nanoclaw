from __future__ import annotations

import unittest

import helpers  # noqa: F401
from compare import DEFAULT_THRESHOLDS, decide

PROSE = [".adoc"]
BASE = "a" * 40


def side(
    outcome="changed",
    files=None,
    tests="pass",
    state="final",
    base=BASE,
    complete=True,
    plain=None,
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
        if plain is not None:
            entry["files"][path]["plain"] = plain
    return {
        "state": state,
        "outcome": outcome,
        "tests": tests,
        "repos": repos,
        "conflicts": list(conflicts),
    }


def run(ours, eric):
    return decide(ours, eric, DEFAULT_THRESHOLDS, PROSE)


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

    def test_rewrap_matches_only_with_our_plain_map(self):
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
        self.assertEqual(
            run(
                side(files=inplace, plain={"plain": [[1, 100]], "inBlock": []}),
                side(files=rewrap),
            )[0],
            "match",
        )
        self.assertEqual(run(side(files=inplace), side(files=rewrap))[0], "undecided")
        listing = run(
            side(files=inplace, plain={"plain": [[1, 9]], "inBlock": []}),
            side(files=rewrap),
        )
        self.assertEqual(
            listing[0], "undecided"
        )  # line 11 is inside a block in the base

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
        status, dims, reasons = run(
            side(files=ours, plain={"plain": [[1, 100]], "inBlock": []}),
            side(files=eric),
        )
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

    def test_incomplete_side_never_mismatches_on_files(self):
        ours = side(files={("grp/docs", "other.adoc"): ["+x"]}, complete=False)
        status, _, _reasons = run(ours, side(files=A))
        self.assertEqual(status, "undecided")


if __name__ == "__main__":
    unittest.main()
