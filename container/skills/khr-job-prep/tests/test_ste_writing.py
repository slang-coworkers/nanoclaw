"""finish_job.py enforces the khr-ste-writing (ASD-STE100) rules on report prose."""

from __future__ import annotations

import io
import json
import re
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
from test_job_lifecycle import ENV, FakeLab, Fixture, report, sh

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
    "Add `VK_EXT_example` to the specification.\n\n"
    "The extension adds one structure and one valid-usage statement. "
    "The new VUID is `VUID-VkExampleInfoEXT-flags-01234`."
)
GOOD_REPO_SUMMARY = (
    # Exactly 25 words: the template must not push it over the limit.
    "The appendix and the extension chapter now describe the new structure, "
    "its flags member, its valid usage and the feature bit that enables it."
)


# Every Codex round-1 and round-2 example: refused as disallowed markup.
DISALLOWED = {
    "heading": "## We leverage the generator",
    "setext heading": "We leverage the generator\n===",
    "rule or frontmatter": "---\nWe leverage the generator.\n---",
    "quote": "> We leverage the generator.",
    "nested quote": "> > We leverage the generator.",
    "table cell": "| Repo | Change |\n|---|---|\n| docs | We leverage it |",
    "html": "<b>We leverage the generator.</b>",
    "html block": "<p>\nWe leverage the generator.\n</p>",
    "comment": "<!-- We leverage the generator. -->",
    "tag in a word": "The macro will en<strong>sure</strong> it.",
    "emphasis in a word": "The macro will **en**sure it.",
    "underscore emphasis": "The _robust_ path.",
    "tilde fence": "~~~\nIt is imperative that we leverage this.\n~~~",
    "backtick fence": "```\nIt is imperative that we leverage this.\n```",
    "fence in a quote": "> ```\n> code\n> ```\nWe leverage it.",
    "escaped backtick": "The \\`ensure\\` macro.",
    "entity backtick": "The &#96;ensure&#96; macro.",
    "entity": "We use &lt;it&gt;.",
    "unmatched backtick": "The `ensure macro.",
    "indented code": "    VkFlags robust;",
    "link": "See [the robust guide](https://example.invalid).",
    "image": "![robust](x.png)",
    "numbered list": "1. We leverage the generator.",
    "quick action": "/label ~robust",
    "identifier outside code": "Add VK_EXT_example.",
}


# Codex round-3 examples: each one passed the round-2 adapter.
ROUND3 = {
    "heading after a list marker": "- # We leverage the robust generator.",
    "quote after a list marker": "- > We leverage the robust generator.",
    "fence after a list marker": "- ```\nWe leverage it.",
    "nested list marker": "- - We leverage the generator.",
    "tab and space indentation": " \t- We leverage the generator.",
    "tab after a list marker": "-\t# We leverage the robust generator.",
    "escaped backtick after a URL": "See https://example.invalid/\\`We leverage it.\\`",
    "inline diff, added": "The change will en{+sure+} it.",
    "inline diff, removed": "The change will en{-sure-} it.",
    "inline diff, brackets": "The change will en[+sure+] it.",
    "inline math": "The value is $`a+b`$ here.",
    "display math": "The value is $$a+b$$ here.",
    "expanding reference": "See group/project#123+ for it.",
    "expanding reference, summary": "See group/project!12+s for it.",
    "expanding reference URL": "See https://gitlab.example/g/p/-/issues/123+ for it.",
}
# Numbers and versions count as one word each: 15 words before padding.
VERSIONED_INSTRUCTION = "Run the CTS cases on Vulkan 1.3.280 and v1.4 at 12.5% load with mask 0x1F"
VERSIONED_STATEMENT = "The CTS cases ran on Vulkan 1.3.280 and v1.4 at 12.5% load with mask 0x1F"


# Codex round-4 examples: each one passed the round-3 adapter.
ROUND4 = {
    "single-dollar math": "The change will $en{su}re$ it.",
    "math over two lines": "The change will $en{su}\nre$ it.",
    "reference with ++": "See #123++ for the issue.",
    "GL- alias": "See GL-123+ for the issue.",
    "milestone reference": "See %123 for the release.",
    "milestone URL": "See https://gitlab.example/g/p/-/milestones/12 for it.",
    "URL ending in +s": "See https://gitlab.example/g/p/-/issues/12+s for it.",
    "81 backticks": "This uses " + "`" * 81 + "the robust path" + "`" * 81 + ".",
    "4 backticks": "This uses ````the robust path```` here.",
    "caret": "The value is 2^3 here.",
    "equals": "The value is a = b here.",
    "ampersand": "The R&D team owns it.",
}
# Codex round-5 examples: each one passed the round-4 adapter.
ROUND5 = {
    "+s before a period": "See https://gitlab.example/g/p/-/issues/12+s.",
    "+ before a parenthesis": "See (https://gitlab.example/g/p/-/issues/12+).",
    "wiki URL": "See https://gitlab.example/g/p/-/wikis/test for it.",
    "issue URL without /-/": "See https://gitlab.example/g/p/issues/12 for it.",
    "merge request URL": "See https://gitlab.example/g/p/-/merge_requests/4 for it.",
    "any /-/ URL": "See https://gitlab.example/g/p/-/jobs/42 for it.",
    "epic URL": "See https://gitlab.example/groups/g/epics/3 for it.",
    "snippet URL": "See https://gitlab.example/snippets/9 for it.",
    "commit URL": "See https://gitlab.example/g/p/commit/abc123 for it.",
    "description list": (
        "Step\n: Run the focused CTS cases for the new extension on the CPU "
        "profile and then compare the results with the pinned baseline run."
    ),
    "description list in an item": "- Step\n- : Run it.",
}

# Codex round-6 examples: each one passed the round-5 adapter.
ROUND6 = {
    "entity after a URL": "See https://example.invalid/&ensure;.",
    "URL without a start boundary": "See xhttps://example.invalid/**robust**/.",
    "trailing underscore after a link": "See https://example.invalid/_robust_ for it.",
    "underscore URL without a start boundary": "See xhttps://example.invalid/a_b for it.",
    "underscore in a URL host": "See https://ex_ample.invalid/a for it.",
    "tilde in a URL": "See https://example.invalid/~robust~ for it.",
    "nested list": "- Add the enum.\n  - Add the flag.",
    "nested list under prose": "Add the enum.\n - Add the flag.",
}

# Codex round-7 examples: each one passed the round-6 adapter.
ROUND7 = {
    "backtick after a URL": "See https://example.invalid/`We leverage the robust generator`.",
    "backtick pair inside a URL": "See https://example.invalid/a`b` now.",
    "www link with a backtick": "See www.example.invalid/`We leverage it`.",
    "www link": "See www.example.invalid/a for it.",
    "ftp link": "See ftp://example.invalid/a for it.",
}

# Codex round-8 examples: each one passed the round-7 adapter.
ROUND8 = {
    "emphasis in a mention": "The @_robust_ path is used.",
    "emphasis in a reference": "The group/_robust_#123 path is used.",
    "trailing underscore in a mention": "The @robust_ path is used.",
    "underscore before a slash": "The g_/p#1 path is used.",
}
SEVEN_REFERENCE_SENTENCES = (
    "Done. G/P#1 is fixed. G/P#2 is fixed. G/P#3 is fixed. "
    "G/P#4 is fixed. G/P#5 is fixed. G/P#6 is fixed."
)

# Normal note sentences that must pass the allowlist and the checker.
VULKAN_PROSE = (
    "Add `VK_EXT_example` to `xml/vk.xml` and `chapters/example.adoc`.",
    "Add `VUID-vkCmdDraw-None-02859` for the new flag.",
    "The `vk_layer_settings.txt` file and `gen_vk.py` are unchanged.",
    "See group/project#123 and !45 for the review.",
    "See `my_group/my-project#7` for the first change.",
    "The CTS runs on Vulkan 1.3.280 and SPIR-V 1.6.",
    "The test covers 12.5% of the cases with mask 0x1F.",
    "Ask @user for the log at https://ci.example.invalid/logs/42.",
    "Ask @john_smith or @jane.doe for the log.",
    "Read the spec at https://registry.khronos.org/vulkan/specs/. Then add the enum.",
    "See the guide (https://example.invalid/a-(b)) for the steps.",
    "Mail the log to ann@example.com today.",
    "The `C++` bindings and the ``a`b`` macro are unchanged.",
    "Use the value -1.0 or +2 for the bound.",
    "The reviewer said: \u201cthe change is correct\u201d, and it\u2019s done.",
    "- Add the enum.\n- Run the tests (all of them).",
    "Did the build stop? Yes!",
    "#123 fixes the crash.",
    "Ask @khronos/vulkan_reviewers now. @john_smith runs it. 1.3.280 is the version.",
    "The Vulkan 1.3 Loader is new.",
    "See https://registry.khronos.org.",
    "See the registry (https://registry.khronos.org) for the spec.",
    "Ask @khronos/vulkan_reviewers for review.",
    "Ask @khronos/vulkan-spec-reviewers or @a for review.",
    "See https://registry.khronos.org/vulkan/specs/latest/man/html/VK_EXT_debug_utils.html for it.",
    "2 Vulkan Memory Model tests failed.",
    "See vulkan_docs#123 for the CTS fix. vulkan_docs!45 has the test.",
    "The build passed at 12:30 today.",
    "Read https://registry.khronos.org/vulkan/specs/latest/man/html/VK_EXT_debug_utils.html.",
    "See https://registry.khronos.org/vulkan/specs/latest/html/vkspec.html#VK_EXT_debug_utils now.",
    "See https://registry.khronos.org/vulkan/specs/latest/man/html/VkInstance.html.",
)


def padded(head: str, words: int) -> str:
    return head + " now" * (words - len(head.split())) + "."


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
        prepare_job.prepare(jr, self.f.manifest, FakeLab())  # no source-bot MRs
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

    def assert_clean(self, text: str, publish_form: bool) -> None:
        self.assertEqual(
            khrjob.note_findings(self.check, "t", text, publish_form), [], text
        )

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
            out["draftTitle"], "Draft: Add `VK_EXT_example` to the specification."
        )
        for name in ("reply.md", "note.md"):
            text = (jr / "result" / name).read_text()
            self.assert_clean(text, name == "note.md")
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
        request = {
            "project_id": 123456,
            "kind": "mr",
            "iid": 98765,
            "note_id": 123456789,
            "discussion_id": "a" * 40,
        }
        for status in (
            "complete",
            "complete-with-incidents",
            "rejected",
            "blocked",
            "no-change",
        ):
            for publish_form in (False, True):
                text = finish_job.render_reply(
                    request, rep, repos, tests, status, incidents, publish_form
                )
                with self.subTest(status=status, publish_form=publish_form):
                    self.assert_clean(text, publish_form)
                    header = khrjob.reply_header(request, status)
                    self.assertEqual(
                        khrjob.note_findings(
                            self.check, "t", text, publish_form, header=header
                        ),
                        [],
                    )

    def test_reply_header_is_the_source_bots_first_line(self) -> None:
        issue = {"project_id": 7, "kind": "issue", "iid": 5, "note_id": 40}
        mr = {"project_id": 7, "kind": "mr", "iid": 5, "note_id": 41}
        done = "khrbot job `p7-i5-note-40` completed."
        failed = "khrbot job `p7-i5-note-40` failed before completion:"
        for status, line in (
            ("complete", done),
            ("no-change", done),
            ("complete-with-incidents", failed),
            ("blocked", failed),
            ("rejected", failed),
        ):
            with self.subTest(status=status):
                self.assertEqual(khrjob.reply_header(issue, status), line)
        self.assertEqual(
            khrjob.reply_header(mr, "complete"),
            "khrbot job `p7-i5-mr-note-41` completed.",
        )
        self.assertEqual(
            [khrjob.REPLY_KIND[s] for s in ("complete", "no-change", "blocked", "rejected")],
            ["complete", "complete", "failed", "rejected"],
        )
        with self.assertRaises(JobError):
            khrjob.reply_header({"project_id": 7, "kind": "issue", "iid": 5}, "complete")

    def test_first_line_must_be_this_requests_job_line(self) -> None:
        issue = {"project_id": 7, "kind": "issue", "iid": 5, "note_id": 40}
        own = khrjob.reply_header(issue, "complete")
        body = own + "\n\nAdd the enum.\n"
        self.assertEqual(khrjob.note_findings(self.check, "t", body, header=own), [])
        for other in (
            khrjob.reply_header({**issue, "note_id": 41}, "complete"),
            khrjob.reply_header(issue, "blocked"),
        ):
            with self.subTest(other=other):
                self.assertIn(
                    "the first line is not the job line for this request",
                    khrjob.note_findings(self.check, "t", body, header=other)[0],
                )
        for first in ("**Job status:** complete", "khrbot job `x` completed.", ""):
            with self.subTest(first=first):
                self.assertTrue(
                    khrjob.note_findings(self.check, "t", first + "\n\nAdd it.\n")
                )
        dry = own + khrjob.DRY_RUN_TAIL + "\n\nAdd the enum.\n"
        self.assertEqual(
            khrjob.note_findings(self.check, "t", dry, False, header=own), []
        )
        self.assertTrue(khrjob.note_findings(self.check, "t", dry, True, header=own))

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

    # --- the khrjob adapter: an allowlist -------------------------------------------

    def test_disallowed_markup_is_refused_in_every_prose_field(self) -> None:
        for i, (case, text) in enumerate(DISALLOWED.items()):
            for field, over in (
                ("summary", {"summary": "Add the enum.\n\n" + text}),
                ("assumptions[0]", {"assumptions": [text]}),
                ("blockedReason", {"blockedReason": text}),
            ):
                with self.subTest(case=case, field=field):
                    jr, _ = self.job(f"h{i}-{field[:3]}")
                    with self.assertRaises(JobError) as ctx:
                        self.finish_with(jr, report(**over))
                    msg = str(ctx.exception)
                    self.assertRegex(
                        msg, rf"- {re.escape(field)} line \d+: disallowed markup"
                    )
                    self.assertIn("put code in the diff", msg)
                    self.assertFalse((jr / "result").exists())

    def test_disallowed_markup_in_a_repository_summary(self) -> None:
        jr, wt = self.job()
        self.agent_commit(wt)
        rep = report(repositories=[{"path": str(wt), "summary": "> We leverage it."}])
        with self.assertRaisesRegex(
            JobError,
            r"repositories\[0\]\.summary line 1: disallowed markup \(a quote\)",
        ):
            self.finish_with(jr, rep)

    def test_legitimate_text_passes(self) -> None:
        jr, wt = self.job()
        self.agent_commit(wt)
        summary = (
            "Add `VK_EXT_example` and `VUID-VkExampleInfoEXT-flags-01234`.\n\n"
            "The ``ensure ` macro`` keeps its literal backtick, and the "
            "``` `` ``` span holds two.\n"
            "See https://example.invalid/a-b.c for the issue."
        )
        out = self.finish_with(
            jr,
            report(
                summary=summary,
                assumptions=[
                    "The extension number is reserved.",
                    "The CTS change follows:\n- in a separate job;\n- after review.",
                ],
                repositories=[{"path": str(wt), "summary": "Add `VkExampleInfoEXT`."}],
            ),
        )
        self.assertEqual(out["status"], "complete")
        for name in ("reply.md", "note.md"):
            self.assertEqual(
                khrjob.note_findings(
                    self.check,
                    name,
                    (jr / "result" / name).read_text(),
                    name == "note.md",
                ),
                [],
            )

    def test_title_has_its_own_plain_text_check(self) -> None:
        for text in ("<ensure> it", "```ensure it", "- Add it", "Add **it**", "a\nb"):
            with self.subTest(text=text):
                self.assertIn(
                    "put code in the diff",
                    " ".join(khrjob.ste_title_findings(self.check, "t", text)),
                )
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", "Utilize the VUIDs"),
            ["t line 1: unapproved word 'Utilize': use"],
        )
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", "Add `ensureFoo()`"), []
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


    # --- Codex round 3 ------------------------------------------------------------

    def test_check_results_with_underscores_finish(self) -> None:
        """infrastructure_error and not_run render as words, not as emphasis."""
        jr, wt = self.job()
        self.agent_commit(wt)
        none = {"details": "", "checkId": None, "exitCode": None, "failureKind": None}
        tests = [
            {"command": "vvl", "result": "infrastructure_error", **none},
            {"command": "cts", "result": "not_run", **none},
        ]
        out = self.finish_with(
            jr,
            report(
                repositories=[{"path": str(wt), "summary": "Add the enum."}],
                tests=tests,
            ),
        )
        self.assertIn(out["status"], ("complete", "complete-with-incidents"))
        for name in ("reply.md", "note.md"):
            text = (jr / "result" / name).read_text()
            self.assertIn("- `vvl`: infrastructure error (unverified)", text)
            self.assertIn("- `cts`: not run (unverified)", text)
            self.assertNotIn("_", text.split("**Checks:**")[1].split("\n\n")[0])
        # The JSON keeps the enum values.
        self.assertEqual(
            sorted(finish_job.RESULTS),
            sorted(
                ["passed", "failed", "infrastructure_error", "timeout", "skipped", "not_run"]
            ),
        )

    def test_round3_markup_is_refused_by_finish(self) -> None:
        for i, (case, text) in enumerate(ROUND3.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"r3-{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))
                self.assertRegex(str(ctx.exception), r"- summary line 3: disallowed markup")
                self.assertFalse((jr / "result").exists())

    def test_list_items_and_urls_stay_allowed(self) -> None:
        for text in (
            "- Add `VK_EXT_example`.\n- Run the tests.",
            "See https://example.invalid/a_b/c for the log.",
            "Add `VUID-vkCmdDraw-None-02859` in `xml/vk.xml` and `gen_file.py`.",
            "See group/project#123 for the issue.",
        ):
            with self.subTest(text=text):
                self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])

    def test_only_identity_trailers_are_exempt(self) -> None:
        jr, wt = self.job()
        sha = self.commit_msg(
            wt,
            "Add the VUIDs\n\nThe generator assigns them.\n\n"
            "Explanation: We leverage the robust generator in order to ensure it. <a@b>",
        )
        rep = report(repositories=[{"path": str(wt), "summary": "Add the VUIDs."}])
        with self.assertRaisesRegex(JobError, f"commit {sha[:12]} message line 5"):
            self.finish_with(jr, rep)
        check = self.check
        for trailer in (
            "Explanation: We leverage the robust generator. <a@example.com>",
            "Fixes: It is important to note the issue.",
        ):
            with self.subTest(trailer=trailer):
                self.assertNotEqual(
                    khrjob.commit_message_findings(
                        check, "a" * 40, "Add it\n\nAdd it.\n\n" + trailer
                    ),
                    [],
                )
        ok = "Add it\n\nAdd it.\n\n" + "\n".join(
            f"{k}: Ann Lee <ann@example.com>"
            for k in (
                "Signed-off-by",
                "Co-authored-by",
                "Co-Authored-By",
                "Reviewed-by",
                "Acked-by",
                "Tested-by",
                "Reported-by",
            )
        )
        self.assertEqual(khrjob.commit_message_findings(check, "a" * 40, ok), [])

    def test_titles_allow_single_backtick_code_only(self) -> None:
        for title in ("Add ``x `We leverage it`` ", "Add ```x``` now", "Add ``x`` now"):
            with self.subTest(title=title):
                self.assertRegex(
                    "\n".join(khrjob.ste_title_findings(self.check, "t", title)),
                    "a run of two or more backticks",
                )
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", "Add `VK_EXT_x` and `y`"), []
        )
        jr, _ = self.job()
        with self.assertRaisesRegex(JobError, "draftTitle line 1: disallowed markup"):
            self.finish_with(jr, report(summary="Add ``x `We leverage it`` now."))

    def test_numbers_and_versions_are_one_word(self) -> None:
        example = (
            "Use Vulkan 1.3.280 to run the validation tests on the target device "
            "with the default configuration and validation flags."
        )
        self.assertEqual(khrjob.ste_findings(self.check, "f", example), [])
        for head, limit in ((VERSIONED_INSTRUCTION, 20), (VERSIONED_STATEMENT, 25)):
            with self.subTest(limit=limit):
                self.assertEqual(
                    khrjob.ste_findings(self.check, "f", padded(head, limit)), []
                )
                self.assertEqual(
                    khrjob.ste_findings(self.check, "f", padded(head, limit + 1)),
                    [f"f line 1: sentence has {limit + 1} words, max {limit}: split it"],
                )
                self.assertEqual(
                    khrjob.ste_title_findings(self.check, "t", padded(head, limit)), []
                )
        jr, _ = self.job()
        out = self.finish_with(jr, report(summary=example))
        self.assertIn(out["status"], ("no-change", "complete"))


    # --- Codex round 4: a character allowlist ---------------------------------------

    def test_round4_markup_is_refused_by_finish(self) -> None:
        for i, (case, text) in enumerate(ROUND4.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"r4-{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))
                self.assertRegex(str(ctx.exception), r"- summary line \d+: disallowed markup")
                self.assertFalse((jr / "result").exists())

    def test_each_refused_character_is_named(self) -> None:
        for text, ch in (("a $ b.", "$"), ("a + b.", "+"), ("50% and %7.", "%"), ("a ^ b.", "^")):
            with self.subTest(ch=ch):
                self.assertIn(
                    f"the character {ch!r}",
                    "\n".join(khrjob.ste_findings(self.check, "f", text)),
                )

    def test_normal_vulkan_prose_passes(self) -> None:
        for text in VULKAN_PROSE:
            with self.subTest(text=text):
                self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        jr, _ = self.job()
        out = self.finish_with(jr, report(summary="\n\n".join(VULKAN_PROSE)))
        self.assertIn(out["status"], ("no-change", "complete"))
        for name in ("reply.md", "note.md"):
            self.assert_clean((jr / "result" / name).read_text(), name == "note.md")

    def test_signed_numbers_are_one_word(self) -> None:
        text = (
            "Use the minimum depth value -1.0 for the viewport bounds test on the "
            "target device with the default validation flags."
        )  # 20 words, imperative
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", text.replace("-1.0", "-1.0 now")),
            ["f line 1: sentence has 21 words, max 20: split it"],
        )
        for n in ("+2", "-0x1F", "-12.5%"):
            with self.subTest(n=n):
                self.assertEqual(
                    khrjob.ste_findings(self.check, "f", text.replace("-1.0", n)), []
                )

    def test_unicode_identity_trailer_is_exempt(self) -> None:
        jr, wt = self.job()
        self.commit_msg(
            wt,
            "Add the check\n\nThe generator assigns the VUID.\n\n"
            "Co-authored-by: Jos\u00e9 Silva <jose@example.com>\n"
            "Signed-off-by: \u674e\u96f7 <li@example.com>",
        )
        out = self.finish_with(
            jr, report(repositories=[{"path": str(wt), "summary": "Add the VUID."}])
        )
        self.assertEqual(out["status"], "complete")
        for bad in (
            "Co-authored-by: Jos\u00e9\x07 Silva <jose@example.com>",
            "Co-authored-by: Jos\u00e9 Silva <jose@example.com> extra",
            "Co-authored-by: <jose@example.com>",
            "Co-authored-by: _x <jose@example.com>",
        ):
            with self.subTest(bad=bad):
                self.assertNotEqual(
                    khrjob.commit_message_findings(
                        self.check, "a" * 40, "Add it\n\nAdd it.\n\n" + bad
                    ),
                    [],
                )

    def test_assumption_that_is_a_list_keeps_its_items(self) -> None:
        jr, _ = self.job()
        listed = "- The extension number is reserved.\n- The CTS change is separate."
        out = self.finish_with(
            jr,
            report(
                assumptions=[
                    listed,
                    "The VVL change is not needed.\n- It has no new VUIDs.",
                    "- The enum is new.\n  It has no alias.",
                ]
            ),
        )
        self.assertIn(out["status"], ("no-change", "complete"))
        for name in ("reply.md", "note.md"):
            text = (jr / "result" / name).read_text()
            self.assertIn("**Assumptions:**\n" + listed + "\n", text)
            self.assertNotIn("- - ", text)
            self.assert_clean(text, name == "note.md")


    # --- Codex round 5 ------------------------------------------------------------

    def test_round5_markup_is_refused_by_finish(self) -> None:
        for i, (case, text) in enumerate(ROUND5.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"r5-{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))
                msg = str(ctx.exception)
                self.assertRegex(msg, r"- summary line \d+: disallowed markup")
                if "URL" in case:
                    self.assertIn(khrjob.URL_HELP, msg)
                self.assertFalse((jr / "result").exists())

    def test_url_in_backticks_is_code(self) -> None:
        text = "See `https://gitlab.example/g/p/-/issues/12+s` for it."
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])

    def test_mentions_are_one_word(self) -> None:
        text = (
            "Use the test log from @jane.doe to check the result on the target "
            "device with the default validation flags enabled."
        )  # 20 words, imperative
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", text.replace("enabled", "enabled now")),
            ["f line 1: sentence has 21 words, max 20: split it"],
        )
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", "Ask @john_smith for the log."), []
        )

    def test_identity_trailer_names_by_unicode_category(self) -> None:
        jr, wt = self.job()
        self.commit_msg(
            wt,
            "Add the check\n\nThe generator assigns the VUID.\n\n"
            "Signed-off-by: Jose\u0301 Silva <jose@example.com>\n"
            "Co-authored-by: \u0939\u0930\u094d\u0937 "
            "\u0905\u0917\u094d\u0930\u0935\u093e\u0932 <h@example.com>",
        )
        out = self.finish_with(
            jr, report(repositories=[{"path": str(wt), "summary": "Add the VUID."}])
        )
        self.assertEqual(out["status"], "complete")
        for name in ("\u0301Jose", "Jose\u200b Silva", "Jose\x00", "Jose "):
            with self.subTest(name=name):
                self.assertNotEqual(
                    khrjob.commit_message_findings(
                        self.check,
                        "a" * 40,
                        f"Add it\n\nAdd it.\n\nSigned-off-by: {name} <j@example.com>",
                    ),
                    [],
                )


    # --- Codex round 6 ------------------------------------------------------------

    def test_round6_markup_is_refused_by_finish(self) -> None:
        for i, (case, text) in enumerate(ROUND6.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"r6-{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))
                msg = str(ctx.exception)
                self.assertRegex(msg, r"- summary line \d+: disallowed markup")
                if "URL" in case:
                    self.assertIn("the URL is not a plain link; put it in backticks", msg)
                self.assertFalse((jr / "result").exists())

    def test_nested_list_in_an_assumption_is_refused(self) -> None:
        jr, _ = self.job()
        with self.assertRaisesRegex(
            JobError, r"assumptions\[0\] line 2: disallowed markup \(a nested list"
        ):
            self.finish_with(
                jr, report(assumptions=["- Add the enum.\n  - Add the flag."])
            )

    def test_reference_at_line_start_is_not_a_heading(self) -> None:
        jr, _ = self.job()
        out = self.finish_with(
            jr, report(assumptions=["#123 fixes the crash.", "!45 adds the flag."])
        )
        self.assertIn(out["status"], ("no-change", "complete"))
        for text in ("# The crash is fixed.", "### The crash is fixed.", "#"):
            with self.subTest(text=text):
                self.assertIn(
                    "a heading", "\n".join(khrjob.ste_findings(self.check, "f", text))
                )

    def test_references_are_one_word(self) -> None:
        text = (
            "Use the test log from KhronosGroup/Vulkan-Docs#123 to check the result "
            "on the target device with the default validation flags enabled."
        )  # 20 words, imperative
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", text.replace("enabled", "enabled now")),
            ["f line 1: sentence has 21 words, max 20: split it"],
        )

    def test_commit_backticks_do_not_protect_expanding_references(self) -> None:
        jr, wt = self.job()
        sha = self.commit_msg(wt, "Add the enum\n\nSee `#123+`.")
        rep = report(repositories=[{"path": str(wt), "summary": "Add the enum."}])
        with self.assertRaisesRegex(
            JobError, f"commit {sha[:12]} line 3: a reference that GitLab expands"
        ):
            self.finish_with(jr, rep)
        for msg in (
            "Add `#12+` now",
            "Add the enum\n\nSee `GL-12+`.",
            "Add the enum\n\nSee `!4+s`.",
            "Add the enum\n\nSee `group/project&7+`.",
            "Add the enum\n\nSee `%3+`.",
            "Add the enum\n\nSee `https://gitlab.example/g/p/-/issues/1`.",
            "Add the enum\n\nSee `https://gitlab.example/g/p/wikis/home`.",
        ):
            with self.subTest(msg=msg):
                self.assertRegex(
                    "\n".join(khrjob.commit_message_findings(self.check, "a" * 40, msg)),
                    "also inside backticks",
                )
        # Code is still exempt from the word rules in a commit message.
        self.assertEqual(
            khrjob.commit_message_findings(
                self.check, "a" * 40, "Add the enum\n\nThe `ensure` and `#123` code stays."
            ),
            [],
        )


    # --- Codex round 7 ------------------------------------------------------------

    def test_round7_markup_is_refused_by_finish(self) -> None:
        for i, (case, text) in enumerate(ROUND7.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"r7-{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))
                msg = str(ctx.exception)
                self.assertRegex(msg, r"- summary line \d+: disallowed markup")
                if case.startswith(("www", "ftp")):
                    self.assertIn("use an https:// URL or put it in backticks", msg)
                else:
                    self.assertIn("the URL is not a plain link; put it in backticks", msg)
                self.assertFalse((jr / "result").exists())

    def test_subgroup_mentions_are_one_word(self) -> None:
        text = (
            "Use the test log from @khronos/vulkan-spec-reviewers to check the result "
            "on the target device with the default validation flags enabled."
        )  # 20 words, imperative
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", text.replace("enabled", "enabled now")),
            ["f line 1: sentence has 21 words, max 20: split it"],
        )

    def test_root_urls_keep_their_sentence_punctuation(self) -> None:
        text = (
            "Read the spec at https://registry.khronos.org. Then run the focused CTS "
            "cases for the new extension on the CPU profile and then compare them."
        )  # the period ends the first sentence: the second has 20 words
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])


    # --- Codex round 9 ------------------------------------------------------------

    def test_round9_emoji_shortcodes_are_refused(self) -> None:
        for text in (
            "The build passed :thumbsup:.",
            "See https://example.invalid/a/:thumbsup:/b for it.",
        ):
            with self.subTest(text=text):
                self.assertIn(
                    "an emoji shortcode (:name:)",
                    " ".join(khrjob.ste_findings(self.check, "f", text)),
                )
        self.assertIn(
            "an emoji shortcode (:name:)",
            " ".join(khrjob.ste_title_findings(self.check, "t", "Add the enum :tada:")),
        )
        # A commit message has no Markdown: backticks do not stop the emoji.
        self.assertIn(
            "an emoji shortcode (:name:)",
            " ".join(
                khrjob.commit_message_findings(
                    self.check, "a" * 40, "Add it\n\nThe build passed `:tada:`."
                )
            ),
        )
        # GitLab's boundary: a time or a C++ namespace is not an emoji.
        for text in ("The build passed at 12:30:00 today.", "Use `vk::raii::Device` now."):
            with self.subTest(text=text):
                self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        self.assertEqual(
            khrjob.commit_message_findings(
                self.check, "a" * 40, "Add it\n\nUse `vk::raii::Device` for the test."
            ),
            [],
        )
        # Inside a code span in a note, the shortcode is code.
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", "The macro is `:tada:` now."), []
        )

    def test_round11_backticks_inside_a_title_span_are_refused(self) -> None:
        title = finish_job.draft_title("Fix `vkFoo ```ensure``` vkBar`.")
        self.assertIn(
            "a backtick inside a title code span",
            " ".join(khrjob.ste_title_findings(self.check, "t", title)),
        )
        jr, _ = self.job("r11")
        with self.assertRaises(JobError):
            self.finish_with(jr, report(summary="Fix `vkFoo ```ensure``` vkBar`."))
        # A plain single-backtick span in a title still passes.
        self.assertEqual(
            khrjob.ste_title_findings(self.check, "t", "Draft: Fix `vkFoo` and `vkBar`"), []
        )

    def test_round10_list_summary_gives_a_plain_title(self) -> None:
        title = finish_job.draft_title("- Add the VUID.\n- Run the CTS cases.")
        self.assertEqual(title, "Draft: Add the VUID.")
        self.assertEqual(khrjob.ste_title_findings(self.check, "t", title), [])

    def test_round9_sentence_start_placeholder_adds_no_noun_cluster(self) -> None:
        for text in (
            "2 Vulkan Memory Model tests failed.",
            "Done. 2 Vulkan Memory Model tests failed.",
            "@john_smith Vulkan Memory Model tests failed.",
            "https://registry.khronos.org Vulkan Memory Model docs.",
            "#12 Vulkan Memory Model tests failed.",
        ):
            with self.subTest(text=text):
                self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        # A real cluster is still found.
        self.assertIn(
            "noun cluster",
            " ".join(
                khrjob.ste_findings(
                    self.check, "f", "The Vulkan Memory Model Spec Text is new."
                )
            ),
        )

    def test_round9_project_references_are_one_word(self) -> None:
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", "See vulkan_docs#123 for the CTS fix."), []
        )
        # 20 words with the reference as one word; 21 is refused.
        base = (
            "Use the test log from vulkan_docs#123 to check the result on the "
            "target device with the default validation flags enabled"
        )
        self.assertEqual(khrjob.ste_findings(self.check, "f", base + "."), [])
        self.assertIn(
            "has 21 words",
            " ".join(khrjob.ste_findings(self.check, "f", base + " now.")),
        )
        # The edge-underscore rule still applies to a project segment.
        self.assertIn(
            "the character '_'",
            " ".join(khrjob.ste_findings(self.check, "f", "See _robust_#123 now.")),
        )

    # --- Codex round 8 ------------------------------------------------------------

    def test_round8_markup_is_refused_by_finish(self) -> None:
        for i, (case, text) in enumerate(ROUND8.items()):
            with self.subTest(case=case):
                jr, _ = self.job(f"r8-{i}")
                with self.assertRaises(JobError) as ctx:
                    self.finish_with(jr, report(summary="Add the enum.\n\n" + text))
                self.assertRegex(
                    str(ctx.exception),
                    r"- summary line 3: disallowed markup \(the character '_': emphasis",
                )

    def test_placeholders_keep_sentence_boundaries(self) -> None:
        text = (
            "Run the focused CTS cases for the new extension on the CPU profile "
            "and then compare them. KhronosGroup/Vulkan-Docs#123 tracks the result."
        )  # 18 + 4 words: two sentences
        self.assertEqual(khrjob.ste_findings(self.check, "f", text), [])
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", SEVEN_REFERENCE_SENTENCES),
            ["f line 1: paragraph has 7 sentences, max 6: split it, one topic each"],
        )
        for token in ("@john_smith", "https://registry.khronos.org", "1.3.280"):
            seven = "Done. " + " ".join(f"{token} is fixed." for _ in range(6))
            with self.subTest(token=token):
                self.assertEqual(
                    khrjob.ste_findings(self.check, "f", seven),
                    ["f line 1: paragraph has 7 sentences, max 6: split it, one topic each"],
                )

    def test_placeholders_add_no_sentence_break_or_noun_cluster(self) -> None:
        # One sentence: a placeholder mid-sentence never starts a new one.
        long = (
            "The flag from @john_smith is set by the generator for the new "
            "extension and its feature bits on every device that the CTS run "
            "covers today."
        )  # 26 words, descriptive
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", long),
            ["f line 1: sentence has 26 words, max 25: split it"],
        )
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", "The flag from @john_smith is set."), []
        )
        # A lowercase placeholder mid-sentence does not join a noun cluster.
        self.assertEqual(
            khrjob.ste_findings(self.check, "f", "The Vulkan 1.3 Loader is new."), []
        )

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
