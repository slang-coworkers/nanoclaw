"""finish_job.py enforces the khr-ste-writing (ASD-STE100) rules on report prose."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "khr-validation" / "scripts"))

import finish_job
import khrjob
import prepare_job
import report_status
import run_check
from khrjob import JobError
from test_job_lifecycle import ENV, Fixture, report, sh

CHECKER = HERE.parents[1] / "khr-ste-writing" / "scripts" / "ste_check.py"

# One sample per rule the checker enforces. Each must break only its own rule.
LONG_STATEMENT = (
    "The validation layer reports this error when the application records a "
    "command buffer on one queue family and then submits it on a different "
    "queue family later."
)  # 27 words, descriptive (limit 25)
LONG_INSTRUCTION = (
    "Run the focused CTS cases for the new extension on the CPU profile and "
    "then compare the results with the pinned baseline run."
)  # 23 words, imperative (limit 20)
LONG_PARAGRAPH = "Add the enum. Add the flag. Add the bit. Add the VU. Add the test. Add the doc. Add the note."
UNAPPROVED = "The change will ensure that the VUID is unique."
NOUN_CLUSTER = "The Vulkan Memory Model Extension Chapter changes."

GOOD_SUMMARY = (
    "Add VK_EXT_example to the specification.\n\n"
    "The extension adds one structure and one valid-usage statement. "
    "The new VUID is `VUID-VkExampleInfoEXT-flags-01234`."
)
GOOD_REPO_SUMMARY = (
    # Exactly 25 words: the template must not push it over the limit.
    "The appendix and the extension chapter now describe the new structure, "
    "its flags member, its valid usage and the feature bit that enables it."
)


def write_ok_check(jr: Path, wt: Path) -> str:
    rc = run_check.main(
        [
            "--job",
            str(jr),
            "--kind",
            "validation",
            "--name",
            "lint",
            "--repository",
            str(wt),
            "--",
            sys.executable,
            "-c",
            "print('ok')",
        ]
    )
    assert rc == 0
    return json.loads(
        (jr / ".khr-validation/checks.jsonl").read_text().splitlines()[0]
    )["checkId"]


class FinishWritingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.f = Fixture()
        self.check = khrjob.load_ste_checker()

    def tearDown(self) -> None:
        self.f.cleanup()

    def job(self, name: str = "j1") -> tuple[Path, Path]:
        jr = self.f.job(name)
        prepare_job.prepare(jr, self.f.manifest)
        t = json.loads((jr / "targets.json").read_text())["repositories"][0]
        return jr, Path(t["path"])

    def agent_commit(self, wt: Path) -> None:
        (wt / "spec.adoc").write_text("a\nb\n")
        sh(wt, "git", "add", "-A")
        env = dict(ENV)
        env.pop("GIT_AUTHOR_DATE")
        env.pop("GIT_COMMITTER_DATE")
        sh(wt, "git", "commit", "-q", "-m", "Add the enum", env=env)

    def finish_with(self, jr: Path, rep: dict) -> dict:
        (jr / "report.json").write_text(json.dumps(rep))
        return finish_job.finish(jr)

    def assert_clean(self, text: str) -> None:
        self.assertEqual(self.check(text), [], text)

    # --- the vendored checker ----------------------------------------------------

    def test_vendored_checker_self_test_passes(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            spec = khrjob.importlib.util.spec_from_file_location("c", CHECKER)
            mod = khrjob.importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertEqual(mod.main(["--self-test"]), 0)
        self.assertIn("ok", out.getvalue())

    # --- report prose --------------------------------------------------------------

    def test_each_rule_is_refused_and_names_the_field(self) -> None:
        cases = [
            ("summary", {"summary": LONG_STATEMENT}, "sentence has 27 words, max 25"),
            (
                "assumptions[1]",
                {"assumptions": ["The CTS is pinned.", LONG_INSTRUCTION]},
                "sentence has 23 words, max 20",
            ),
            (
                "blockedReason",
                {"blockedReason": LONG_PARAGRAPH},
                "paragraph has 7 sentences, max 6",
            ),
            ("summary", {"summary": UNAPPROVED}, "unapproved word 'ensure': make sure"),
            (
                "assumptions[0]",
                {"assumptions": [NOUN_CLUSTER]},
                "noun cluster 'The Vulkan Memory Model Extension Chapter'",
            ),
        ]
        for i, (field, over, rule) in enumerate(cases):
            with self.subTest(field=field, rule=rule):
                jr, _ = self.job(f"r{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(**over))
                msg = str(ctx.exception)
                self.assertIn("ASD-STE100", msg)
                self.assertIn(f"- {field} line 1: {rule}", msg)
                self.assertIn("rewrite each named field", msg)
                # Refused like a schema error: nothing is written.
                self.assertFalse((jr / "outcome.json").exists())
                self.assertFalse((jr / "result").exists())

    def test_repository_summary_is_checked(self) -> None:
        jr, wt = self.job()
        self.agent_commit(wt)
        rep = report(
            repositories=[{"path": str(wt), "summary": "Fix it.\n\n" + UNAPPROVED}]
        )
        with self.assertRaisesRegex(
            JobError, r"repositories\[0\]\.summary line 3: unapproved word 'ensure'"
        ):
            self.finish_with(jr, rep)

    def test_all_findings_are_listed_with_a_count(self) -> None:
        jr, _ = self.job()
        rep = report(summary=UNAPPROVED, assumptions=[UNAPPROVED] * 25)
        with self.assertRaises(JobError) as ctx:
            self.finish_with(jr, rep)
        msg = str(ctx.exception)
        self.assertIn("(26 finding(s))", msg)
        self.assertIn("(+6 more)", msg)

    def test_identifiers_and_code_are_exempt(self) -> None:
        jr, _ = self.job()
        out = self.finish_with(
            jr,
            report(
                summary="No change: `ensureValidUsage()` already covers "
                "`VUID-vkCmdDraw-None-02859`.",
                assumptions=["See https://example.invalid/ensure/prior-to/utilize."],
            ),
        )
        self.assertEqual(out["status"], "no-change")

    def test_compliant_report_finishes_and_rendered_text_passes(self) -> None:
        jr, wt = self.job()
        self.agent_commit(wt)
        cid = write_ok_check(jr, wt)
        out = self.finish_with(
            jr,
            report(
                summary=GOOD_SUMMARY,
                assumptions=[
                    "The extension number is reserved.",
                    "The CTS change follows in a separate job.\nThe VVL change is not needed.",
                ],
                repositories=[{"path": str(wt), "summary": GOOD_REPO_SUMMARY}],
                tests=[
                    {
                        "command": "lint",
                        "result": "passed",
                        "details": "It is imperative that this tool output is not checked.",
                        "checkId": cid,
                        "exitCode": 0,
                        "failureKind": None,
                    }
                ],
            ),
        )
        self.assertEqual(out["status"], "complete")
        self.assertEqual(
            out["draftTitle"], "Draft: Add VK_EXT_example to the specification."
        )
        for name in ("reply.md", "note.md"):
            text = (jr / "result" / name).read_text()
            self.assert_clean(text)
            self.assertIn(GOOD_REPO_SUMMARY[:40], text)

    def test_every_template_section_passes(self) -> None:
        """All fixed text render_reply adds, with long generated values, passes."""
        long_cmd = " ".join(["word"] * 40) + " `tick`"
        repos = [
            {
                "changed": True,
                "projectPath": "grp/Vulkan-ValidationLayers",
                "topicBranch": "khr/job-1/Vulkan-ValidationLayers",
                "commits": [{"sha": "a" * 40}] * 3,
                "reportSummary": GOOD_REPO_SUMMARY + "\n\n" + GOOD_REPO_SUMMARY,
                "problems": [
                    "working tree not clean",
                    "HEAD does not descend from the pinned base",
                    (
                        "commit `aaaaaaaaaaaa` identity `Ann Bea Cyd Dee <a@b>` / "
                        "`Ann Bea Cyd Dee <a@b>` is not the configured identity"
                    ),
                ],
            },
            {"changed": False, "problems": []},
        ]
        tests = [
            {"name": "vvl-unit", "command": "x", "result": "passed", "verified": True},
            {"command": long_cmd, "result": "failed", "verified": False},
        ]
        incidents = [
            "`Vulkan-Docs` changed but is missing from the report",
            "`VK-GL-CTS` is in the report but has no new commits",
            (
                "report path `/w/a b c d e f g h i j k l m n o p q r s t u v w x y z` "
                "is not a job worktree root"
            ),
            f"unverified test (no matching checkId): {finish_job._code(long_cmd)}",
        ]
        rep = report(
            summary=GOOD_SUMMARY,
            assumptions=["The extension number is reserved.\nIt is in the registry."],
            blockedReason=GOOD_REPO_SUMMARY,
        )
        for status in (
            "complete",
            "complete-with-incidents",
            "rejected",
            "blocked",
            "no-change",
        ):
            for publish_form in (False, True):
                text = finish_job.render_reply(
                    {}, rep, repos, tests, status, incidents, publish_form
                )
                with self.subTest(status=status, publish_form=publish_form):
                    self.assert_clean(text)

    def test_rendered_findings_refuse_before_any_write(self) -> None:
        jr, _ = self.job()
        real = finish_job.render_reply

        def noisy(*a, **k):
            return real(*a, **k) + "\nIt is important to note that this is bad.\n"

        with (
            mock.patch.object(finish_job, "render_reply", noisy),
            self.assertRaises(JobError) as ctx,
        ):
            self.finish_with(jr, report())
        self.assertIn(
            "the rendered reply does not follow ASD-STE100", str(ctx.exception)
        )
        self.assertIn("reply.md line", str(ctx.exception))
        self.assertIn("note.md line", str(ctx.exception))
        self.assertFalse((jr / "outcome.json").exists())
        self.assertFalse((jr / "result").exists())

    # --- the khrjob adapter: Markdown cannot hide prose ------------------------------

    def test_markdown_cannot_hide_prose(self) -> None:
        hidden = {
            "heading": "## We leverage the generator",
            "setext heading": "We leverage the generator\n===",
            "quote": "> We leverage the generator.",
            "nested quote": "> > We leverage the generator.",
            "table cell": "| Repo | Change |\n|---|---|\n| docs | We leverage it |",
            "html": "<b>We leverage the generator.</b>",
            "html line": "<div>\nWe leverage the generator.\n</div>",
            "comment": "<!-- We leverage the generator. -->",
            "frontmatter": "---\nWe leverage the generator.\n---",
        }
        for i, (case, text) in enumerate(hidden.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"h{i}")
                with self.assertRaisesRegex(
                    JobError, r"- summary lines? [0-9-]+: unapproved word 'leverage'"
                ):
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))

    def test_tilde_fences_and_multi_backtick_code_are_exempt(self) -> None:
        jr, _ = self.job()
        summary = (
            "Add the enum.\n\n"
            "~~~\nIt is imperative that we leverage this log.\n```\nstill code\n~~~\n\n"
            "````\n~~~\nWe ensure it.\n````\n\n"
            "The ``ensure ` prior to`` macro is unchanged."
        )
        out = self.finish_with(jr, report(summary=summary))
        self.assertEqual(out["status"], "no-change")
        # A tilde fence is closed only by a tilde fence: prose after it is checked.
        jr2, _ = self.job("j2")
        with self.assertRaisesRegex(JobError, "unapproved word 'leverage'"):
            self.finish_with(
                jr2, report(summary="Add it.\n\n~~~\ncode\n~~~\nWe leverage it.")
            )

    def test_wrapped_sentences_are_joined(self) -> None:
        wrapped = (
            "The layer now reports this error when the application records\n"
            "a command buffer on one queue family and then submits it on\n"
            "a different queue family later in the frame."
        )  # one sentence of 30 words over three lines
        jr, wt = self.job()
        with self.assertRaisesRegex(
            JobError, "- summary lines 3-5: sentence has 30 words, max 25"
        ):
            self.finish_with(jr, report(summary="Add the check.\n\n" + wrapped))
        self.agent_commit(wt)
        with self.assertRaisesRegex(
            JobError,
            r"- repositories\[0\]\.summary lines 1-3: sentence has 30 words, max 25",
        ):
            self.finish_with(
                jr, report(repositories=[{"path": str(wt), "summary": wrapped}])
            )
        with self.assertRaisesRegex(
            JobError, r"- assumptions\[0\] lines 1-3: sentence has 30 words"
        ):
            self.finish_with(jr, report(assumptions=[wrapped]))

    def test_title_has_its_own_plain_text_check(self) -> None:
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", "# Utilize <b>it</b>"),
            ["t line 1: unapproved word 'Utilize': use"],
        )
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", "Add `ensureFoo()`"), []
        )

    # --- commit messages -------------------------------------------------------------

    def commit_msg(self, wt: Path, msg: str) -> str:
        (wt / "spec.adoc").write_text(msg)
        sh(wt, "git", "add", "-A")
        env = dict(ENV)
        env.pop("GIT_AUTHOR_DATE")
        env.pop("GIT_COMMITTER_DATE")
        sh(wt, "git", "commit", "-q", "-m", msg, env=env)
        return sh(wt, "git", "rev-parse", "HEAD")

    def test_commit_subject_is_checked(self) -> None:
        jr, wt = self.job()
        sha = self.commit_msg(wt, "Leverage the generator for the VUIDs")
        rep = report(repositories=[{"path": str(wt), "summary": "Add the VUIDs."}])
        with self.assertRaises(JobError) as ctx:
            self.finish_with(jr, rep)
        msg = str(ctx.exception)
        self.assertIn("a new commit message does not follow ASD-STE100", msg)
        self.assertIn(f"- commit {sha[:12]} subject line 1: unapproved word", msg)
        self.assertIn("git commit --amend", msg)
        self.assertFalse((jr / "outcome.json").exists())
        self.assertFalse((jr / "result").exists())

    def test_commit_body_is_checked(self) -> None:
        jr, wt = self.job()
        sha = self.commit_msg(
            wt,
            "Add the VUIDs\n\nThe first paragraph is fine.\n\n"
            "In order to keep them unique,\nthe generator assigns them.",
        )
        rep = report(repositories=[{"path": str(wt), "summary": "Add the VUIDs."}])
        with self.assertRaisesRegex(
            JobError,
            f"- commit {sha[:12]} message lines 5-6: unapproved word 'In order to'",
        ):
            self.finish_with(jr, rep)

    def test_clean_commit_message_is_accepted(self) -> None:
        jr, wt = self.job()
        self.commit_msg(
            wt,
            "Add `VUID-VkExampleInfoEXT-flags-01234`\n\n"
            "The generator assigns the VUID.\n\n"
            "Co-Authored-By: khrbotnv <bot@example.invalid>",
        )
        out = self.finish_with(
            jr, report(repositories=[{"path": str(wt), "summary": "Add the VUID."}])
        )
        self.assertEqual(out["status"], "complete")
        self.assertNotIn("messages", out["repositories"][0])

    # --- the Draft MR title ------------------------------------------------------------

    def test_long_identifiers_never_split_a_code_span(self) -> None:
        ident = "`VK_EXT_an_extension_with_a_very_long_identifier_name`"
        summary = "Add " + ", ".join([ident] * 6) + " to the registry."
        jr, wt = self.job()
        self.agent_commit(wt)
        out = self.finish_with(
            jr,
            report(
                summary=summary,
                repositories=[{"path": str(wt), "summary": "Add it."}],
            ),
        )
        title = out["draftTitle"]
        self.assertLessEqual(len(title), 207)
        self.assertEqual(title.count("`") % 2, 0)
        self.assertTrue(title.endswith("`"))
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", title.removeprefix("Draft: ")),
            [],
        )

    def test_title_cut_falls_back_outside_code(self) -> None:
        self.assertEqual(khrjob.truncate_title("abc def", 5), "abc")
        self.assertEqual(khrjob.truncate_title("`" + "a" * 50 + "` b", 20), "")
        self.assertEqual(
            finish_job.draft_title("`" + "a" * 300 + "`"), "Draft: khr change"
        )

    # --- report_status -------------------------------------------------------------------

    def test_status_is_checked_before_it_is_written(self) -> None:
        jr, _ = self.job()
        status = jr / "agent-status.json"
        self.assertEqual(report_status.main(["--job", str(jr), "Writing the VUIDs"]), 0)
        self.assertEqual(json.loads(status.read_text())["status"], "Writing the VUIDs")
        out = io.StringIO()
        with redirect_stdout(out):
            rc = report_status.main(
                ["--job", str(jr), "Leveraging the robust generator"]
            )
        self.assertEqual(rc, 2)
        self.assertIn("KHR_STATUS_REFUSED", out.getvalue())
        self.assertIn("unapproved word 'robust'", out.getvalue())
        self.assertEqual(json.loads(status.read_text())["status"], "Writing the VUIDs")
        # The clipped text is what is checked: a finding past 64 characters is cut off.
        long = (
            "Writing the VUIDs for the new extension and its feature bits now, ensure"
        )
        self.assertEqual(report_status.main(["--job", str(jr), long]), 0)
        gone = (Path("/nonexistent/ste_check.py"),)
        with mock.patch.object(khrjob, "STE_CHECKER_PATHS", gone), redirect_stdout(out):
            self.assertEqual(report_status.main(["--job", str(jr), "Writing"]), 2)
        self.assertIn("is missing", out.getvalue())

    # --- fail closed ---------------------------------------------------------------

    def test_missing_checker_fails_closed(self) -> None:
        jr, _ = self.job()
        (jr / "report.json").write_text(json.dumps(report()))
        gone = (Path("/nonexistent/ste_check.py"), Path("/also/missing.py"))
        with mock.patch.object(khrjob, "STE_CHECKER_PATHS", gone):
            with self.assertRaisesRegex(JobError, "STE writing checker .* is missing"):
                finish_job.finish(jr)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(finish_job.main(["--job", str(jr)]), 2)
        self.assertIn("KHR_FINISH_FAILED: the STE writing checker", out.getvalue())
        self.assertIn("never skipped", out.getvalue())
        self.assertFalse((jr / "outcome.json").exists())

    def test_checker_without_check_text_fails_closed(self) -> None:
        jr, _ = self.job()
        (jr / "report.json").write_text(json.dumps(report()))
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "ste_check.py"
            fake.write_text("def other(text):\n    return []\n")
            with (
                mock.patch.object(khrjob, "STE_CHECKER_PATHS", (fake,)),
                self.assertRaisesRegex(JobError, "has no check_text"),
            ):
                finish_job.finish(jr)
            fake.write_text("raise SystemExit('broken')\n")
            with (
                mock.patch.object(khrjob, "STE_CHECKER_PATHS", (fake,)),
                self.assertRaisesRegex(JobError, "does not load"),
            ):
                finish_job.finish(jr)


if __name__ == "__main__":
    unittest.main()
