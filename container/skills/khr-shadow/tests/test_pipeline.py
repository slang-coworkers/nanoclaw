from __future__ import annotations

import json
import os
import sqlite3
import stat
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

import helpers
from helpers import BASE_ADOC, BASE_XML, PID, SENTINEL, World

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

    def test_rewrap_and_whitespace_match_without_judge(self):
        self.assertNotEqual(OURS_IN_PLACE, ERIC_REWRAPPED)
        self.w.our_job(9001, files={ADOC: OURS_IN_PLACE})
        self.w.ack(9001)
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9001")
        self.w.eric_reply(9001, "complete", head=head)
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        row = self.pair(9001)
        self.assertEqual(
            (row["status"], row["verdictSource"], row["final"]),
            ("match", "script", True),
        )
        self.assertEqual(row["ours"]["diffSource"], {"grp/docs": "bundle"})
        self.assertEqual(row["eric"]["diffSource"], {"grp/docs": "mr-diffs"})
        self.assertEqual(self.w.judge_calls(), 0)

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
            self.w.run("run", judge_mode="different", transport=transport)[0], 0
        )
        self.assertEqual(
            self.w.judge_calls(), 1
        )  # final verdict kept, judge not asked again
        self.assertEqual(transport.requests, [])  # a final pair is not read again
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
        cfg_judge = {
            "command": [os.sys.executable, str(helpers.FAKE_JUDGE), "sleep", "{out}"],
            "timeoutSeconds": 1,
            "maxAttempts": 1,
        }
        self.assertEqual(self.w.run("run", judge=cfg_judge)[0], 0)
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

    def test_mr_thread_follow_up_compares_only_this_push(self):
        """An MR follow-up: the source bot's change is the push between two diff versions."""
        prior = self.w.commit_variant({XML: xml_with("vkCmdEarlierWork")}, "prior")
        helpers.git(self.w.seed, "push", "-q", str(self.w.cache / "docs"), "prior")
        self.w.base = prior  # our job's base is the MR head when the request came in
        self.w.our_job(9501, iid=12, kind="mr", files={ADOC: OURS_IN_PLACE})
        head = self.w.commit_variant({ADOC: ERIC_REWRAPPED}, "eric-9501")
        key = f"dep1:p{PID}:merge-request-discussion-note:12:abc123:9501"
        self.w.add_note(
            "mr",
            12,
            f"ok <!-- khrbot:ack:{key} -->",
            helpers.SOURCE_USER,
            "2026-12-01T10:00:30Z",
        )
        body = (
            f"done\n\nDraft merge requests:\n"
            f"- [docs](https://{helpers.HOST}/grp/docs/-/merge_requests/12) — updated\n"
            f"\nTests:\n- `make check`: passed\n\n<!-- khrbot:complete:{key} -->"
        )
        self.w.add_note("mr", 12, body, helpers.SOURCE_USER, "2026-12-01T11:00:00Z")
        enc = "grp%2Fdocs"
        mrp = "/api/v4/projects/202/merge_requests/12"
        self.w.routes[f"/api/v4/projects/{enc}/merge_requests/12"] = {
            "project_id": 202,
            "iid": 12,
        }
        self.w.routes[mrp + "/commits"] = [{"id": head}, {"id": prior}]
        self.w.routes[mrp + "/versions"] = [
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
        self.w.routes[
            f"/api/v4/projects/202/repository/compare?from={prior}&straight=false&to={head}"
        ] = {"diffs": self.w.gitlab_diffs(head)}
        code, _, err = self.w.run("run")
        self.assertEqual(code, 0, err)
        row = self.pair(9501)
        self.assertEqual(row["thread"], {"projectId": PID, "kind": "mr", "iid": 12})
        self.assertEqual(row["eric"]["diffSource"], {"grp/docs": "versions:push"})
        self.assertEqual(row["ours"]["diffSource"], {"grp/docs": "bundle"})
        self.assertEqual(row["status"], "match")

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


if __name__ == "__main__":
    unittest.main()
