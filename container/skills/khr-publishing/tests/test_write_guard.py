"""The publisher's in-process write guard: static allowlist, plan binding, budget."""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "khr-job-prep" / "scripts"))
sys.path.insert(0, str(HERE))

import publish
import write_policy
from publish import PublishError, WriteGuard
from write_policy import WriteRefused, check_api, check_push

HEAD = "a" * 40
TIP = "b" * 40
TOPIC = "codex/khrbot-khrbot-production-p7-i5-note-40-c0ffee0c0ffe"
URL = "https://gl.invalid/grp/docs.git"
PLAN = {
    "pushes": [
        {
            "url": URL,
            "topicBranch": TOPIC,
            "head": HEAD,
            "remoteTopic": None,
            "projectId": 11,
        }
    ],
    "mergeRequests": [
        {
            "repository": "docs",
            "projectId": 11,
            "sourceBranch": TOPIC,
            "targetBranch": "main",
            "title": "Draft: khrbot: Add the enum",
        }
    ],
    "note": {"projectId": 7, "kind": "issue", "iid": 5, "body": "x"},
}
MR_BODY = {
    "source_branch": TOPIC,
    "target_branch": "main",
    "title": "Draft: khrbot: Add the enum",
    "remove_source_branch": False,
    "squash": False,
}
NOTE = "/projects/7/issues/5/notes"
MRS = "/projects/11/merge_requests"


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def __call__(self, method: str, path: str, body: dict | None) -> object:
        self.calls.append((method, path))
        return {}


class StaticPolicyTest(unittest.TestCase):
    def test_bot_never_approves_or_merges(self) -> None:
        paths = [
            "/projects/11/merge_requests/3/approve",
            "/projects/11/merge_requests/3/unapprove",
            "/projects/11/merge_requests/3/approvals",
            "/projects/11/merge_requests/3/approval_rules",
            "/projects/11/merge_requests/3/reset_approvals",
            "/projects/11/merge_requests/3/merge",
            "/projects/11/merge_requests/3/merge?sha=x",
            "/projects/11/merge_requests/3/merge_when_pipeline_succeeds",
            "/projects/11/merge_requests/3/cancel_merge_when_pipeline_succeeds",
            "/projects/11/merge_requests/3/rebase",
            "/projects/11/approvals",
            "/projects/11/merge_requests/3/%61pprove",
            "/projects/11/merge_requests/3/%2561pprove",
            "/projects/11/merge_requests/3/APPROVE",
        ]
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            for path in paths:
                if method == "GET" and "%" in path:
                    continue  # reads are checked as sent; writes in every decoded form
                with (
                    self.subTest(method=method, path=path),
                    self.assertRaisesRegex(WriteRefused, "never called"),
                ):
                    check_api(method, path, {"body": "x"})

    def test_only_two_write_shapes(self) -> None:
        self.assertEqual(check_api("POST", MRS, MR_BODY), "mr")
        self.assertEqual(check_api("POST", NOTE, {"body": "x"}), "note")
        self.assertEqual(
            check_api("POST", "/projects/11/merge_requests/3/notes", {"body": "x"}),
            "note",
        )
        self.assertIsNone(check_api("GET", "/projects/grp%2Fdocs", None))
        refused = [
            ("PUT", "/projects/11/merge_requests/3", {"title": "x"}),
            ("PATCH", NOTE, {"body": "x"}),
            ("DELETE", "/projects/11/repository/branches/main", None),
            ("DELETE", NOTE + "/1", None),
            ("PUT", "/projects/11/merge_requests/3/notes/1", {"body": "x"}),
            ("POST", "/projects/11/repository/files/merge_requests", {"body": "x"}),
            ("POST", "/projects/11/labels", {"name": "x"}),
            ("POST", "/projects/11/members", {"user_id": 1}),
            ("POST", "/todos/mark_as_done", None),
            ("POST", "/todos/1/mark_as_done", {"body": "x"}),
            ("POST", "/projects/grp%2Fdocs/merge_requests", MR_BODY),
            ("POST", MRS + "?merge_when_pipeline_succeeds=true", MR_BODY),
            ("POST", "/projects/11/issues/5/discussions/a/notes", {"body": "x"}),
            ("POST", "/graphql", {"query": "x"}),
        ]
        for method, path, body in refused:
            with (
                self.subTest(method=method, path=path),
                self.assertRaises(WriteRefused),
            ):
                check_api(method, path, body)

    def test_mr_body_is_exact(self) -> None:
        bad = [
            {**MR_BODY, "merge_when_pipeline_succeeds": True},
            {**MR_BODY, "source_branch": "main"},
            {**MR_BODY, "source_branch": "khr/a/b/../../main"},
            {**MR_BODY, "remove_source_branch": True},
            {**MR_BODY, "squash": True},
            {**MR_BODY, "title": "Add the enum"},
            {**MR_BODY, "title": "Draft: Add the enum"},
            {**MR_BODY, "source_branch": "khr/job-1/docs"},
            {**MR_BODY, "source_branch": "codex/khrbot-x-p7-i5-note-40-c0ffee"},
            {k: v for k, v in MR_BODY.items() if k != "squash"},
        ]
        for body in bad:
            with self.subTest(body=body), self.assertRaises(WriteRefused):
                check_api("POST", MRS, body)

    def test_push_is_a_leased_topic_update(self) -> None:
        check_push(f"{HEAD}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:")
        check_push(f"{HEAD}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:{TIP}")
        bad = [
            (f":refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:"),  # delete
            (f"+{HEAD}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:"),  # force
            (f"{HEAD}:refs/heads/main", "refs/heads/main:"),
            (f"{HEAD}:refs/tags/v1", "refs/tags/v1:"),
            (f"{HEAD}:refs/heads/khr/a", "refs/heads/khr/a:"),
            (f"HEAD:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:"),
            (f"{HEAD}:refs/heads/{TOPIC}", "refs/heads/other:"),
            (f"{HEAD}:refs/heads/{TOPIC}", ""),
        ]
        for refspec, lease in bad:
            with self.subTest(refspec=refspec), self.assertRaises(WriteRefused):
                check_push(refspec, lease)

    def test_continued_push_updates_an_existing_branch_only(self) -> None:
        # The source branch of an owned MR: any plain name, leased on its tip.
        for branch in ("feature/x", "codex/khrbot-old-name", TOPIC):
            check_push(f"{HEAD}:refs/heads/{branch}", f"refs/heads/{branch}:{TIP}")
        bad = [
            ("feature/x", ""),  # no lease: it could create the branch
            ("main", TIP),
            ("master", TIP),
            ("HEAD", TIP),
            ("a/../main", TIP),
            ("x.lock", TIP),
            ("x//y", TIP),
            ("-x", TIP),
        ]
        for branch, tip in bad:
            with self.subTest(branch=branch), self.assertRaises(WriteRefused):
                check_push(f"{HEAD}:refs/heads/{branch}", f"refs/heads/{branch}:{tip}")
        with self.assertRaises(WriteRefused):
            check_push(f"{HEAD}:refs/tags/v1", f"refs/tags/v1:{TIP}")


class GuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.api = Recorder()
        self.guard = WriteGuard(self.api, PLAN)

    def test_planned_writes_pass_once(self) -> None:
        self.guard("POST", MRS, MR_BODY)
        self.guard("POST", NOTE, {"body": "x"})
        self.guard.push(URL, f"{HEAD}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:")
        self.assertEqual(self.api.calls, [("POST", MRS), ("POST", NOTE)])
        with self.assertRaisesRegex(PublishError, "no planned MR"):
            self.guard("POST", MRS, MR_BODY)
        with self.assertRaisesRegex(PublishError, "no planned note"):
            self.guard("POST", NOTE, {"body": "x"})
        with self.assertRaisesRegex(PublishError, "no planned push"):
            self.guard.push(URL, f"{HEAD}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:")
        self.assertEqual(len(self.api.calls), 2)

    def test_unplanned_targets_are_refused(self) -> None:
        cases = [
            ("POST", "/projects/7/issues/6/notes", {"body": "x"}),
            ("POST", "/projects/8/issues/5/notes", {"body": "x"}),
            ("POST", "/projects/11/merge_requests/3/notes", {"body": "x"}),
            ("POST", "/projects/12/merge_requests", MR_BODY),
            ("POST", MRS, {**MR_BODY, "target_branch": "master"}),
            ("POST", MRS, {**MR_BODY, "title": "Draft: khrbot: Other"}),
            ("POST", MRS, {**MR_BODY, "source_branch": TOPIC.replace("note-40", "note-41")}),
        ]
        for method, path, body in cases:
            with self.subTest(path=path, body=body), self.assertRaises(PublishError):
                self.guard(method, path, body)
        pushes = [
            ("https://gl.invalid/grp/other.git", HEAD),
            (URL, TIP),
        ]
        for url, head in pushes:
            with self.subTest(url=url, head=head), self.assertRaises(PublishError):
                self.guard.push(
                    url, f"{head}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:"
                )
        self.assertEqual(self.api.calls, [])

    def test_bot_never_approves_even_with_a_plan(self) -> None:
        for path in ("/projects/11/merge_requests/3/approve", f"{MRS}/3/merge"):
            for method in ("POST", "PUT"):
                with (
                    self.subTest(method=method, path=path),
                    self.assertRaisesRegex(PublishError, "never called"),
                ):
                    self.guard(method, path, None)
        self.assertEqual(self.api.calls, [])

    def test_verification_guard_allows_reads_only(self) -> None:
        reader = WriteGuard(self.api)
        reader("GET", "/projects/7/issues/5", None)
        for method, path, body in (
            ("POST", NOTE, {"body": "x"}),
            ("POST", MRS, MR_BODY),
        ):
            with self.subTest(path=path), self.assertRaises(PublishError):
                reader(method, path, body)
        with self.assertRaises(PublishError):
            reader.push(URL, f"{HEAD}:refs/heads/{TOPIC}", f"refs/heads/{TOPIC}:")
        self.assertEqual(self.api.calls, [("GET", "/projects/7/issues/5")])

    def test_hard_write_budget(self) -> None:
        n = write_policy.MAX_WRITES_PER_RUN + 1
        big = {
            **PLAN,
            "mergeRequests": PLAN["mergeRequests"] * n,
        }
        guard = WriteGuard(self.api, big)
        for _ in range(write_policy.MAX_WRITES_PER_RUN):
            guard("POST", MRS, MR_BODY)
        with self.assertRaisesRegex(PublishError, "budget"):
            guard("POST", MRS, MR_BODY)

    def test_execute_routes_every_write_through_the_guard(self) -> None:
        import test_publish

        f = test_publish.Fixture()
        self.addCleanup(f.tmp.cleanup)
        api = test_publish.FakeGitLab()
        pkg, sha = f.package()
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=True)
        with (
            mock.patch.object(publish, "check_api", wraps=check_api) as api_check,
            mock.patch.object(publish, "check_push", wraps=check_push) as push_check,
        ):
            publish.run(args, api, str(f.root / "manifest.json"))
        self.assertEqual(len(api_check.call_args_list), len(api.calls))
        self.assertEqual(push_check.call_count, 1)
        self.assertEqual(f.remote_topic(), f.c2)
        self.assertEqual(
            api.writes(),
            [("POST", "/projects/11/merge_requests"), ("POST", NOTE)],
        )


if __name__ == "__main__":
    unittest.main()
