from __future__ import annotations

import unittest

import helpers  # noqa: F401  (sets sys.path)
from ericside import summarize_replies
from markers import parse_markers, parse_mr_links, parse_test_results, tests_category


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
        links, foreign = parse_mr_links(self.BODY, "gitlab.example.org")
        self.assertEqual(
            [(link.project_path, link.iid, link.action) for link in links],
            [("grp/sub/docs", 12, "created"), ("grp/tools", 3, "unchanged")],
        )
        self.assertEqual(foreign, 1)

    def test_tests_section(self):
        self.assertEqual(parse_test_results(self.BODY), ["passed", "failed"])
        self.assertEqual(tests_category(["passed", "failed"]), "fail")
        self.assertEqual(tests_category(["passed", "skipped"]), "pass")
        self.assertEqual(tests_category(["timeout"]), "infra")
        self.assertEqual(tests_category([]), "none")


def _reply(nid, kind, body=""):
    (m,) = parse_markers(f"{body}\n<!-- khrbot:{kind}:d:p1:issue-note:5 -->")
    return (nid, f"2026-12-01T10:00:{nid:02d}Z", m), {
        "id": nid,
        "body": body + f"<!-- khrbot:{kind}:d:p1:issue-note:5 -->",
    }


class LatestTerminalWins(unittest.TestCase):
    def run_case(self, kinds):
        replies, notes = [], {}
        for i, kind in enumerate(kinds, start=1):
            r, n = _reply(i, kind)
            replies.append(r)
            notes[i] = n
        return summarize_replies(replies, notes, "gitlab.example.org")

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
        self.assertEqual(self.run_case(["complete"])["outcome"], "no-change")


if __name__ == "__main__":
    unittest.main()
