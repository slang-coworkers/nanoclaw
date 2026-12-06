from __future__ import annotations

import copy
import io
import json
import unittest

import world
from handover import REPLY_MARKER_PATTERN
from intake import main
from world import PID, Env, set_todos, todo

J11 = "dep-1:p7:issue-note:11"
J24 = "dep-1:p7:issue-note:24"
J30 = "dep-1:p7:merge-request-discussion-note:8:abc123:30"

GOOD = {
    "schema": "khr-handover/1",
    "source": {
        "deploymentId": "dep-1",
        "stateSha256": "a" * 64,
        "exportedAt": "2026-11-20T00:00:00Z",
        "sourceSchema": "src-9",
    },
    "activationAfter": world.BOUNDARY,
    "account": {"username": "bot", "userId": world.BOT},
    "requests": [
        {
            "projectId": PID,
            "noteableType": "Issue",
            "noteableIid": 5,
            "noteId": 11,
            "jobId": J11,
            "state": "done",
            "replyNoteId": 40,
            "topicBranch": "khr/j11",
            "mergeRequestIid": 9,
        },
        {
            "projectId": PID,
            "noteableType": "Issue",
            "noteableIid": 5,
            "noteId": 24,
            "jobId": J24,
            "state": "running",
            "replyNoteId": None,
            "topicBranch": None,
            "mergeRequestIid": None,
        },
        {
            "projectId": PID,
            "noteableType": "MergeRequest",
            "noteableIid": 8,
            "noteId": 30,
            "jobId": J30,
            "state": "rejected",
            "replyNoteId": None,
            "topicBranch": None,
            "mergeRequestIid": None,
        },
        {
            "projectId": PID,
            "noteableType": "Issue",
            "noteableIid": 5,
            "noteId": 12,
            "jobId": None,
            "state": "superseded",
            "replyNoteId": None,
            "topicBranch": None,
            "mergeRequestIid": None,
        },
    ],
    "pendingReplies": [
        {
            "projectId": PID,
            "noteableType": "Issue",
            "noteableIid": 5,
            "jobId": J24,
            "marker": f"<!-- khrbot:partial:{J24} -->",
        }
    ],
    "publications": [
        {
            "jobId": J11,
            "projectId": PID,
            "repository": "docs",
            "topicBranch": "khr/j11/docs",
            "targetBranch": "main",
            "committedSha": "c" * 40,
            "pushed": True,
            "mergeRequestIid": 9,
            "status": "mr-open",
        },
        {
            "jobId": J24,
            "projectId": PID,
            "repository": "docs",
            "topicBranch": "khr/j24/docs",
            "targetBranch": "main",
            "committedSha": None,
            "pushed": False,
            "mergeRequestIid": None,
            "status": "unpushed",
        },
        {
            "jobId": J24,
            "projectId": 8,
            "repository": "tools",
            "topicBranch": "khr/j24/tools",
            "targetBranch": "main",
            "committedSha": "d" * 40,
            "pushed": True,
            "mergeRequestIid": None,
            "status": "pushed",
        },
    ],
    "replyMarkerPattern": REPLY_MARKER_PATTERN,
}


class HandoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.cleanup()

    def run_cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        code = main(
            ["--config", str(self.env.write_config()), *argv],
            out=out,
            err=self.env.log_out,
            root=None,
            transport=self.env.fake,
        )
        return code, out.getvalue()

    def import_(self, doc: dict) -> tuple[int, str]:
        path = self.env.dir / "handover.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        return self.run_cli("import-handled", "--manifest", str(path))

    def status(self) -> dict:
        code, out = self.run_cli("status")
        self.assertEqual(code, 0)
        return json.loads(out)

    def refused(self, doc: dict) -> None:
        code, _ = self.import_(doc)
        self.assertEqual(code, 2)
        self.assertIn("refused", self.env.log_out.getvalue())

    def test_import_then_poll_never_injects_handled_or_open(self) -> None:
        code, out = self.import_(GOOD)
        self.assertEqual(code, 0, self.env.log_out.getvalue())
        self.assertEqual(json.loads(out)["recorded"], 4)
        status = self.status()
        self.assertEqual(status["counts"], {"handover-done": 3, "handover-open": 1})
        self.assertEqual([r["note_id"] for r in status["handoverOpen"]], [24])
        self.assertEqual(status["pendingReplies"], 1)
        set_todos(
            self.env.routes,
            [todo(1, 11), todo(2, 24), todo(3, 30, kind="MergeRequest", iid=8)],
        )
        it = self.env.intake()
        it.poll_once()
        it.store.close()
        self.assertEqual(self.env.sent, [])

    def test_publications_listed_never_acted_on(self) -> None:
        self.assertEqual(self.import_(GOOD)[0], 0)
        pubs = self.status()["sourcePublications"]
        self.assertEqual(pubs["counts"], {"mr-open": 1, "pushed": 1, "unpushed": 1})
        (mr,) = pubs["draftMergeRequests"]
        self.assertEqual(
            (mr["merge_request_iid"], mr["note"]),
            (9, "recorded by source; state unverified"),
        )
        self.assertEqual([p["repository"] for p in pubs["unpushed"]], ["docs"])
        before = len(self.env.fake.requests)
        it = self.env.intake()
        it.poll_once()
        it.store.close()
        paths = self.env.fake.paths()[before:]
        self.assertFalse(any("merge_requests/9" in p for p in paths))
        self.assertEqual(self.env.sent, [])

    def test_empty_publications_accepted(self) -> None:
        doc = copy.deepcopy(GOOD)
        doc["publications"] = []
        self.assertEqual(self.import_(doc)[0], 0)
        self.assertEqual(self.status()["sourcePublications"]["counts"], {})

    def test_publication_refusals(self) -> None:
        missing = copy.deepcopy(GOOD)
        del missing["publications"]
        self.refused(missing)
        unsorted = copy.deepcopy(GOOD)
        unsorted["publications"].reverse()
        self.refused(unsorted)
        dup = copy.deepcopy(GOOD)
        dup["publications"].insert(1, dict(dup["publications"][0]))
        self.refused(dup)
        bad = copy.deepcopy(GOOD)
        bad["publications"][0]["status"] = "merged"
        self.refused(bad)
        no_mr = copy.deepcopy(GOOD)
        no_mr["publications"][0]["mergeRequestIid"] = None
        self.refused(no_mr)
        pushed = copy.deepcopy(GOOD)
        pushed["publications"][1]["pushed"] = "no"
        self.refused(pushed)
        extra = copy.deepcopy(GOOD)
        extra["publications"][0]["url"] = "x"
        self.refused(extra)
        self.assertFalse(self.env.state_dir.exists())

    def test_contract_refusals(self) -> None:
        def mutate(fn) -> dict:
            doc = copy.deepcopy(GOOD)
            fn(doc)
            return doc

        def req(i: int, **kw):
            return lambda d: d["requests"][i].update(kw)

        cases = {
            "pattern differs": lambda d: d.update(
                replyMarkerPattern=r"<!-- m:(\w+) -->"
            ),
            "job id unparsable": req(0, jobId="j11"),
            "job id wrong project": req(0, jobId="dep-1:p8:issue-note:11"),
            "job id wrong note": req(0, jobId="dep-1:p7:issue-note:12"),
            "job id wrong type": req(
                0, jobId="dep-1:p7:merge-request-discussion-note:5:abc:11"
            ),
            "job id wrong MR iid": req(
                2, jobId="dep-1:p7:merge-request-discussion-note:9:abc123:30"
            ),
            "MR job id on issue": req(2, noteableType="Issue"),
            "null job id not superseded": req(0, jobId=None),
            "superseded with job id": req(3, jobId="dep-1:p7:issue-note:12"),
            "marker not matching": lambda d: d["pendingReplies"][0].update(
                marker=f"<!-- khrbot:shipped:{J24} -->"
            ),
            "marker names another job": lambda d: d["pendingReplies"][0].update(
                marker=f"<!-- khrbot:partial:{J11} -->"
            ),
            "marker job not a request": lambda d: d["pendingReplies"][0].update(
                jobId="dep-1:p7:issue-note:99",
                marker="<!-- khrbot:partial:dep-1:p7:issue-note:99 -->",
            ),
            "publication job not a request": lambda d: d["publications"][2].update(
                jobId="dep-1:p7:issue-note:99"
            ),
            "publication duplicate job and project": lambda d: d["publications"][
                2
            ].update(projectId=PID),
            "mr-open not pushed": lambda d: d["publications"][0].update(pushed=False),
            "request job id from another deployment": req(
                0, jobId="dep-2:p7:issue-note:11"
            ),
            "manifest from another deployment": lambda d: d["source"].update(
                deploymentId="dep-2"
            ),
            "pending reply from another deployment": lambda d: d["pendingReplies"][
                0
            ].update(
                jobId="dep-2:p7:issue-note:24",
                marker="<!-- khrbot:partial:dep-2:p7:issue-note:24 -->",
            ),
            "publication from another deployment": lambda d: d["publications"][
                2
            ].update(jobId="dep-2:p7:issue-note:24"),
        }
        for name, fn in cases.items():
            with self.subTest(name):
                self.refused(mutate(fn))
        self.assertFalse(self.env.state_dir.exists())

    def test_every_marker_kind_accepted(self) -> None:
        for kind in ("ack", "partial", "complete", "failed", "rejected"):
            doc = copy.deepcopy(GOOD)
            doc["pendingReplies"][0]["marker"] = f"<!-- khrbot:{kind}:{J24} -->"
            with self.subTest(kind):
                self.assertEqual(self.import_(doc)[0], 0, self.env.log_out.getvalue())

    def test_idempotent(self) -> None:
        self.import_(GOOD)
        code, out = self.import_(GOOD)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["unchanged"], 4)
        self.assertEqual(
            self.status()["counts"], {"handover-done": 3, "handover-open": 1}
        )

    def test_newer_manifest_closes_an_open_item(self) -> None:
        self.import_(GOOD)
        newer = copy.deepcopy(GOOD)
        newer["source"]["exportedAt"] = "2026-11-21T00:00:00Z"
        newer["source"]["stateSha256"] = "b" * 64
        newer["requests"][1]["state"] = "done"
        self.assertEqual(self.import_(newer)[0], 0)
        self.assertEqual(self.status()["handoverOpen"], [])

    def test_pending_reply_must_match_its_request(self) -> None:
        # Finding 10: the reply's project and thread must be its request's.
        for field, value in (
            ("projectId", 8),
            ("noteableType", "MergeRequest"),
            ("noteableIid", 6),
        ):
            doc = copy.deepcopy(GOOD)
            doc["pendingReplies"][0][field] = value
            with self.subTest(field):
                self.refused(doc)

    def test_newer_manifest_drops_pending_replies_it_no_longer_has(self) -> None:
        # Finding 11: a newer manifest replaces the pending-reply set.
        self.import_(GOOD)
        self.assertEqual(self.status()["pendingReplies"], 1)
        newer = copy.deepcopy(GOOD)
        newer["source"]["exportedAt"] = "2026-11-21T00:00:00Z"
        newer["source"]["stateSha256"] = "b" * 64
        newer["pendingReplies"] = []
        self.assertEqual(self.import_(newer)[0], 0, self.env.log_out.getvalue())
        self.assertEqual(self.status()["pendingReplies"], 0)

    def test_adopts_boundary(self) -> None:
        self.import_(GOOD)
        self.assertEqual(self.status()["activationAfter"], "2026-11-20T00:00:00+00:00")

    def test_refusals(self) -> None:
        bad = copy.deepcopy(GOOD)
        bad["schema"] = "khr-handover/2"
        self.refused(bad)
        dup = copy.deepcopy(GOOD)
        dup["requests"].append(dict(dup["requests"][0]))
        self.refused(dup)
        acct = copy.deepcopy(GOOD)
        acct["account"]["userId"] = 901
        self.refused(acct)
        extra = copy.deepcopy(GOOD)
        extra["requests"][0]["extra"] = 1
        self.refused(extra)
        state = copy.deepcopy(GOOD)
        state["requests"][0]["state"] = "weird"
        self.refused(state)
        sha = copy.deepcopy(GOOD)
        sha["source"]["stateSha256"] = "xyz"
        self.refused(sha)
        boundary = copy.deepcopy(GOOD)
        boundary["activationAfter"] = "2026-11-21T00:00:00Z"
        self.refused(boundary)
        naive = copy.deepcopy(GOOD)
        naive["activationAfter"] = "2026-11-20T00:00:00"
        self.refused(naive)
        regex = copy.deepcopy(GOOD)
        regex["replyMarkerPattern"] = "("
        self.refused(regex)
        self.refused({"schema": "khr-handover/1"})
        # Nothing was written by any refusal.
        self.assertFalse(self.env.state_dir.exists())

    def test_refuses_state_with_another_boundary(self) -> None:
        it = self.env.intake()
        it.poll_once()
        it.store.close()
        self.env.config_doc["activationAfter"] = "2026-11-21T00:00:00Z"
        moved = copy.deepcopy(GOOD)
        moved["activationAfter"] = "2026-11-21T00:00:00Z"
        self.refused(moved)

    def test_refuses_conflict_with_injected_request(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.env.intake()
        it.poll_once()
        it.store.close()
        self.assertEqual(len(self.env.sent), 1)
        clash = copy.deepcopy(GOOD)
        clash["requests"][0]["noteableIid"] = 6
        self.refused(clash)
        self.assertEqual(self.status()["counts"], {"injected": 1})
        # The same key for the same issue is accepted and keeps the injected record.
        code, out = self.import_(GOOD)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["alreadyInjected"], 1)
        self.assertEqual(self.status()["counts"]["injected"], 1)


if __name__ == "__main__":
    unittest.main()
