from __future__ import annotations

import unittest

import helpers  # noqa: F401  (sets sys.path)
from ericside import group_replies, summarize_replies
from markers import (
    MAX_REPLY_CHARS,
    find_urls,
    parse_markers,
    read_reply,
    test_readings,
    tests_category,
    trailing_marker,
)

HOST = "gitlab.example.org"


def daemon_reply(
    summary="Did the thing.",
    mrs=(),
    failures=(),
    blocked="",
    tests=(("make check", "passed", ""),),
    status="completed",
):
    """The source daemon's ``_success_reply`` layout, with invented content."""
    lines = [f"khrbot job `j1` {status}.", "", summary, "", "Draft merge requests:"]
    if mrs:
        lines += [f"- [{name}]({url}) \u2014 {action}" for name, url, action in mrs]
    elif failures:
        lines.append("- None confirmed yet; publication remains retryable.")
    else:
        lines.append("- None; Codex produced no committed repository changes.")
    if failures:
        lines += ["", "Publication failures:"] + [f"- {f}" for f in failures]
    if blocked:
        lines += ["", f"Reported limitation: {blocked}"]
    if tests:
        lines += ["", "Tests:"]
        for cmd, result, details in tests:
            suffix = f" \u2014 {details}" if details else ""
            lines.append(f"- `{cmd}`: {result}{suffix}")
    return "\n".join(lines).strip()


DOCS_MR = ("docs", f"https://{HOST}/grp/docs/-/merge_requests/12", "created")


class MarkerParsing(unittest.TestCase):
    def test_issue_note_form(self):
        (m,) = parse_markers("x\n<!-- khrbot:complete:dep-1:p101:issue-note:4242 -->")
        self.assertEqual(
            (m.kind, m.deployment, m.project_id, m.trigger, m.note_id),
            ("complete", "dep-1", 101, "issue-note", 4242),
        )
        self.assertIsNone(m.mr_iid)

    def test_merge_request_form(self):
        body = (
            "<!-- khrbot:ack:legacy:p7:merge-request-discussion-note:12:0a1b2c:999 -->"
        )
        (m,) = parse_markers(body)
        self.assertEqual(
            (m.kind, m.project_id, m.trigger, m.mr_iid, m.discussion_id, m.note_id),
            ("ack", 7, "merge-request-discussion-note", 12, "0a1b2c", 999),
        )
        self.assertEqual(
            m.source_key, "legacy:p7:merge-request-discussion-note:12:0a1b2c:999"
        )

    def test_description_form_has_no_note(self):
        (m,) = parse_markers("<!-- khrbot:failed:d:p1:issue-description:55 -->")
        self.assertEqual((m.trigger, m.note_id), ("issue-description", None))

    def test_all_kinds_and_rejects(self):
        for kind in ("ack", "complete", "failed", "rejected", "partial"):
            self.assertEqual(
                parse_markers(f"<!-- khrbot:{kind}:d:p1:issue-note:2 -->")[0].kind, kind
            )
        for bad in (
            "<!-- khrbot:done:d:p1:issue-note:2 -->",
            "<!-- khrbot:ack:d:p1:issue-note:x -->",
            "<!-- khrbot:ack:d:p1:merge-request-discussion-note:1:XYZ:2 -->",
            "khrbot:ack:d:p1:issue-note:2",
        ):
            self.assertEqual(parse_markers(bad), [], bad)

    def test_intake_handover_examples_parse(self):
        # The source-key forms khr-intake's REPLY_MARKER_PATTERN accepts parse here too.
        for key in (
            "a.b_c-d:p3:issue-note:10",
            "x:p3:merge-request-discussion-note:4:ff00:11",
        ):
            self.assertEqual(
                parse_markers(f"<!-- khrbot:partial:{key} -->")[0].source_key, key
            )


class ReplyFacts(unittest.TestCase):
    BODY = (
        "khrbot job `j` completed.\n\nDraft merge requests:\n"
        "- [docs](https://gitlab.example.org/grp/sub/docs/-/merge_requests/12) — created\n"
        "- [tools](https://gitlab.example.org/grp/tools/-/merge_requests/3) — unchanged\n"
        "- [evil](https://elsewhere.example.com/grp/x/-/merge_requests/1) — created\n"
        "\nTests:\n- `make a`: passed — ok\n- `make b`: failed\n\nAfter\n- `not a test`: failed\n"
    )

    def test_links_on_host_only(self):
        ev = read_reply(self.BODY, HOST)
        self.assertEqual(
            [(link.project_path, link.iid, link.action) for link in ev.links],
            [("grp/sub/docs", 12, "created"), ("grp/tools", 3, "unchanged")],
        )
        self.assertEqual(ev.foreign, 1)

    def test_tests_section(self):
        ev = read_reply(self.BODY, HOST)
        self.assertEqual(
            ev.tests, ["passed", "failed", "failed"]
        )  # a stray line still counts
        # "After" follows the Tests section, which is the reply's last.
        # The "evil" MR on another host cannot be inspected: also a conflict.
        self.assertEqual(
            ev.conflicts,
            [
                "an MR link we cannot inspect",
                "an unrecognized line in the Tests section",
            ],
        )
        self.assertEqual(tests_category(["passed", "failed"]), "fail")
        self.assertEqual(tests_category(["passed", "skipped"]), "pass")
        # Passes next to a check that never ran, or whose infrastructure failed,
        # do not cover the declared tests: never "pass".
        self.assertEqual(tests_category(["passed", "not_run"]), "unverified")
        self.assertEqual(
            tests_category(["passed", "infrastructure_error", "not_run"]), "unverified"
        )
        self.assertEqual(tests_category(["passed", "timeout"]), "unverified")
        self.assertEqual(tests_category(["not_run", "failed", "passed"]), "fail")
        self.assertEqual(tests_category(["not_run"]), "none")
        self.assertEqual(tests_category(["timeout"]), "infra")
        self.assertEqual(tests_category([]), "none")


def _reply(nid, kind, body=None, note=5):
    if body is None:
        body = daemon_reply() if kind in ("complete", "failed") else "accepted"
    text = body + f"\n\n<!-- khrbot:{kind}:d:p1:issue-note:{note} -->"
    return {"id": nid, "created_at": f"2026-12-01T10:00:{nid:02d}Z", "body": text}


ISSUE = {"projectId": 1, "kind": "issue", "iid": 3}
MR = {"projectId": 1, "kind": "mr", "iid": 12}


class LatestTerminalWins(unittest.TestCase):
    def run_case(self, kinds):
        notes = [_reply(i, kind) for i, kind in enumerate(kinds, start=1)]
        found, _ = group_replies(notes, ISSUE, None)
        return summarize_replies(found[5], "gitlab.example.org")

    def test_ack_only_is_pending(self):
        side = self.run_case(["ack"])
        self.assertEqual((side["state"], side["kind"]), ("pending", "ack"))

    def test_partial_is_pending(self):
        self.assertEqual(self.run_case(["ack", "partial"])["state"], "pending")

    def test_latest_terminal(self):
        side = self.run_case(["ack", "complete", "failed"])
        self.assertEqual((side["state"], side["outcome"]), ("final", "failed"))
        side = self.run_case(["ack", "failed", "partial"])
        self.assertEqual((side["state"], side["outcome"]), ("final", "failed"))

    def test_complete_without_links_is_no_change(self):
        side = self.run_case(["complete"])
        self.assertEqual((side["outcome"], side["conflicts"]), ("no-change", []))


class TrailingMarkerOnly(unittest.TestCase):
    """Codex finding 5: marker-like text in the body never creates or replaces a result."""

    def test_quoted_marker_in_summary_is_ignored(self):
        body = "Summary quoting <!-- khrbot:complete:d:p1:issue-note:8 --> in text"
        found, _ignored = group_replies(
            [_reply(1, "failed", body, note=9)], ISSUE, None
        )
        self.assertEqual(sorted(found), [9])
        self.assertEqual(found[9][0][2].kind, "failed")

    def test_later_quote_does_not_replace_terminal_result(self):
        notes = [
            _reply(1, "complete", note=9),
            {
                "id": 2,
                "created_at": "x",
                "body": "<!-- khrbot:failed:d:p1:issue-note:9 --> trailing text",
            },
        ]
        found, ignored = group_replies(notes, ISSUE, None)
        self.assertEqual([r[0] for r in found[9]], [1])
        self.assertEqual(ignored, 1)
        self.assertIsNone(
            trailing_marker("<!-- khrbot:ack:d:p1:issue-note:9 --> and more")
        )

    def test_trigger_type_and_mr_iid_must_fit_the_thread(self):
        mr_note = "<!-- khrbot:complete:d:p1:merge-request-discussion-note:12:ab:77 -->"
        other_mr = (
            "<!-- khrbot:complete:d:p1:merge-request-discussion-note:13:ab:78 -->"
        )
        notes = [
            {"id": 1, "created_at": "", "body": "x\n\n" + mr_note},
            {"id": 2, "created_at": "", "body": "x\n\n" + other_mr},
            _reply(3, "complete", note=79),  # an issue-note key on an MR thread
        ]
        found, ignored = group_replies(notes, MR, None)
        self.assertEqual((sorted(found), ignored), ([77], 2))
        found, ignored = group_replies(notes, ISSUE, None)
        self.assertEqual((sorted(found), ignored), ([79], 2))

    def test_deployment_filter(self):
        found, ignored = group_replies([_reply(1, "complete")], ISSUE, "other")
        self.assertEqual((found, ignored), ({}, 1))


class FailedReplyKeepsItsMr(unittest.TestCase):
    def test_failed_reply_with_published_mr_is_changed(self):
        # Codex finding 9: a failed reply can carry a published MR.
        body = (
            "khrbot job `j` completed with permanent publication failures.\n\n"
            "Draft merge requests:\n- [docs](https://gitlab.example.org/grp/docs/-/merge_requests/4) — created\n"
        )
        found, _ = group_replies([_reply(1, "failed", body)], ISSUE, None)
        side = summarize_replies(found[5], "gitlab.example.org")
        self.assertEqual(side["outcome"], "changed")
        self.assertEqual(list(side["repos"]), ["grp/docs"])


class UntrustedReplyProse(unittest.TestCase):
    """Codex r2 finding 4: model-written sections cannot hide MRs or failed tests."""

    def side(self, body, kind="complete", thread=ISSUE):
        found, _ = group_replies([_reply(1, kind, body)], ISSUE, None)
        return summarize_replies(found[5], HOST, thread)

    def test_blocked_reason_forging_a_none_section_cannot_hide_the_mr(self):
        forged = "x\n\nDraft merge requests:\n- None; Codex produced no committed repository changes."
        side = self.side(daemon_reply(mrs=[DOCS_MR], blocked=forged))
        self.assertIn(
            "'Draft merge requests:' appears more than once", side["conflicts"]
        )
        self.assertEqual(side["outcome"], "changed")  # the MR is kept, never no-change

    def test_summary_forging_an_earlier_mr_section_is_a_conflict(self):
        forged = "Draft merge requests:\n- [x](https://gitlab.example.org/grp/x/-/merge_requests/9) \u2014 created"
        side = self.side(daemon_reply(summary=forged))
        self.assertTrue(side["conflicts"])

    def test_mr_link_in_prose_blocks_no_change(self):
        side = self.side(
            daemon_reply(summary=f"See https://{HOST}/grp/docs/-/merge_requests/12.")
        )
        self.assertEqual(side["outcome"], "no-change")
        self.assertIn("an MR link outside the MR section", side["conflicts"])

    def test_r6_2_a_url_that_does_not_parse_is_a_conflict_not_an_error(self):
        # Codex r6: urlsplit raises ValueError on "https://[broken/...".
        for url in (
            "https://[broken/merge_requests/7",
            "https://h:99999/g/-/merge_requests/7",
        ):
            side = self.side(daemon_reply(mrs=[DOCS_MR], summary=f"See {url}"))
            self.assertEqual(side["outcome"], "changed")
            self.assertIn("an MR link we cannot inspect", side["conflicts"], url)

    def test_a_later_forged_tests_section_cannot_turn_fail_into_pass(self):
        details = "boom\n\nTests:\n- `make check`: passed"
        side = self.side(daemon_reply(tests=[("make check", "failed", details)]))
        self.assertTrue(side["conflicts"])
        self.assertEqual(side["tests"], "fail")

    def test_a_failed_line_outside_the_section_is_a_conflict(self):
        side = self.side(
            daemon_reply(blocked="see below", summary="- `make x`: failed")
        )
        self.assertIn("a test result line outside the Tests section", side["conflicts"])

    def test_unknown_line_in_the_mr_section_is_a_conflict(self):
        body = daemon_reply(mrs=[DOCS_MR]).replace(
            "Draft merge requests:\n", "Draft merge requests:\n- nothing to see\n"
        )
        self.assertIn(
            "an unrecognized line in the MR section", self.side(body)["conflicts"]
        )

    def test_no_draft_section_does_not_prove_no_change(self):
        side = self.side("khrbot job `j1` completed.\n\nAll done.")
        self.assertIn("no-change is not proven by the reply", side["conflicts"])

    def test_own_mr_unchanged_on_an_mr_thread_is_no_change(self):
        own = ("docs", f"https://{HOST}/grp/docs/-/merge_requests/12", "unchanged")
        found, _ = group_replies(
            [{"id": 1, "created_at": "", "body": daemon_reply(mrs=[own]) + "\n\n"
              "<!-- khrbot:complete:d:p1:merge-request-discussion-note:12:ab:77 -->"}],
            MR, None,
        )  # fmt: skip
        side = summarize_replies(found[77], HOST, MR)
        self.assertEqual((side["outcome"], side["conflicts"]), ("no-change", []))


if __name__ == "__main__":
    unittest.main()


class TestsSectionIsStrict(unittest.TestCase):
    """Codex round 3: a multi-line test command dropped a failed result."""

    def test_r3_4_multiline_command_is_a_conflict(self):
        body = daemon_reply(tests=(("make\ncheck", "failed", ""),))
        ev = read_reply(body + "\n\n<!-- khrbot:complete:d:p1:issue-note:5 -->", HOST)
        self.assertIn("an unrecognized line in the Tests section", ev.conflicts)
        found, _ = group_replies([_reply(1, "complete", body)], ISSUE, None)
        side = summarize_replies(found[5], HOST, ISSUE)
        self.assertEqual(side["tests"], "none")  # the failure was not read ...
        self.assertTrue(side["conflicts"])

    def test_r3_4_multiline_details_unknown_result_and_double_reading(self):
        for tests in (
            (("make check", "passed", "line one\nline two"),),
            (("make check", "succeeded", ""),),
            (("make check", "passed", "then `x`: failed"),),
        ):
            ev = read_reply(daemon_reply(tests=tests), HOST)
            self.assertIn(
                "an unrecognized line in the Tests section", ev.conflicts, tests
            )
        ev = read_reply(
            daemon_reply(tests=(("make check", "passed", "then `x`: failed"),)), HOST
        )
        self.assertIn("failed", ev.tests)  # either reading counts

    def test_r3_4_clean_tests_section(self):
        body = daemon_reply(
            tests=(("make a", "passed", "ok"), ("make b", "failed", ""))
        )
        ev = read_reply(body + "\n\n<!-- khrbot:complete:d:p1:issue-note:5 -->", HOST)
        self.assertEqual((ev.tests, ev.conflicts), (["passed", "failed"], []))


class EveryCommandBoundary(unittest.TestCase):
    def test_r4_2_three_boundaries_hide_nothing(self):
        # command "make`: passed — `check", result "failed", details "`echo`: passed"
        body = daemon_reply(
            tests=(("make`: passed — `check", "failed", "`echo`: passed"),)
        )
        ev = read_reply(body + "\n\n<!-- khrbot:complete:d:p1:issue-note:5 -->", HOST)
        self.assertIn("- `make`: passed — `check`: failed — `echo`: passed", body)
        self.assertIn("failed", ev.tests)
        self.assertEqual(tests_category(ev.tests), "fail")
        self.assertIn("an unrecognized line in the Tests section", ev.conflicts)

    def test_r4_2_single_reading_is_clean(self):
        from markers import test_readings

        self.assertEqual(test_readings("- `make check`: passed — ok"), ["passed"])
        self.assertEqual(test_readings("- `a`: b — `c`: passed"), ["b", "passed"])
        self.assertEqual(test_readings("plain text"), [])


class CodexRound7(unittest.TestCase):
    """Reply parsing is linear and bounded."""

    @staticmethod
    def measure(fn):
        import time
        import tracemalloc

        tracemalloc.start()
        start = time.monotonic()
        try:
            out = fn()
            return out, time.monotonic() - start, tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    def test_r7_4_many_boundaries_in_one_test_line(self):
        details = ("`x`: passed — " * 64000) + "done"
        body = daemon_reply(tests=(("cmd", "passed", details),))
        self.assertGreater(len(body), 850_000)  # Codex's ~1 MiB reply
        line = body.split("\n")[-1]
        readings, secs, peak = self.measure(lambda: test_readings(line))
        self.assertEqual(readings, ["passed", "passed"])  # stops at the second
        self.assertLess(secs, 1.0)
        self.assertLess(peak, 1 << 20)
        # Within the reply cap the line is an ambiguity conflict, quickly.
        details = ("`x`: passed — " * 15000) + "done"
        body = daemon_reply(tests=(("cmd", "passed", details),))
        ev, secs, peak = self.measure(lambda: read_reply(body, HOST))
        self.assertIn("an unrecognized line in the Tests section", ev.conflicts)
        self.assertLess(secs, 1.0)
        self.assertLess(peak, 8 * len(body))

    def test_r7_4_an_oversized_reply_is_a_conflict(self):
        body = daemon_reply(summary="x" * (MAX_REPLY_CHARS + 1))
        ev = read_reply(body, HOST)
        self.assertEqual(ev.conflicts, ["the reply is too large to read"])
        self.assertFalse(ev.no_change)

    def test_r7_5_repeated_headers_cost_linear_memory(self):
        body = "Draft merge requests:\n" * 2000
        ev, secs, peak = self.measure(lambda: read_reply(body, HOST))
        self.assertIn("'Draft merge requests:' appears more than once", ev.conflicts)
        self.assertLess(secs, 1.0)
        self.assertLess(peak, 2 << 20)  # was ~78 MiB
        body = ("Tests:\n" * 2000) + "- `make check`: failed\n"
        ev, _, peak = self.measure(lambda: read_reply(body, HOST))
        self.assertEqual(ev.tests, ["failed"])  # the result still counts
        self.assertLess(peak, 2 << 20)


class CodexRound8(unittest.TestCase):
    def test_r8_4_url_scan_is_linear(self):
        import time

        body = daemon_reply(summary="a" * 200000)
        start = time.monotonic()
        ev = read_reply(body, HOST)
        self.assertLess(time.monotonic() - start, 1.0)
        self.assertEqual(ev.conflicts, [])
        start = time.monotonic()
        find_urls("a" * 200000 + "://" + "b:/" * 60000)
        self.assertLess(time.monotonic() - start, 1.0)

    def test_r8_4_find_urls_reads_what_the_regex_read(self):
        self.assertEqual(
            find_urls("see https://h/a/-/merge_requests/1, and (x+y.z://q) 9ftp://w"),
            ["https://h/a/-/merge_requests/1,", "x+y.z://q", "ftp://w"],
        )
        self.assertEqual(find_urls("123://x ://y https://"), [])
        long = "s" * 40 + "https://h/g/-/merge_requests/7"
        (url,) = find_urls(long)
        self.assertNotEqual(url[:8], "https://")  # cut scheme: never inspectable
        side = read_reply(daemon_reply(summary=long), HOST)
        self.assertIn("an MR link we cannot inspect", side.conflicts)


class VersionWindows(unittest.TestCase):
    """Final review: an "updated" MR's window must hold exactly one push."""

    def bounds(self, *pushes):
        from datetime import datetime, timezone

        from ericside import _versions_bounds

        def at(hhmm):
            return f"2026-12-01T{hhmm}:00Z"

        versions = [
            {
                "id": i,
                "created_at": at(t),
                "head_commit_sha": sha,
                "base_commit_sha": "0" * 40,
            }
            for i, (t, sha) in enumerate((("09:00", "p" * 40), *pushes), 1)
        ]
        since = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
        until = datetime(2026, 12, 1, 11, 0, tzinfo=timezone.utc)
        return _versions_bounds(versions, "updated", since, until)

    def test_a_single_update_keeps_its_bounds(self):
        self.assertEqual(
            self.bounds(("10:30", "b" * 40)), ("p" * 40, "b" * 40, "versions")
        )

    def test_two_updates_in_the_window_are_undecided(self):
        self.assertEqual(
            self.bounds(("10:15", "a" * 40), ("10:30", "b" * 40)),
            (None, None, "multiple-versions-during-request"),
        )
