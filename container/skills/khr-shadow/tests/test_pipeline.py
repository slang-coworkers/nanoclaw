from __future__ import annotations

import json
import os
import sqlite3
import stat
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

import helpers
from helpers import BASE_ADOC, BASE_XML, HOST, PID, SENTINEL, World

OURS_IN_PLACE = BASE_ADOC.replace("greater than zero", "greater than one")
ERIC_REWRAPPED = BASE_ADOC.replace(
    "The command vkCmdExampleDraw records a draw into the command buffer. The\n"
    "pname:exampleCount member must: be greater than zero when the example feature\n"
    "is enabled.\n",
    "The command vkCmdExampleDraw records a draw into the command buffer.\n"
    "The   pname:exampleCount member must: be greater than one when the\n"
    "example feature is enabled.\n",
)
ADOC = "chapters/example.adoc"
XML = "xml/registry.xml"


def xml_with(cmd: str) -> str:
    return BASE_XML.replace("</registry>", f'  <command name="{cmd}"/>\n</registry>')


def add_sentence(text: str) -> str:
    return BASE_ADOC.replace("Some other paragraph", text + "\n\nSome other paragraph")


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.w = World()

    def tearDown(self):
        self.w.close()

    def pair(self, note):
        rows = [p for p in self.w.report()["pairs"] if p["noteId"] == note]
        self.assertEqual(len(rows), 1)
        return rows[0]

    # --- matching rules end to end ----------------------------------------------

    def test_rewrap_and_whitespace_go_to_the_judge(self):
        # Round 6: no reflow. The script leaves a re-wrap undecided; only the
        # judge may call it the same.
        self.assertNotEqual(OURS_IN_PLACE, ERIC_REWRAPPED)
        self.w.our_job(9001, files={ADOC: OURS_IN_PLACE})
        self.w.ack(9001)
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9001")
        self.w.eric_reply(9001, "complete", head=head)
        code, _, err = self.w.run("run", "--no-judge")
        self.assertEqual(code, 0, err)
        row = self.pair(9001)
        self.assertEqual(
            (row["status"], row["verdictSource"], row["final"]),
            ("undecided", "script", False),
        )
        self.assertTrue(any("edits differ" in r for r in row["reasons"]))
        self.assertEqual(row["dimensions"]["identifiers"]["onlyEric"], [])
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        row = self.pair(9001)
        self.assertEqual(
            (row["status"], row["verdictSource"], row["final"]),
            ("codex-judged-same", "codex", True),
        )
        self.assertEqual(
            (
                row["ours"]["repos"]["grp/docs"]["source"],
                row["ours"]["repos"]["grp/docs"]["complete"],
            ),
            ("bundle", True),
        )
        self.assertEqual(
            (
                row["eric"]["repos"]["grp/docs"]["source"],
                row["eric"]["repos"]["grp/docs"]["complete"],
            ),
            ("versions", True),
        )
        self.assertEqual(self.w.judge_calls(), 1)

    def test_different_identifiers_mismatch(self):
        self.w.our_job(9002, files={XML: xml_with("vkCmdAlphaExample")})
        head = self.w.commit_variant({XML: xml_with("vkCmdBetaExample")}, "eric-9002")
        self.w.eric_reply(9002, "complete", head=head)
        self.assertEqual(self.w.run("run")[0], 0)
        row = self.pair(9002)
        self.assertEqual((row["status"], row["decidedBy"]), ("mismatch", "identifiers"))
        self.assertEqual(
            row["dimensions"]["identifiers"]["onlyEric"], ["vkCmdBetaExample"]
        )
        self.assertEqual(self.w.judge_calls(), 0)

    def test_undecided_goes_to_judge_once_and_rerun_is_identical(self):
        self.w.our_job(9003, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Applications must: use an even count.")}, "eric-9003"
        )
        self.w.eric_reply(9003, "complete", head=head)
        self.assertEqual(self.w.run("run", judge_mode="same")[0], 0)
        row = self.pair(9003)
        self.assertEqual(
            (row["status"], row["verdictSource"]), ("codex-judged-same", "codex")
        )
        self.assertTrue(row["reasons"])
        self.assertIn("scriptReasons", row["dimensions"])
        self.assertIn(
            "Verdict: codex-judged.", (self.w.reports / "shadow-report.md").read_text()
        )
        first = (self.w.reports / "shadow-report.json").read_bytes()
        first_md = (self.w.reports / "shadow-report.md").read_bytes()
        transport = self.w.transport()
        self.assertEqual(
            self.w.run("run", judge_mode="same", transport=transport)[0], 0
        )
        self.assertEqual(
            self.w.judge_calls(), 1
        )  # final verdict kept, judge not asked again
        # A settled thread is still read in full (one page here), nothing else:
        # an edited reply must be seen.
        self.assertEqual(len(transport.requests), 1)
        self.assertIn("/notes?", transport.requests[0])
        self.assertEqual((self.w.reports / "shadow-report.json").read_bytes(), first)
        self.assertEqual((self.w.reports / "shadow-report.md").read_bytes(), first_md)
        # The report is private.
        self.assertEqual(stat.S_IMODE(os.stat(self.w.reports).st_mode), 0o700)
        for name in ("shadow-report.json", "shadow-report.md"):
            self.assertEqual(
                stat.S_IMODE(os.stat(self.w.reports / name).st_mode), 0o600
            )
        self.assertEqual(stat.S_IMODE(os.stat(self.w.state).st_mode), 0o700)
        self.assertEqual(
            stat.S_IMODE(os.stat(self.w.state / "shadow.sqlite3").st_mode), 0o600
        )

    def test_judge_failure_is_undecided_and_retried_up_to_the_cap(self):
        self.w.our_job(9004, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-9004"
        )
        self.w.eric_reply(9004, "complete", head=head)
        for attempt in (1, 2, 3):
            self.assertEqual(self.w.run("run", judge_mode="badjson")[0], 0)
            row = self.pair(9004)
            self.assertEqual(row["status"], "undecided")
            self.assertEqual(row["judgeError"], "invalid-json")
            self.assertEqual(row["judgeAttempts"], min(attempt, 2))
        self.assertTrue(row["final"])
        self.assertEqual(self.w.judge_calls(), 2)

    def test_judge_timeout_is_undecided(self):
        self.w.our_job(9005, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-9005"
        )
        self.w.eric_reply(9005, "complete", head=head)
        cfg_judge = {"timeoutSeconds": 1, "maxAttempts": 1}
        self.assertEqual(self.w.run("run", judge_mode="sleep", judge=cfg_judge)[0], 0)
        row = self.pair(9005)
        self.assertEqual(
            (row["status"], row["judgeError"], row["final"]),
            ("undecided", "timeout", True),
        )

    def test_no_judge_leaves_undecided_open(self):
        self.w.our_job(9006, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-9006"
        )
        self.w.eric_reply(9006, "complete", head=head)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(9006)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertEqual(self.w.judge_calls(), 0)

    def mr_follow_up(self, note, versions):
        prior = self.w.commit_variant({XML: xml_with("vkCmdEarlierWork")}, "prior")
        helpers.git(self.w.seed, "push", "-q", str(self.w.cache / "docs"), "prior")
        self.w.base = prior  # our job's base is the MR head when the request came in
        self.w.our_job(note, iid=12, kind="mr", files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, f"eric-{note}")
        key = f"dep1:p{PID}:merge-request-discussion-note:12:abc123:{note}"
        self.w.add_note(
            "mr",
            12,
            f"ok\n\n<!-- khrbot:ack:{key} -->",
            helpers.SOURCE_USER,
            "2026-12-01T10:00:30Z",
        )
        body = (
            f"done\n\nDraft merge requests:\n"
            f"- [docs](https://{helpers.HOST}/grp/docs/-/merge_requests/12) — updated\n"
            f"\nTests:\n- `make check`: passed\n\n<!-- khrbot:complete:{key} -->"
        )
        self.w.add_note("mr", 12, body, helpers.SOURCE_USER, "2026-12-01T11:00:00Z")
        self.w.mr_routes(12, key, head, prior, versions=versions(prior, head))
        return prior, head

    def test_mr_thread_follow_up_compares_only_this_push(self):
        """An MR follow-up: the source bot's change is the push between two diff versions."""

        def versions(prior, head):
            return [
                {
                    "id": 1,
                    "created_at": "2026-11-30T09:00:00Z",
                    "head_commit_sha": prior,
                    "base_commit_sha": "0" * 40,
                },
                {
                    "id": 2,
                    "created_at": "2026-12-01T10:30:00Z",
                    "head_commit_sha": head,
                    "base_commit_sha": "0" * 40,
                },
                {
                    "id": 3,
                    "created_at": "2026-12-02T09:00:00Z",
                    "head_commit_sha": "f" * 40,
                    "base_commit_sha": "0" * 40,
                },
            ]

        prior, head = self.mr_follow_up(9501, versions)
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        row = self.pair(9501)
        self.assertEqual(row["thread"], {"projectId": PID, "kind": "mr", "iid": 12})
        eric = row["eric"]["repos"]["grp/docs"]
        self.assertEqual(
            (eric["base"], eric["head"], eric["complete"]), (prior, head, True)
        )
        self.assertEqual(row["ours"]["repos"]["grp/docs"]["source"], "bundle")
        self.assertEqual(row["status"], "match")

    # --- Codex round 1 regressions ---------------------------------------------

    def test_f6_extra_binary_file_is_not_a_match(self):
        self.w.our_job(9601, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9601")
        entries = self.w.gitlab_diffs(head) + [
            {
                "old_path": "payload.bin",
                "new_path": "payload.bin",
                "a_mode": "0",
                "b_mode": "100644",
                "diff": "",
                "new_file": True,
                "deleted_file": False,
                "renamed_file": False,
            }
        ]
        self.w.eric_reply(9601, "complete", head=head, entries=entries)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(9601)
        self.assertNotEqual(row["status"], "match")
        self.assertIn(
            "eric:grp/docs:payload.bin (binary-or-empty)", row["dimensions"]["opaque"]
        )

    def test_f7_compare_timeout_is_incomplete(self):
        self.w.our_job(9701, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9701")
        self.w.eric_reply(
            9701, "complete", head=head, compare_extra={"compare_timeout": True}
        )
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(9701)
        self.assertEqual(row["status"], "undecided")
        eric = row["eric"]["repos"]["grp/docs"]
        self.assertFalse(eric["complete"])
        self.assertIn("timed out", eric["reason"])

    def test_f8_missing_versions_never_fall_back_to_the_current_diff(self):
        self.w.our_job(9801, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9801")
        self.w.eric_reply(9801, "complete", head=head, versions=[])
        transport = self.w.transport()
        self.assertEqual(self.w.run("run", "--no-judge", transport=transport)[0], 0)
        row = self.pair(9801)
        self.assertEqual(row["status"], "undecided")
        self.assertEqual(
            row["eric"]["repos"]["grp/docs"]["reason"], "no-version-before-reply"
        )
        for url in transport.requests:
            self.assertNotIn("/compare", url)
            self.assertNotIn("/diffs", url)
            self.assertNotIn("/changes", url)

    def test_f8_updated_mr_without_a_pre_trigger_version_is_incomplete(self):
        def versions(prior, head):  # only the version made by this push
            return [
                {
                    "id": 2,
                    "created_at": "2026-12-01T10:30:00Z",
                    "head_commit_sha": head,
                    "base_commit_sha": "0" * 40,
                }
            ]

        self.mr_follow_up(9802, versions)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(9802)
        self.assertEqual(row["status"], "undecided")
        self.assertEqual(
            row["eric"]["repos"]["grp/docs"]["reason"], "no-version-before-trigger"
        )

    def test_f9_failed_reply_with_a_published_mr_is_a_change(self):
        self.w.our_job(9901, status="blocked")
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9901")
        self.w.eric_reply(9901, "failed", head=head)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(9901)
        self.assertEqual((row["status"], row["decidedBy"]), ("mismatch", "outcome"))
        self.assertEqual(row["eric"]["outcome"], "changed")

    def test_f9_equal_no_change_with_contradictory_tests_mismatch(self):
        self.w.our_job(9902, status="no-change", tests=("passed",))
        self.w.eric_reply(9902, "complete", tests=("failed",))
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(9902)
        self.assertEqual((row["status"], row["decidedBy"]), ("mismatch", "tests"))

    def test_f10_symlinked_result_dir_is_never_read(self):
        outside = self.w.root / "outside"
        outside.mkdir()
        (outside / "note.md").write_text("OUTSIDESECRET")
        job = self.w.our_job(9951, status="no-change")
        for f in (job / "result").iterdir():
            f.unlink()
        (job / "result").rmdir()
        (job / "result").symlink_to(outside)
        _, _, err = self.w.run("run", "--no-judge", discoverSince="2026-12-01")
        self.assertIn('"job-skipped"', err)
        self.assertEqual(self.w.report()["pairs"], [])
        for path in (
            self.w.state / "shadow.sqlite3",
            self.w.reports / "shadow-report.json",
        ):
            self.assertNotIn(b"OUTSIDESECRET", path.read_bytes())

    def test_f10_symlinked_jobs_dir_is_not_followed(self):
        self.w.our_job(9952, status="no-change")
        real = self.w.root / "real-jobs"
        self.w.jobs.rename(real)
        self.w.jobs.symlink_to(real)
        code, _, err = self.w.run("run", "--no-judge")
        self.assertEqual(code, 1)
        self.assertIn('"jobs-unavailable"', err)
        self.assertEqual(self.w.report()["pairs"], [])

    def test_f11_truncated_judge_input_cannot_be_judged_same(self):
        self.w.our_job(9961, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-9961"
        )
        self.w.eric_reply(9961, "complete", head=head)
        self.assertEqual(self.w.run("run", judge={"maxPromptBytes": 300})[0], 0)
        row = self.pair(9961)
        self.assertEqual(self.w.judge_calls(), 1)
        self.assertEqual((row["status"], row["final"]), ("undecided", True))
        self.assertIn(
            "judge: same, refused because its input was incomplete", row["reasons"]
        )

    def test_f12_fifo_request_does_not_block(self):
        job = self.w.our_job(9971, status=None)
        (job / "request.json").unlink()
        os.mkfifo(job / "request.json")
        self.w.routes[
            f"/api/v4/projects/{PID}/issues/5/notes?order_by=created_at&sort=asc"
        ] = []
        code, _, err = self.w.run(
            "run", "--no-judge"
        )  # would hang in open() without O_NONBLOCK
        self.assertEqual(code, 0, err)
        self.assertIn('"job-skipped"', err)

    def test_f12_oversized_bundle_and_diff_are_incomplete(self):
        self.w.our_job(9972, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9972")
        self.w.eric_reply(9972, "complete", head=head)
        self.assertEqual(self.w.run("run", "--no-judge", maxBundleBytes=16)[0], 0)
        ours = self.pair(9972)["ours"]["repos"]["grp/docs"]
        self.assertFalse(ours["complete"])
        self.assertEqual(self.pair(9972)["status"], "undecided")
        self.assertEqual(self.w.run("run", "--no-judge", maxDiffBytes=16)[0], 0)
        row = self.pair(9972)
        self.assertFalse(row["ours"]["repos"]["grp/docs"]["complete"])
        self.assertFalse(row["eric"]["repos"]["grp/docs"]["complete"])
        self.assertEqual(row["status"], "undecided")

    def test_f13_settled_thread_still_surfaces_new_eric_only_requests(self):
        self.w.our_job(9981, status="no-change")
        self.w.eric_reply(9981, "complete")
        self.assertEqual(self.w.run("run")[0], 0)
        self.assertEqual(self.pair(9981)["status"], "match")
        self.w.eric_reply(9982, "complete", at="2026-12-02T11:00:00Z")
        self.assertEqual(self.w.run("run")[0], 0)
        self.assertEqual(self.pair(9982)["status"], "eric-only")
        transport = self.w.transport()
        self.assertEqual(self.w.run("run", transport=transport)[0], 0)
        self.assertEqual(len(transport.requests), 1)  # nothing new: one probe

    def test_f14_budget_rotates_across_threads(self):
        self.w.our_job(9991, iid=5, status="no-change")
        self.w.eric_reply(9991, "complete", iid=5)
        self.w.our_job(9992, iid=6, status="no-change")
        self.w.eric_reply(9992, "complete", iid=6)
        self.w.run("run", maxRequests=1)
        first = {p["noteId"]: p["status"] for p in self.w.report()["pairs"]}
        self.assertEqual(sorted(first.values()), ["match", "ours-only"])
        self.w.run("run", maxRequests=1)
        got = {p["noteId"]: p["status"] for p in self.w.report()["pairs"]}
        self.assertEqual(got, {9991: "match", 9992: "match"})

    def test_f14_multi_page_thread_resumes(self):
        self.w.our_job(9993, status="no-change")
        for i in range(4):
            self.w.add_note(
                "issue", 5, f"chatter {i}", 12345, f"2026-12-01T09:0{i}:00Z"
            )
        self.w.eric_reply(9993, "complete")  # page 3 of 3 (page size 2)
        for _ in range(2):
            _, _, err = self.w.run("run", maxRequests=1)
            self.assertIn('"budget-reached"', err)
            self.assertEqual(self.pair(9993)["status"], "ours-only")
        self.w.run("run", maxRequests=1)
        self.assertEqual(self.pair(9993)["status"], "match")

    def test_f15_policy_change_recompares_and_rejudges(self):
        self.w.our_job(9995, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-9995"
        )
        self.w.eric_reply(9995, "complete", head=head)
        self.w.run("run")
        self.assertEqual(self.w.judge_calls(), 1)
        self.w.run("run")
        self.assertEqual(self.w.judge_calls(), 1)
        self.w.run("run", thresholds={"fileJaccardMismatchBelow": 0.4})
        self.assertEqual(self.w.judge_calls(), 2)
        self.w.run(
            "run",
            thresholds={"fileJaccardMismatchBelow": 0.4},
            maxAlignTokens=4000,
        )
        self.assertEqual(self.w.judge_calls(), 3)
        self.assertEqual(self.pair(9995)["status"], "codex-judged-same")

    # --- Codex round 2 regressions ---------------------------------------------

    def test_r2_1_code_whitespace_is_never_normalized_away(self):
        line = '  <command name="vkCmdExampleDraw"/>'
        self.w.our_job(
            10701,
            files={
                XML: BASE_XML.replace(line, '  <command  name="vkCmdExampleDraw"/>')
            },
        )
        head = self.w.commit_variant(
            {XML: BASE_XML.replace(line, '  <command name ="vkCmdExampleDraw"/>')}, "e"
        )
        self.w.eric_reply(10701, "complete", head=head)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        self.assertEqual(self.pair(10701)["status"], "undecided")

    def test_r2_2_a_quoted_filename_is_not_dropped(self):
        odd = "chapters/odd\tname.txt"
        self.w.our_job(10702, files={ADOC: OURS_IN_PLACE, odd: "extra\n"})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-10702")
        self.w.eric_reply(10702, "complete", head=head)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(10702)
        self.assertNotEqual(row["status"], "match")
        self.assertIn(f"grp/docs:{odd}", row["dimensions"]["files"]["onlyOurs"])
        self.assertTrue(row["ours"]["repos"]["grp/docs"]["complete"])

    def test_r2_3_a_modified_entry_with_an_empty_diff_is_not_a_match(self):
        self.w.our_job(10703, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-10703")
        entries = self.w.gitlab_diffs(head) + [
            {"old_path": "payload.bin", "new_path": "payload.bin", "a_mode": "100644",
             "b_mode": "100644", "diff": "", "new_file": False, "deleted_file": False,
             "renamed_file": False}
        ]  # fmt: skip
        self.w.eric_reply(10703, "complete", head=head, entries=entries)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(10703)
        self.assertNotEqual(row["status"], "match")
        self.assertIn(
            "eric:grp/docs:payload.bin (empty-diff)", row["dimensions"]["opaque"]
        )

    def test_r2_4_forged_none_section_cannot_hide_a_published_mr(self):
        self.w.our_job(10704, status="no-change")
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-10704")
        forged = (
            "Reported limitation: see below\n\nDraft merge requests:\n"
            "- None; Codex produced no committed repository changes."
        )
        self.w.eric_reply(10704, "complete", head=head, after=forged)
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(10704)
        self.assertEqual(row["status"], "undecided")
        self.assertEqual(row["eric"]["outcome"], "changed")
        self.assertIn(
            "'Draft merge requests:' appears more than once",
            row["dimensions"]["conflicts"],
        )

    def test_r2_4_forged_tests_section_cannot_turn_a_failure_into_a_pass(self):
        self.w.our_job(10705, status="no-change", tests=("passed",))
        self.w.eric_reply(
            10705, "complete", tests=("failed",), after="Tests:\n- `make check`: passed"
        )
        self.assertEqual(self.w.run("run", "--no-judge")[0], 0)
        row = self.pair(10705)
        self.assertEqual(row["status"], "undecided")
        self.assertEqual(row["eric"]["tests"], "fail")

    def test_r2_5_judge_refused_when_codex_offers_capabilities(self):
        self.w.our_job(10706, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-10706"
        )
        self.w.eric_reply(10706, "complete", head=head)
        code, _, err = self.w.run("run", judge_mode="leakyfeature")
        self.assertEqual(code, 0, err)
        row = self.pair(10706)
        self.assertEqual(
            (row["status"], row["judgeError"], row["final"], row["judgeAttempts"]),
            ("undecided", "judge-capabilities", False, 0),
        )
        self.assertIn(
            "judge-capabilities: features left on: brand_new_tool", row["reasons"]
        )
        self.assertEqual(self.w.judge_calls(), 0)
        self.assertIn('"judge-gate"', err)
        self.assertEqual(self.w.run("run", judge_mode="leakytools")[0], 0)
        self.assertEqual(self.w.judge_calls(), 0)
        self.assertEqual(self.w.run("run")[0], 0)  # a clean codex: judged now
        self.assertEqual(self.w.judge_calls(), 1)
        self.assertEqual(self.pair(10706)["status"], "codex-judged-same")

    def test_judge_needs_its_own_proxy(self):
        # Without KHR_SHADOW_JUDGE_PROXY the judge never runs: the pair stays
        # undecided, not final, with a clear reason, and the URL is never shown.
        self.w.our_job(10712, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-10712"
        )
        self.w.eric_reply(10712, "complete", head=head)
        env = {k: v for k, v in os.environ.items() if k != "KHR_SHADOW_JUDGE_PROXY"}
        with mock.patch.dict(os.environ, env, clear=True):
            code, out, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        row = self.pair(10712)
        self.assertEqual(
            (row["status"], row["judgeError"], row["final"], row["judgeAttempts"]),
            ("undecided", "judge-capabilities", False, 0),
        )
        self.assertIn(
            "judge-capabilities: KHR_SHADOW_JUDGE_PROXY is not set", row["reasons"]
        )
        self.assertEqual(self.w.judge_calls(), 0)
        self.assertEqual(self.w.run("run")[0], 0)  # with the proxy: judged now
        self.assertEqual(self.w.judge_calls(), 1)
        self.assertNotIn(helpers.TEST_JUDGE_PROXY, out + err)

    def container_cfg(self) -> dict:
        ca = self.w.root / "gateway-ca.pem"
        ca.write_text("invented CA\n")
        return {
            "image": "agent-image.invalid/agent:test",
            "network": "khr-gateway-net",
            "proxyEnv": "KHR_SHADOW_JUDGE_CONTAINER_PROXY",
            "caFile": str(ca),
        }

    def test_judge_needs_exactly_one_mode(self):
        # judge.codex and judge.container together, or neither: the judge never
        # runs and the pair stays open with the reason.
        self.w.our_job(10713, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-10713"
        )
        self.w.eric_reply(10713, "complete", head=head)
        for judge_cfg, word in (
            ({"container": self.container_cfg()}, "both"),
            ({"codex": None}, "neither"),
        ):
            code, _, err = self.w.run("run", judge=judge_cfg)
            self.assertEqual(code, 0, err)
            row = self.pair(10713)
            self.assertEqual(
                (row["status"], row["judgeError"], row["final"], row["judgeAttempts"]),
                ("undecided", "judge-capabilities", False, 0),
            )
            self.assertTrue(
                any(
                    r.startswith("judge-capabilities: ") and word in r
                    for r in row["reasons"]
                ),
                row["reasons"],
            )
        self.assertEqual(self.w.judge_calls(), 0)
        # A disabled judge needs neither.
        code, _, err = self.w.run("run", judge={"codex": None, "enabled": False})
        self.assertEqual(code, 0, err)

    def test_judge_in_a_container(self):
        import judge as judge_mod

        self.w.our_job(10714, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-10714"
        )
        self.w.eric_reply(10714, "complete", head=head)
        docker, record = helpers.fake_docker(self.w.root, "different")
        real = judge_mod.Container.from_config

        def with_fake_docker(raw):
            spec = real(raw)
            return judge_mod.Container(
                spec.image, spec.network, spec.proxy_env, spec.ca_file, str(docker)
            )

        env = {**os.environ, "KHR_SHADOW_JUDGE_CONTAINER_PROXY": "http://gw.invalid:4"}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(
                judge_mod.Container, "from_config", side_effect=with_fake_docker
            ),
        ):
            code, out, err = self.w.run(
                "run", judge={"codex": None, "container": self.container_cfg()}
            )
        self.assertEqual(code, 0, err)
        row = self.pair(10714)
        self.assertEqual(
            (row["status"], row["verdictSource"]), ("codex-judged-different", "codex")
        )
        self.assertEqual(self.w.judge_calls(), 0)  # the host codex never ran
        self.assertEqual(len(list(record.glob("run-*.json"))), 3)  # 2 probes, 1 exec
        self.assertNotIn("gw.invalid", out + err)

    def test_r2_6_compare_uses_straight_true(self):
        self.w.our_job(10707, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, "eric-10707")
        self.w.eric_reply(10707, "complete", head=head)
        transport = self.w.transport()
        self.assertEqual(self.w.run("run", transport=transport)[0], 0)
        compares = [u for u in transport.requests if "/repository/compare" in u]
        self.assertEqual(len(compares), 1)
        self.assertIn("straight=true", compares[0])
        self.assertNotIn("straight=false", compares[0])
        self.assertEqual(self.pair(10707)["status"], "match")

    def test_r2_7_an_edited_reply_linking_another_mr_reads_again(self):
        self.w.our_job(10708, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, "eric-10708")
        key = self.w.eric_reply(10708, "complete", head=head)  # MR !7, the same change
        self.assertEqual(self.w.run("run")[0], 0)
        self.assertEqual(self.pair(10708)["status"], "match")
        other = self.w.commit_variant(
            {XML: xml_with("vkCmdOtherExample")}, "eric-other"
        )
        self.w.mr_routes(99, key, other, self.w.base)
        note = next(
            n for n in self.w.notes[("issue", 5)] if "merge_requests/7)" in n["body"]
        )
        note["body"] = note["body"].replace("merge_requests/7)", "merge_requests/99)")
        self.w.add_note("issue", 5, "unrelated chatter", 12345, "2026-12-02T09:00:00Z")
        transport = self.w.transport()
        self.assertEqual(self.w.run("run", "--no-judge", transport=transport)[0], 0)
        self.assertTrue(any("/merge_requests/99" in u for u in transport.requests))
        row = self.pair(10708)
        self.assertNotEqual(row["status"], "match")
        self.assertEqual([m["iid"] for m in row["eric"]["mrs"]], [99])

    def test_r2_8_mr_fetching_resumes_and_both_threads_finish(self):
        self.w.our_job(10709, iid=5, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, "eric-10709")
        self.w.eric_reply(10709, "complete", iid=5, head=head)
        self.w.our_job(10710, iid=6, status="no-change")
        self.w.eric_reply(10710, "complete", iid=6)
        seen: list[str] = []
        for _ in range(8):
            transport = self.w.transport()
            self.w.run("run", "--no-judge", maxRequests=1, transport=transport)
            seen += transport.requests
            got = {p["noteId"]: p["status"] for p in self.w.report()["pairs"]}
            if got == {10709: "match", 10710: "match"}:
                break
        self.assertEqual(got, {10709: "match", 10710: "match"})
        fetches = [u for u in seen if "/merge_requests/" in u and "/notes" not in u]
        self.assertEqual(
            len(fetches), len(set(fetches))
        )  # no MR request is ever repeated

    def test_r2_8_discovery_pages_resume_and_do_not_starve_threads(self):
        self.w.our_job(10711, status="no-change")
        self.w.eric_reply(10711, "complete")
        events = [
            {"project_id": PID, "target_id": 70000 + i,
             "note": {"id": 70000 + i, "noteable_type": "Issue", "noteable_iid": 40 + i,
                      "body": f"x\n\n<!-- khrbot:complete:dep1:p{PID}:issue-note:{80000 + i} -->"}}
            for i in range(5)
        ]  # fmt: skip
        path = f"/api/v4/users/{helpers.SOURCE_USER}/events?action=commented&after=2026-12-01&sort=asc"
        self.w.routes[path] = events
        for i in range(5):
            self.w.routes[
                f"/api/v4/projects/{PID}/issues/{40 + i}/notes?order_by=created_at&sort=asc"
            ] = []
        for _ in range(4):
            self.w.run("run", "--no-judge", maxRequests=1, discoverSince="2026-12-01")
            if self.w.report()["pairs"] and self.pair(10711)["status"] == "match":
                break
        self.assertEqual(self.pair(10711)["status"], "match")
        from shadow_state import Store

        store = Store(self.w.state)
        try:
            self.assertGreaterEqual(json.loads(store.get_meta("discover"))["page"], 2)
        finally:
            store.close()

    def test_r2_9_policy_covers_every_script_and_a_version(self):
        import shutil
        import tempfile

        import shadow

        cfg = shadow.load_config(self.w.config(), root=self.w.root / "checkout")
        first = shadow.policy_digest(cfg)
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "scripts"
            shutil.copytree(shadow.SCRIPTS, copy)
            with mock.patch.object(shadow, "SCRIPTS", copy):
                self.assertEqual(shadow.policy_digest(cfg), first)
                with open(copy / "shadow.py", "a") as fh:
                    fh.write("\n# a coordinator change\n")
                second = shadow.policy_digest(cfg)
        self.assertNotEqual(second, first)
        with mock.patch.object(shadow, "POLICY_VERSION", shadow.POLICY_VERSION + 1):
            self.assertNotEqual(shadow.policy_digest(cfg), first)

    # --- Codex round 3 regressions ---------------------------------------------

    def test_r3_2_undecodable_patch_bytes_never_match(self):
        job = self.w.our_job(10802, files={XML: xml_with("vkCmdExampleTwo")})
        (job / "result" / "docs.bundle").unlink()
        outcome = json.loads((job / "outcome.json").read_text())
        outcome["repositories"][0]["commits"] = ["c1"]
        (job / "outcome.json").write_text(json.dumps(outcome))
        body = (
            b"diff --git a/xml/registry.xml b/xml/registry.xml\n"
            b"--- a/xml/registry.xml\n+++ b/xml/registry.xml\n"
            b'@@ -1,3 +1,3 @@\n <registry>\n-  <command name="vkCmdExampleDraw"/>\n'
            b'+  <command name="\xff"/>\n </registry>\n'
        )
        (job / "result" / "docs.patch").write_bytes(
            b"From x\nSubject: y\n---\n\n" + body
        )
        entry = {
            "old_path": XML, "new_path": XML, "a_mode": "100644", "b_mode": "100644",
            "new_file": False, "deleted_file": False, "renamed_file": False,
            "diff": body.decode("utf-8", "replace").split("+++ b/xml/registry.xml\n")[1],
        }  # fmt: skip
        head = self.w.commit_variant({XML: xml_with("vkCmdExampleTwo")}, "eric-10802")
        self.w.eric_reply(10802, "complete", head=head, entries=[entry])
        self.w.run("run", "--no-judge")
        row = self.pair(10802)
        self.assertEqual(row["status"], "undecided")
        self.assertEqual(row["ours"]["repos"]["grp/docs"]["source"], "patch")
        self.assertIn(f"ours:grp/docs:{XML} (undecodable)", row["reasons"][1])
        self.assertIn(f"eric:grp/docs:{XML} (control-char)", row["reasons"][1])
        self.assertIn("unverified: fallback patch", row["reasons"][0])  # round 8

    def test_r3_4_multiline_failed_test_is_ambiguous(self):
        self.w.our_job(10804, status="no-change")
        key = f"dep1:p{PID}:issue-note:10804"
        body = (
            "khrbot job `j` completed.\n\nDraft merge requests:\n"
            "- None; Codex produced no committed repository changes.\n\n"
            "Tests:\n- `make\ncheck`: failed\n\n"
            f"<!-- khrbot:complete:{key} -->"
        )
        self.w.add_note("issue", 5, body, helpers.SOURCE_USER, "2026-12-01T11:00:00Z")
        self.w.run("run", "--no-judge")
        row = self.pair(10804)
        self.assertEqual(row["status"], "undecided")
        self.assertIn("conflicts", row["dimensions"])

    def _store(self):
        from shadow_state import Store

        return Store(self.w.state)

    def test_r3_5_progress_is_bound_to_the_source_identity(self):
        self.w.our_job(10805, status="no-change")
        self.w.eric_reply(10805, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(10805)["status"], "match")
        # Leave a half-done read of account 900's notes, as a stopped run would.
        notes = [
            {"id": n["id"], "authorId": helpers.SOURCE_USER, "created_at": n["created_at"],
             "body": n["body"]}
            for n in self.w.notes[("issue", 5)]
        ]  # fmt: skip
        store = self._store()
        try:
            import shadow

            cfg = shadow.load_config(self.w.config(), root=self.w.root / "checkout")
            ident = shadow.Collector(
                cfg, store, type("G", (), {"host": HOST})(), None, False
            ).identity((PID, "issue", 5))
            store.set_thread(
                (PID, "issue", 5),
                {**shadow._fresh_progress(ident), "phase": "diffs", "notes": notes},
            )
        finally:
            store.close()
        other = {"username": "someone-else", "userId": 901}
        transport = self.w.transport()
        self.w.run("run", "--no-judge", sourceAccount=other, transport=transport)
        self.assertTrue(any("/notes" in u for u in transport.requests))  # read again
        self.assertNotEqual(self.pair(10805)["status"], "match")
        self.assertIsNone(self.pair(10805)["eric"])

    def test_r3_5_resumed_notes_recheck_their_author_and_refresh_starts_over(self):
        self.w.our_job(10806, status="no-change")
        self.w.eric_reply(10806, "complete")
        import shadow

        store = self._store()
        try:
            cfg = shadow.load_config(self.w.config(), root=self.w.root / "checkout")
            ident = shadow.Collector(
                cfg, store, type("G", (), {"host": HOST})(), None, False
            ).identity((PID, "issue", 5))
            forged = [
                {"id": n["id"], "authorId": 4242, "created_at": n["created_at"],
                 "body": n["body"]}
                for n in self.w.notes[("issue", 5)]
            ]  # fmt: skip
            store.add_threads({(PID, "issue", 5)})
            store.set_thread(
                (PID, "issue", 5),
                {**shadow._fresh_progress(ident), "phase": "diffs", "notes": forged},
            )
        finally:
            store.close()
        transport = self.w.transport()
        self.w.run("run", "--no-judge", transport=transport)
        self.assertEqual(transport.requests, [])  # resumed, nothing fetched ...
        self.assertIsNone(self.pair(10806)["eric"])  # ... and the foreign notes dropped
        transport = self.w.transport()
        self.w.run("run", "--no-judge", "--refresh", transport=transport)
        self.assertTrue(any("/notes" in u for u in transport.requests))
        self.assertEqual(self.pair(10806)["status"], "match")

    def test_r3_6_an_edited_settled_reply_is_seen(self):
        self.w.our_job(10807, status="no-change")
        key = self.w.eric_reply(10807, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(10807)["status"], "match")
        head = self.w.commit_variant({XML: xml_with("vkCmdExampleEdit")}, "eric-10807")
        mr = self.w.next_mr
        self.w.next_mr += 1
        self.w.mr_routes(mr, key, head, self.w.base)
        note = self.w.notes[("issue", 5)][0]
        note["body"] = note["body"].replace(
            "- None; Codex produced no committed repository changes.",
            f"- [docs](https://{HOST}/grp/docs/-/merge_requests/{mr}) \u2014 created",
        )
        note["updated_at"] = "2026-12-02T09:00:00Z"
        self.w.run("run", "--no-judge")
        row = self.pair(10807)
        self.assertEqual(row["eric"]["outcome"], "changed")
        self.assertEqual(row["status"], "mismatch")

    def test_r3_7_duplicate_project_path_in_outcome_is_incomplete(self):
        job = self.w.our_job(10808, files={XML: xml_with("vkCmdExampleDup")})
        head = self.w.commit_variant({XML: xml_with("vkCmdExampleDup")}, "eric-10808")
        self.w.eric_reply(10808, "complete", head=head)
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(10808)["status"], "match")
        outcome = json.loads((job / "outcome.json").read_text())
        dup = {**outcome["repositories"][0], "name": "docs-copy"}
        outcome["repositories"] = [dup, outcome["repositories"][0]]
        (job / "outcome.json").write_text(json.dumps(outcome))
        self.w.run("run", "--no-judge")
        row = self.pair(10808)
        self.assertNotEqual(row["status"], "match")
        repo = row["ours"]["repos"]["grp/docs"]
        self.assertFalse(repo["complete"])
        self.assertIn("more than once", repo["reason"])

    # --- Codex round 4 regressions ---------------------------------------------

    def test_r4_3_snapshots_are_bound_to_the_collection_identity(self):
        from helpers import FakeGitLab

        self.w.our_job(10901, status="no-change")
        self.w.eric_reply(10901, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(10901)["status"], "match")
        other = {"username": "someone-else", "userId": 901}
        # The plain compare command alone refuses the old side.
        self.w.run("compare", "--no-judge", sourceAccount=other)
        self.w.run("report", sourceAccount=other)
        row = self.pair(10901)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(row["reasons"][0].startswith("identity-changed: eric"))
        # Recollection fails (every GET refused): the old side must not decide;
        # since round 6 the unreadable thread invalidates it outright.
        code, _, _ = self.w.run(
            "run", "--no-judge", sourceAccount=other, transport=FakeGitLab({})
        )
        self.assertEqual(code, 1)
        row = self.pair(10901)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(row["reasons"][0].startswith("source-side-invalid"))
        # Our side is bound as well: a changed our-side limit, compare only.
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(10901)["status"], "match")
        self.w.run("report", maxBundleBytes=12345)
        self.assertEqual(
            self.pair(10901)["status"], "uncompared"
        )  # never stale "match"
        self.w.run("compare", "--no-judge", maxBundleBytes=12345)
        self.w.run("report", maxBundleBytes=12345)
        row = self.pair(10901)
        self.assertEqual(row["status"], "undecided")
        self.assertIn("ours", row["reasons"][0])
        # Collected again under the current identity, it decides again.
        self.w.run("run", "--no-judge", maxBundleBytes=12345)
        self.assertEqual(self.pair(10901)["status"], "match")

    # --- Codex round 5 regressions ---------------------------------------------

    def test_r5_3_a_refused_or_missing_job_invalidates_its_old_match(self):
        import shutil

        job = self.w.our_job(11001, status="no-change")
        self.w.eric_reply(11001, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(
            (self.pair(11001)["status"], self.pair(11001)["final"]), ("match", True)
        )
        # The job now claims changes, with a note over the 1 MiB read limit.
        outcome = json.loads((job / "outcome.json").read_text())
        outcome["status"] = "complete"
        (job / "outcome.json").write_text(json.dumps(outcome))
        (job / "result" / "note.md").write_bytes(b"x" * (2 << 20))
        _, _, err = self.w.run("run", "--no-judge")
        self.assertIn('"job-skipped"', err)
        row = self.pair(11001)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(row["reasons"][0].startswith("our-side-invalid: job refused"))
        shutil.rmtree(job)
        self.w.run("run", "--no-judge")
        row = self.pair(11001)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertIn("job no longer present", row["reasons"][0])

    def test_r5_4_discovery_restarts_when_the_project_set_changes(self):
        def event(pid: int, iid: int, n: int) -> dict:
            body = f"x\n\n<!-- khrbot:complete:dep1:p{pid}:issue-note:{n} -->"
            return {
                "project_id": pid,
                "target_id": n,
                "note": {
                    "id": n,
                    "noteable_type": "Issue",
                    "noteable_iid": iid,
                    "body": body,
                },
            }

        path = f"/api/v4/users/{helpers.SOURCE_USER}/events?action=commented&after=2026-12-01&sort=asc"
        self.w.routes[path] = [
            event(202, 9, 71001),
            event(101, 40, 71002),
            event(101, 41, 71003),
        ]
        self.w.run("run", "--no-judge", discoverSince="2026-12-01")
        from shadow_state import Store

        def threads():
            store = Store(self.w.state)
            try:
                return set(store.threads())
            finally:
                store.close()

        self.assertNotIn((202, "issue", 9), threads())
        transport = self.w.transport()
        self.w.run(
            "run",
            "--no-judge",
            discoverSince="2026-12-01",
            projects=[PID, 202],
            transport=transport,
        )
        self.assertIn((202, "issue", 9), threads())
        events = [u for u in transport.requests if "/events" in u]
        self.assertIn("page=1", events[0])
        # --refresh restarts discovery from page 1 as well.
        transport = self.w.transport()
        self.w.run(
            "run",
            "--no-judge",
            "--refresh",
            discoverSince="2026-12-01",
            projects=[PID, 202],
            transport=transport,
        )
        self.assertIn("page=1", next(u for u in transport.requests if "/events" in u))

    def test_r5_5_pairs_outside_the_project_list_are_neither_compared_nor_reported(
        self,
    ):
        self.w.our_job(11005, status="no-change")
        self.w.eric_reply(11005, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(11005)["status"], "match")
        _, _, err = self.w.run("compare", "--no-judge", projects=[202])
        self.assertNotIn('"note": 11005', err)
        self.w.run("report", projects=[202])
        self.assertEqual(self.w.report()["pairs"], [])
        self.assertEqual(sum(self.w.report()["counts"].values()), 0)

    # --- pairing ---------------------------------------------------------------

    def test_pairing_statuses(self):
        # eric-only: the source bot finished a request we never saw.
        self.w.eric_reply(8001, "failed")
        # ours-only: we finished, the source bot never replied.
        self.w.our_job(8002, status="no-change")
        # eric-pending: only an ack.
        self.w.our_job(8003, status="no-change")
        self.w.ack(8003)
        # ours-pending: our job has no outcome yet.
        self.w.our_job(8004, status=None)
        self.w.eric_reply(8004, "complete")
        # both no-change: match on outcome alone, no MR read.
        self.w.our_job(8005, status="no-change")
        self.w.eric_reply(8005, "complete")
        # our job changed, the source bot failed: outcome mismatch.
        self.w.our_job(8006, files={ADOC: OURS_IN_PLACE})
        self.w.eric_reply(8006, "failed")
        # A reply for another deployment's project is ignored.
        self.w.add_note(
            "issue",
            5,
            "<!-- khrbot:complete:dep1:p999:issue-note:8007 -->",
            helpers.SOURCE_USER,
            "2026-12-01T12:00:00Z",
        )
        # A marker from another author is ignored.
        self.w.add_note(
            "issue",
            5,
            "<!-- khrbot:failed:dep1:p101:issue-note:8002 -->",
            12345,
            "2026-12-01T12:00:00Z",
        )
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        got = {p["noteId"]: p["status"] for p in self.w.report()["pairs"]}
        self.assertEqual(
            got,
            {
                8001: "eric-only",
                8002: "ours-only",
                8003: "eric-pending",
                8004: "ours-pending",
                8005: "match",
                8006: "mismatch",
            },
        )
        self.assertEqual(self.pair(8006)["decidedBy"], "outcome")

    def test_pending_pair_completes_on_a_later_run(self):
        self.w.our_job(8101, status="no-change")
        self.w.ack(8101)
        self.w.run("run")
        self.assertEqual(self.pair(8101)["status"], "eric-pending")
        self.w.eric_reply(8101, "complete")
        self.w.run("run")
        self.assertEqual(self.pair(8101)["status"], "match")

    def test_intake_rejection_pairs_with_source_rejection(self):
        intake = self.w.root / "intake"
        intake.mkdir()
        con = sqlite3.connect(intake / "intake.sqlite3")
        con.execute(
            "CREATE TABLE requests (project_id INTEGER, note_id INTEGER, noteable_type TEXT, "
            "noteable_iid INTEGER, status TEXT, reason TEXT)"
        )
        con.execute(
            "INSERT INTO requests VALUES (?, 8201, 'Issue', 5, 'rejected', 'unauthorized')",
            (PID,),
        )
        con.execute(
            "INSERT INTO requests VALUES (?, 8202, 'Issue', 5, 'handover-done', NULL)",
            (PID,),
        )
        con.commit()
        con.close()
        self.w.eric_reply(8201, "rejected")
        self.assertEqual(self.w.run("run", intakeStateDir=str(intake))[0], 0)
        self.assertEqual(self.pair(8201)["status"], "match")
        self.assertNotIn(8202, {p["noteId"] for p in self.w.report()["pairs"]})

    # --- safety ----------------------------------------------------------------

    def test_only_get_requests_reach_the_network_layer(self):
        """The real urllib transport, with the opener faked: every Request is a GET to the host."""
        from khrread import urllib_transport

        self.w.our_job(9101, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9101")
        self.w.eric_reply(9101, "complete", head=head)
        fake = helpers.FakeGitLab(self.w.routes)
        seen = []

        class Response:
            def __init__(self, body, headers):
                self.body, self.headers = json.dumps(body).encode(), headers

            def read(self):
                return self.body

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class Opener:
            def open(self, request, timeout=None):
                seen.append(request)
                return Response(*fake(request.full_url))

        with mock.patch.object(urllib.request, "build_opener", return_value=Opener()):
            transport = urllib_transport()
        code, _, err = self.w.run("run", transport=transport)
        self.assertEqual(code, 0, err)
        self.assertGreater(len(seen), 3)
        for request in seen:
            self.assertEqual(request.get_method(), "GET")
            self.assertIsNone(request.data)
            self.assertNotIn("Authorization", request.headers)
            self.assertNotIn("Private-token", request.headers)
            self.assertTrue(
                request.full_url.startswith(f"https://{helpers.HOST}/api/v4/")
            )

    def test_no_write_verbs_or_raw_network_calls_in_scripts(self):
        scripts = Path(helpers.HERE).parent / "scripts"
        for path in scripts.glob("*.py"):
            text = path.read_text()
            for word in (
                '"POST"',
                '"PUT"',
                '"DELETE"',
                '"PATCH"',
                "urlopen",
                "http.client",
                "socket",
            ):
                self.assertNotIn(word, text, f"{path.name}: {word}")

    def test_log_lines_carry_no_bodies_or_diffs(self):
        self.w.our_job(9201, files={ADOC: add_sentence("The count must: be even.")})
        head = self.w.commit_variant(
            {ADOC: add_sentence("Use an even count.")}, "eric-9201"
        )
        self.w.eric_reply(9201, "complete", head=head)
        self.w.eric_reply(9202, "failed")
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0)
        for needle in (
            SENTINEL,
            "even count",
            "must: be even",
            "vkCmdExampleDraw",
            "Draft merge",
        ):
            self.assertNotIn(needle, err)
        for line in err.splitlines():
            json.loads(line)  # every log line is one JSON object

    def test_gitlab_error_exits_1_and_keeps_going(self):
        self.w.our_job(9301, status="no-change")
        self.w.our_job(9302, iid=6, status="no-change")
        self.w.eric_reply(9302, "complete", mr_kind="issue", iid=6)
        code, _, err = self.w.run("run")  # thread of issue 5 has no notes route -> 404
        self.assertEqual(code, 1)
        self.assertIn('"thread-error"', err)
        got = {p["noteId"]: p["status"] for p in self.w.report()["pairs"]}
        self.assertEqual(got, {9301: "ours-only", 9302: "match"})

    def test_symlinked_job_file_is_skipped(self):
        job = self.w.our_job(9401, status="no-change")
        secret = self.w.root / "secret.json"
        secret.write_text(
            json.dumps({"project_id": PID, "kind": "issue", "iid": 5, "note_id": 9401})
        )
        (job / "request.json").unlink()
        (job / "request.json").symlink_to(secret)
        self.w.routes[
            f"/api/v4/projects/{PID}/issues/5/notes?order_by=created_at&sort=asc"
        ] = []
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        self.assertIn('"job-skipped"', err)
        self.assertEqual(self.w.report()["pairs"], [])

    def test_config_refusals(self):
        checkout = self.w.root / "checkout"
        checkout.mkdir()
        code, _, err = self.w.run("status", stateDir=str(checkout / "state"))
        self.assertEqual(code, 2)
        self.assertIn("outside the repository checkout", err)
        self.assertEqual(self.w.run("status", bogus=1)[0], 2)
        self.assertEqual(self.w.run("status", thresholds={"contentMatch": 2})[0], 2)

    def test_lock_refuses_second_writer(self):
        from shadow_state import StateError, Store

        held = Store(self.w.state)
        try:
            with self.assertRaises(StateError):
                Store(self.w.state)
            self.assertEqual(self.w.run("compare")[0], 2)
            self.assertEqual(
                self.w.run("status")[0], 0
            )  # read-only commands still work
        finally:
            held.close()

    # --- Codex round 6 regressions ---------------------------------------------

    def test_r6_1_proseextensions_is_refused(self):
        code, _, err = self.w.run("status", proseExtensions=[".adoc"])
        self.assertEqual(code, 2)
        self.assertIn("proseExtensions was removed", err)

    def test_r6_2_a_malformed_mr_url_in_a_newer_reply_is_a_conflict(self):
        self.w.our_job(11201, status="no-change")
        self.w.eric_reply(11201, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(
            (self.pair(11201)["status"], self.pair(11201)["final"]), ("match", True)
        )
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, "eric-11201")
        self.w.eric_reply(
            11201,
            "complete",
            head=head,
            summary="See https://[broken/merge_requests/7",
            at="2026-12-01T12:00:00Z",
        )
        for args in (("run", "--no-judge"), ("run", "--refresh", "--no-judge")):
            code, _, err = self.w.run(*args)
            self.assertEqual(code, 0, err)
            self.assertNotIn("thread-error", err)
            row = self.pair(11201)
            self.assertEqual((row["status"], row["final"]), ("undecided", False))
            self.assertIn("an MR link we cannot inspect", " ".join(row["reasons"]))
            self.assertEqual(
                len(row["eric"]["replyNoteIds"]), 2
            )  # the new reply counts

    def test_r6_2_an_unreadable_thread_invalidates_its_stored_source_side(self):
        self.w.our_job(11202, status="no-change")
        self.w.eric_reply(11202, "complete")
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(11202)["status"], "match")
        routes = {k: v for k, v in self.w.routes.items() if "/notes" not in k}
        code, _, err = self.w.run(
            "run", "--no-judge", transport=helpers.FakeGitLab(routes)
        )
        self.assertEqual(code, 1)
        self.assertIn("thread-error", err)
        row = self.pair(11202)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(row["reasons"][0].startswith("source-side-invalid"))
        # Readable again: it decides again.
        self.w.run("run", "--no-judge")
        self.assertEqual(self.pair(11202)["status"], "match")

    def test_r6_4_a_budget_limited_refresh_resumes_instead_of_restarting(self):
        events = [
            {
                "project_id": PID,
                "target_id": 71000 + i,
                "note": {
                    "id": 71000 + i,
                    "noteable_type": "Issue",
                    "noteable_iid": 60 + i,
                    "body": f"x\n\n<!-- khrbot:complete:dep1:p{PID}:issue-note:{81000 + i} -->",
                },
            }
            for i in range(4)
        ]  # fmt: skip; two pages of two events
        path = f"/api/v4/users/{helpers.SOURCE_USER}/events?action=commented&after=2026-12-01&sort=asc"
        self.w.routes[path] = events
        for i in range(4):
            self.w.routes[
                f"/api/v4/projects/{PID}/issues/{60 + i}/notes?order_by=created_at&sort=asc"
            ] = []

        def pages(n: int, budget: int = 1) -> list[str]:
            gl = helpers.FakeGitLab(self.w.routes)
            for _ in range(n):
                self.w.run("run", "--refresh", "--no-judge", maxRequests=budget,
                           discoverSince="2026-12-01", transport=gl)  # fmt: skip
            return [
                dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query)).get("page")
                for u in gl.requests
                if "/events" in u
            ]

        # Codex r6: three refresh runs used to request page 1 every time.
        self.assertEqual(pages(2), ["1", "2"])
        # That traversal completed: a new refresh starts again at page 1.
        self.assertEqual(pages(1, budget=100), ["1", "2"])

    # --- Codex round 7 regressions ---------------------------------------------

    def test_r7_2_a_budget_stop_after_a_newer_reply_leaves_no_final_verdict(self):
        self.w.our_job(11301, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, "eric-11301")
        self.w.eric_reply(11301, "complete", head=head)
        self.w.run("run", "--no-judge")
        self.assertEqual(
            (self.pair(11301)["status"], self.pair(11301)["final"]), ("match", True)
        )
        other = OURS_IN_PLACE.replace("greater than one", "greater than DIFFERENT")
        head2 = self.w.commit_variant({ADOC: other}, "eric-11301-b")
        self.w.eric_reply(11301, "complete", head=head2, at="2026-12-01T12:00:00Z")
        # One request: the notes page is read, the new MR fetch hits the budget.
        self.w.run("run", "--refresh", "--no-judge", maxRequests=1)
        row = self.pair(11301)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(row["reasons"][0].startswith("source-side-invalid"))
        self.assertEqual(len(row["eric"]["replyNoteIds"]), 2)
        # With budget, collection resumes and the new evidence decides.
        self.w.run("run", "--refresh", "--no-judge")
        row = self.pair(11301)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(any("edits differ" in r for r in row["reasons"]))

    # --- Codex round 8 regressions ---------------------------------------------

    def one_page(self):
        return helpers.FakeGitLab(self.w.routes, page_size=100)

    def settle_changed(self, note: int) -> None:
        self.w.our_job(note, files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, f"eric-{note}")
        self.w.eric_reply(note, "complete", head=head)

    def test_r8_1_an_edited_test_line_invalidates_before_any_fetch(self):
        self.settle_changed(11401)
        self.w.run("run", "--no-judge")
        self.assertEqual(
            (self.pair(11401)["status"], self.pair(11401)["final"]), ("match", True)
        )
        (note,) = [n for n in self.w.notes[("issue", 5)] if "11401" in n["body"]]
        note["body"] = note["body"].replace(
            "`make check`: passed", "`make check`: failed"
        )
        # Same note id, time and MR link; one request: notes read, MR fetch stops.
        self.w.run("run", "--refresh", "--no-judge", maxRequests=1,
                   transport=self.one_page())  # fmt: skip
        row = self.pair(11401)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertTrue(row["reasons"][0].startswith("source-side-invalid"))
        self.w.run("run", "--refresh", "--no-judge")
        row = self.pair(11401)
        self.assertEqual((row["status"], row["decidedBy"]), ("mismatch", "tests"))

    def test_r8_2_every_pair_of_a_thread_is_invalidated_before_any_fetch(self):
        for note in (11402, 11403):
            self.settle_changed(note)
        self.w.run("run", "--no-judge")
        self.assertEqual(
            [self.pair(n)["status"] for n in (11402, 11403)], ["match", "match"]
        )
        other = OURS_IN_PLACE.replace("greater than one", "greater than DIFFERENT")
        for note in (11402, 11403):
            head = self.w.commit_variant({ADOC: other}, f"eric-{note}-b")
            self.w.eric_reply(note, "complete", head=head, at="2026-12-01T12:00:00Z")
        self.w.run("run", "--refresh", "--no-judge", maxRequests=1,
                   transport=self.one_page())  # fmt: skip
        for note in (11402, 11403):
            row = self.pair(note)
            self.assertEqual((row["status"], row["final"]), ("undecided", False), note)
            self.assertEqual(len(row["eric"]["replyNoteIds"]), 2, note)
        self.w.run("run", "--no-judge")
        for note in (11402, 11403):
            row = self.pair(note)
            self.assertEqual((row["status"], row["final"]), ("undecided", False))
            self.assertTrue(any("edits differ" in r for r in row["reasons"]))

    def test_r8_3_a_truncated_fallback_patch_never_matches(self):
        base = "".join(f"line{i}\n" for i in range(1, 21))
        theirs = base.replace("line1\n", "CHANGED\n", 1)
        ours = theirs.replace("line20\n", "EXTRA\n")
        doc = "chapters/lines.adoc"
        self.w.base = self.w.commit_variant({doc: base}, "lines-base")
        job = self.w.our_job(11404, files={doc: ours})
        (job / "result" / "docs.bundle").unlink()
        outcome = json.loads((job / "outcome.json").read_text())
        outcome["repositories"][0]["commits"] = ["c1"]
        (job / "outcome.json").write_text(json.dumps(outcome))
        # Cut right after the first complete hunk: well formed, but shorter.
        first = (
            f"diff --git a/{doc} b/{doc}\n--- a/{doc}\n+++ b/{doc}\n"
            "@@ -1,4 +1,4 @@\n-line1\n+CHANGED\n line2\n line3\n line4\n"
        )
        (job / "result" / "docs.patch").write_text(
            "From x\nSubject: y\n---\n\n" + first
        )
        head = self.w.commit_variant({doc: theirs}, "eric-11404")
        self.w.eric_reply(11404, "complete", head=head)
        self.w.run("run", "--no-judge")
        row = self.pair(11404)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        self.assertEqual(row["ours"]["repos"]["grp/docs"]["source"], "patch")
        self.assertIn("unverified: fallback patch", row["reasons"][0])
        # The judge may look, but its "same" on unverified input is refused.
        self.w.run("run")
        row = self.pair(11404)
        self.assertEqual(row["status"], "undecided")
        self.assertIn(
            "judge: same, refused because its input was incomplete", row["reasons"]
        )

    # --- final review ----------------------------------------------------------

    def test_final_queued_follow_up_window_with_two_pushes_is_undecided(self):
        """B was acked while A ran: both pushes fall in B's window."""
        note = 11501
        prior = self.w.commit_variant({XML: xml_with("vkCmdEarlierWork")}, "prior")
        helpers.git(self.w.seed, "push", "-q", str(self.w.cache / "docs"), "prior")
        self.w.base = prior
        self.w.our_job(note, iid=12, kind="mr", files={ADOC: OURS_IN_PLACE})
        # A changes two files; B (this request) one, on top of A.
        a_head = self.w.commit_variant(
            {XML: xml_with("vkCmdAWork"), "chapters/a2.adoc": "A text.\n"}, "job-a"
        )
        self.w.base = a_head
        b_head = self.w.commit_variant({ADOC: OURS_IN_PLACE}, "job-b")
        self.w.base = prior
        key = f"dep1:p{PID}:merge-request-discussion-note:12:abc123:{note}"
        self.w.add_note("mr", 12, f"ok\n\n<!-- khrbot:ack:{key} -->",
                        helpers.SOURCE_USER, "2026-12-01T10:00:30Z")  # fmt: skip
        body = (
            "done\n\nDraft merge requests:\n"
            f"- [docs](https://{helpers.HOST}/grp/docs/-/merge_requests/12) — updated\n"
            f"\nTests:\n- `make check`: passed\n\n<!-- khrbot:complete:{key} -->"
        )
        self.w.add_note("mr", 12, body, helpers.SOURCE_USER, "2026-12-01T11:00:00Z")
        versions = [
            {"id": 1, "created_at": "2026-11-30T09:00:00Z", "head_commit_sha": prior,
             "base_commit_sha": "0" * 40},
            {"id": 2, "created_at": "2026-12-01T10:15:00Z", "head_commit_sha": a_head,
             "base_commit_sha": "0" * 40},  # A's push, after B's ack
            {"id": 3, "created_at": "2026-12-01T10:30:00Z", "head_commit_sha": b_head,
             "base_commit_sha": "0" * 40},
        ]  # fmt: skip
        self.w.mr_routes(12, key, b_head, prior, versions=versions)
        self.w.run("run", "--no-judge")
        row = self.pair(note)
        self.assertEqual((row["status"], row["final"]), ("undecided", False))
        repo = row["eric"]["repos"]["grp/docs"]
        self.assertEqual(
            (repo["complete"], repo["reason"]),
            (False, "multiple-versions-during-request"),
        )


if __name__ == "__main__":
    unittest.main()
