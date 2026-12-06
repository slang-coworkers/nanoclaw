from __future__ import annotations

import copy
import io
import json
import unittest

import world
from intake import main
from world import PID, Env, set_todos, todo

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
            "jobId": "j11",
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
            "jobId": "j24",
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
            "jobId": None,
            "state": "rejected",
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
            "jobId": "j24",
            "marker": "<!-- m:j24 -->",
        }
    ],
    "publications": [
        {
            "jobId": "j11",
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
            "jobId": "j24",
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
            "jobId": "j24",
            "projectId": PID,
            "repository": "tools",
            "topicBranch": "khr/j24/tools",
            "targetBranch": "main",
            "committedSha": "d" * 40,
            "pushed": True,
            "mergeRequestIid": None,
            "status": "pushed",
        },
    ],
    "replyMarkerPattern": r"<!--\s*m:(final|partial):[a-z0-9]+\s*-->",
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
        self.assertEqual(json.loads(out)["recorded"], 3)
        status = self.status()
        self.assertEqual(status["counts"], {"handover-done": 2, "handover-open": 1})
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

    def test_idempotent(self) -> None:
        self.import_(GOOD)
        code, out = self.import_(GOOD)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["unchanged"], 3)
        self.assertEqual(
            self.status()["counts"], {"handover-done": 2, "handover-open": 1}
        )

    def test_newer_manifest_closes_an_open_item(self) -> None:
        self.import_(GOOD)
        newer = copy.deepcopy(GOOD)
        newer["requests"][1]["state"] = "done"
        self.assertEqual(self.import_(newer)[0], 0)
        self.assertEqual(self.status()["handoverOpen"], [])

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
