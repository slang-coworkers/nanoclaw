from __future__ import annotations

import unittest

import helpers  # noqa: F401
from compare import DEFAULT_THRESHOLDS, decide

PROSE = [".adoc"]


def side(outcome="changed", files=None, tests="pass", state="final"):
    repos = {}
    for (repo, path), (removed, added) in (files or {}).items():
        repos.setdefault(repo, {})[path] = {
            "added": added,
            "removed": removed,
            "opaque": False,
        }
    return {
        "state": state,
        "outcome": outcome,
        "tests": tests,
        "repos": repos,
        "diffSource": {r: "bundle" for r in repos},
    }


def run(ours, eric):
    return decide(ours, eric, DEFAULT_THRESHOLDS, PROSE)


A = {
    ("grp/docs", "ch/a.adoc"): (
        ["must be greater than zero"],
        ["must be greater than one"],
    )
}


class Decide(unittest.TestCase):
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

    def test_identical_change_matches(self):
        self.assertEqual(run(side(files=A), side(files=A))[0], "match")

    def test_different_identifiers_mismatch(self):
        ours = {("grp/docs", "ch/a.adoc"): ([], ["Call vkCmdAlphaThing here."])}
        eric = {("grp/docs", "ch/a.adoc"): ([], ["Call vkCmdBetaThing here."])}
        status, dims, _ = run(side(files=ours), side(files=eric))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "identifiers"))
        self.assertEqual(dims["identifiers"]["onlyOurs"], ["vkCmdAlphaThing"])

    def test_different_repos_mismatch(self):
        eric = {("grp/other", "ch/a.adoc"): A[("grp/docs", "ch/a.adoc")]}
        status, dims, _ = run(side(files=A), side(files=eric))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "repos"))

    def test_tests_pass_vs_fail_mismatch(self):
        status, dims, _ = run(side(files=A, tests="pass"), side(files=A, tests="fail"))
        self.assertEqual((status, dims["decidedBy"]), ("mismatch", "tests"))
        # Other test differences are reported, not decisive.
        self.assertEqual(
            run(side(files=A, tests="pass"), side(files=A, tests="none"))[0], "match"
        )

    def test_same_files_different_wording_is_undecided(self):
        ours = {
            ("grp/docs", "ch/a.adoc"): (["old text"], ["The value must be positive."])
        }
        eric = {
            ("grp/docs", "ch/a.adoc"): (
                ["old text"],
                ["It is required that the value exceeds zero."],
            )
        }
        status, _, reasons = run(side(files=ours), side(files=eric))
        self.assertEqual(status, "undecided")
        self.assertTrue(any("similarity" in r for r in reasons))

    def test_unavailable_diff_never_mismatches_on_files(self):
        ours = side(files={})
        ours["repos"] = {"grp/docs": {}}
        ours["diffSource"] = {"grp/docs": "unavailable"}
        status, _, reasons = run(ours, side(files=A))
        self.assertEqual(status, "undecided")
        self.assertIn("diff unavailable", reasons[0])


if __name__ == "__main__":
    unittest.main()
