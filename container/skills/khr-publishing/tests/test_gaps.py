"""The publisher gaps: the request's to-do, reply packages, owed and rejection replies."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "khr-job-prep" / "scripts"))

import package_job
import publish
import reply
import write_policy
from khrjob import load_ste_checker, ste_findings
from publish import PublishError, WriteGuard
from test_publish import ME, FakeGitLab, Fixture, retar

HANDOVER = (
    HERE.parents[1] / "khr-intake" / "tests" / "fixtures" / "producer-manifest.json"
)
NOTE_ID = 40
REFUSED = (PublishError, write_policy.WriteRefused)


class GapLab(FakeGitLab):
    """FakeGitLab plus to-dos, single notes and the handover fixture's projects."""

    def __init__(self, me: int = ME) -> None:
        super().__init__()
        self.me = me
        self.todos = [
            self.todo(1, 7, "Issue", 5, NOTE_ID),
            self.todo(2, 7, "Issue", 5, 41),  # another request on the same issue
        ]
        self.done: list[int] = []
        self.discussion: dict[str, list[dict]] = {}  # discussion id -> notes
        self.trigger: dict[str, list[int]] = {}  # discussion id -> request note ids
        self.fail_posts: list[Exception] = []

    @staticmethod
    def todo(tid: int, pid: int, ttype: str, iid: int, nid: int) -> dict:
        coll = "issues" if ttype == "Issue" else "merge_requests"
        return {
            "id": tid,
            "project": {"id": pid},
            "target_type": ttype,
            "target": {"iid": iid},
            "target_url": f"https://gl.invalid/p/-/{coll}/{iid}#note_{nid}",
        }

    def __call__(self, method: str, path: str, body: dict | None) -> object:
        bare = path.split("?")[0]
        parts = bare.strip("/").split("/")
        if method == "GET" and bare == "/user":
            self.calls.append((method, path, body))
            return {"id": self.me}
        if method == "GET" and bare == "/todos":
            self.calls.append((method, path, body))
            if "page=1" not in path:
                return []
            return [t for t in self.todos if t["id"] not in self.done]
        if method == "POST" and len(parts) == 3 and parts[0] == "todos":
            self.calls.append((method, path, body))
            self.done.append(int(parts[1]))
            return {"id": int(parts[1]), "state": "done"}
        if method == "GET" and len(parts) == 2 and parts[1] in ("101", "202"):
            self.calls.append((method, path, body))
            return {"id": int(parts[1]), "visibility": self.visibility}
        if method == "GET" and len(parts) == 4 and parts[0] == "projects":
            self.calls.append((method, path, body))
            return {"iid": int(parts[3])}
        if method == "GET" and len(parts) == 5 and parts[4] == "discussions":
            self.calls.append((method, path, body))
            if "page=1" not in path:
                return []
            ids = sorted(set(self.trigger) | set(self.discussion))
            return [{"id": d, "notes": self.thread(d)} for d in ids]
        if len(parts) >= 6 and parts[4] == "discussions":
            self.calls.append((method, path, body))
            notes = self.discussion.setdefault(parts[5], [])
            if method == "GET" and len(parts) == 6:
                return {"id": parts[5], "notes": self.thread(parts[5])}
            if method == "POST" and len(parts) == 7:
                notes.append({"body": body["body"], "author": {"id": self.me}})
                return {"id": 900 + len(notes)}
        if method == "POST" and bare.endswith("/notes") and self.fail_posts:
            self.calls.append((method, path, body))
            raise self.fail_posts.pop(0)
        if method == "GET" and len(parts) == 6 and parts[4] == "notes":
            self.calls.append((method, path, body))
            return {"id": int(parts[5])}
        return super().__call__(method, path, body)

    def thread(self, d: str) -> list[dict]:
        triggers = [{"id": n, "body": "@bot x"} for n in self.trigger.get(d, [])]
        return triggers + list(self.discussion.get(d, []))

    def note_posts(self) -> list[str]:
        return [p for m, p in self.writes() if p.endswith("/notes")]


HANDOVER_DOC = json.loads(HANDOVER.read_text())
MR_JOB = HANDOVER_DOC["pendingReplies"][0]["jobId"]
DISC = MR_JOB.split(":")[4]
MR_DISC_NOTES = f"/projects/101/merge_requests/12/discussions/{DISC}/notes"


class MarkTodoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.f = Fixture()
        self.api = GapLab()
        self.root = Path(self.f.manifest["publishRoot"])
        self.root.mkdir(parents=True)
        self.note = {"projectId": 7, "kind": "issue", "iid": 5, "noteId": NOTE_ID}

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def guard(self) -> WriteGuard:
        return WriteGuard(
            self.api, {"mergeRequests": [], "pushes": [], "note": self.note}
        )

    def test_marks_only_the_requests_own_todo(self) -> None:
        self.assertEqual(
            publish.mark_todo(self.guard(), self.root, "k", self.note), {"todo": 1}
        )
        self.assertEqual(self.api.writes(), [("POST", "/todos/1/mark_as_done")])
        self.assertEqual(self.api.done, [1])

    def test_no_note_id_no_todo(self) -> None:
        note = {k: v for k, v in self.note.items() if k != "noteId"}
        self.assertEqual(
            publish.mark_todo(self.guard(), self.root, "k", note), {"todo": None}
        )
        self.assertEqual(self.api.calls, [])

    def test_ambiguous_or_missing_todo_is_left_alone(self) -> None:
        self.api.todos.append(GapLab.todo(3, 7, "Issue", 5, NOTE_ID))
        got = publish.mark_todo(self.guard(), self.root, "k", self.note)
        self.assertEqual(got, {"todo": None, "todoFound": 2})
        self.api.todos = []
        got = publish.mark_todo(self.guard(), self.root, "k", self.note)
        self.assertEqual(got, {"todo": None, "todoFound": 0})
        self.assertEqual(self.api.writes(), [])

    def test_a_failure_is_reported_not_raised(self) -> None:
        def broken(method: str, path: str, body: dict | None) -> object:
            raise PublishError("GitLab GET /todos -> 500")

        g = WriteGuard(broken, {"mergeRequests": [], "pushes": [], "note": self.note})
        self.assertIn(
            "500", publish.mark_todo(g, self.root, "k", self.note)["todoError"]
        )

    def test_guard_allows_only_the_found_todo_once(self) -> None:
        g = self.guard()
        with self.assertRaises(REFUSED):
            g("POST", "/todos/2/mark_as_done", None)
        g.allow_todo(2)
        g("POST", "/todos/2/mark_as_done", None)
        with self.assertRaises(REFUSED):
            g("POST", "/todos/2/mark_as_done", None)
        for bad in ("/todos/mark_as_done", "/todos/2/mark_as_done?x=1"):
            with self.assertRaises(REFUSED):
                g("POST", bad, None)
        with self.assertRaises(REFUSED):
            g.allow_todo(True)  # type: ignore[arg-type]

    def test_publish_marks_the_todo_after_the_note(self) -> None:
        pkg, sha = self.f.package()
        job = self.f.root / "jobs" / "job-1"
        req = json.loads((job / "request.json").read_text())
        (job / "request.json").write_text(json.dumps({**req, "note_id": NOTE_ID}))
        pkg, sha = package_job.package(job)
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=True)
        result = publish.run(args, self.api, str(self.f.root / "manifest.json"))
        self.assertEqual(result["todo"], 1)
        self.assertEqual(
            self.api.writes(),
            [
                ("POST", "/projects/11/merge_requests"),
                ("POST", "/projects/7/issues/5/notes"),
                ("POST", "/todos/1/mark_as_done"),
            ],
        )


class ReplyPackageTest(unittest.TestCase):
    NOTE = "**Job status:** no-change\n\nThe job made no change. The file is correct.\n"

    def setUp(self) -> None:
        self.f = Fixture()
        self.api = GapLab()
        self.job = self.f.root / "jobs" / "job-1"

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def package(self, status: str = "no-change", note: str | None = None, **req):
        result = self.job / "result"
        result.mkdir(parents=True, exist_ok=True)
        (self.job / "outcome.json").write_text(
            json.dumps({"job": "job-1", "status": status, "repositories": []})
        )
        (self.job / "request.json").write_text(
            json.dumps(
                {"project_id": 7, "kind": "issue", "iid": 5, "note_id": NOTE_ID, **req}
            )
        )
        (result / "note.md").write_text(
            note if note is not None else self.NOTE.replace("no-change", status)
        )
        return package_job.package(self.job, reply=True)

    def run_(self, pkg: Path, sha: str, execute: bool = True) -> dict:
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=execute)
        return publish.run_reply(args, self.api, str(self.f.root / "manifest.json"))

    def test_package_holds_no_bundles(self) -> None:
        pkg, _ = self.package()
        self.assertEqual(pkg.name, "reply-job-1.tar")
        import tarfile

        with tarfile.open(pkg) as tar:
            self.assertEqual(
                tar.getnames(), ["note.md", "outcome.json", "request.json"]
            )
        with self.assertRaises(LookupError):
            self.package(status="complete")

    def test_reply_posts_once_and_marks_the_todo(self) -> None:
        pkg, sha = self.package()
        dry = self.run_(pkg, sha, execute=False)
        self.assertEqual((dry["status"], self.api.writes()), ("verified", []))
        got = self.run_(pkg, sha)
        self.assertEqual((got["status"], got["todo"]), ("replied", 1))
        self.assertEqual(
            self.api.writes(),
            [("POST", "/projects/7/issues/5/notes"), ("POST", "/todos/1/mark_as_done")],
        )
        body = self.api.notes[0]["body"]
        self.assertTrue(body.startswith("**Job status:** no-change"))
        self.assertRegex(body.rstrip(), r"<!-- khr-reply:[0-9a-f]{32} -->$")
        self.assertTrue(self.run_(pkg, sha)["repeat"])
        self.assertEqual(len(self.api.writes()), 2)

    def test_marker_on_the_thread_stops_a_second_note(self) -> None:
        pkg, sha = self.package()
        self.run_(pkg, sha)
        (Path(self.f.manifest["publishRoot"]) / "publish-log.jsonl").unlink()
        self.assertTrue(self.run_(pkg, sha)["repeatNote"])
        self.assertEqual(len(self.api.note_posts()), 1)

    def test_switch_off_writes_nothing(self) -> None:
        self.f.manifest["publishEnabled"] = False
        self.f.write_manifest()
        pkg, sha = self.package()
        self.assertIn("not enabled", self.run_(pkg, sha)["reason"])
        self.assertEqual(self.api.writes(), [])

    def test_refusals(self) -> None:
        cases = [
            (
                {"note": "**Job status:** complete\n\nThe job made no change.\n"},
                "does not state",
            ),
            (
                {"note": self.NOTE + "\nIt utilizes a very nice approach.\n"},
                "ASD-STE100",
            ),
        ]
        for kw, needle in cases:
            pkg, sha = self.package(**kw)
            with self.assertRaises(PublishError, msg=needle) as cm:
                self.run_(pkg, sha)
            self.assertIn(needle, str(cm.exception))
        pkg, sha = self.package(project_id=8)
        with self.assertRaises(PublishError):
            self.run_(pkg, sha)
        self.assertEqual(self.api.writes(), [])

    def test_bundles_and_publish_statuses_are_refused(self) -> None:
        pkg, sha = self.package()
        sha = retar(pkg, {"docs.bundle": b"x"})
        with self.assertRaises(PublishError):
            self.run_(pkg, sha)
        self.assertEqual(self.api.writes(), [])


class OwedAndRejectionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.f = Fixture()
        self.f.manifest["jobRepositories"].update({"101": ["docs"], "202": ["docs"]})
        self.f.write_manifest()
        self.api = GapLab(me=4242)
        self.handover = self.f.root / "khr-handover.json"
        shutil.copy(HANDOVER, self.handover)
        self.queue = self.f.root / "replies"
        self.queue.mkdir()

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def run_(self, cmd: str, execute: bool = True) -> dict:
        args = argparse.Namespace(
            cmd=cmd,
            handover=str(self.handover),
            queue=str(self.queue),
            execute=execute,
        )
        return reply.run(args, self.api, str(self.f.root / "manifest.json"))

    def test_templates_follow_ste(self) -> None:
        check = load_ste_checker()
        for label, text in {**reply.REJECTED, **reply.OWED}.items():
            self.assertEqual(ste_findings(check, label, text), [], label)

    def test_owed_replies_post_once_with_the_source_marker(self) -> None:
        dry = self.run_("owed", execute=False)
        self.assertEqual(self.api.writes(), [])
        self.assertFalse(dry["executed"])
        got = {
            (r["jobId"], r["kind"]): r["status"] for r in self.run_("owed")["replies"]
        }
        mr_job = HANDOVER_DOC["pendingReplies"][0]["jobId"]
        self.assertEqual(
            got,
            {
                (mr_job, "ack"): "replied",  # publish-pending: the job stopped
                ("demo-dep:p202:issue-note:6001", "ack"): "skipped",
                ("demo-dep:p202:issue-note:6001", "failed"): "replied",
            },
        )
        self.assertEqual(
            self.api.note_posts(),
            [MR_DISC_NOTES, "/projects/202/issues/3/notes"],
        )
        stopped = self.api.discussion[DISC][0]["body"]
        self.assertIn("stopped when the bot moved", stopped)
        # The abandoned job's terminal reply: the source's failed marker.
        self.assertTrue(stopped.rstrip().endswith(f"<!-- khrbot:failed:{MR_JOB} -->"))
        self.assertIn("failed", self.api.notes[0]["body"])
        self.run_("owed")
        self.assertEqual(len(self.api.note_posts()), 2)

    def test_owed_reply_the_source_already_posted_is_not_repeated(self) -> None:
        marker = HANDOVER_DOC["pendingReplies"][2]["marker"]
        self.api.notes.append({"body": f"done\n\n{marker}", "author": {"id": 4242}})
        self.run_("owed")
        self.assertEqual(self.api.note_posts(), [MR_DISC_NOTES])

    def test_owed_mr_marker_is_read_in_the_source_discussion(self) -> None:
        marker = f"<!-- khrbot:failed:{MR_JOB} -->"
        self.api.discussion[DISC] = [
            {"body": f"failed\n\n{marker}", "author": {"id": 4242}}
        ]
        self.run_("owed")
        self.assertEqual(self.api.note_posts(), ["/projects/202/issues/3/notes"])
        # The same marker outside the discussion does not count.
        self.api = GapLab(me=4242)
        self.api.notes.append({"body": f"x\n\n{marker}", "author": {"id": 4242}})
        shutil.rmtree(self.f.manifest["publishRoot"])
        self.run_("owed")
        self.assertIn(MR_DISC_NOTES, self.api.note_posts())

    def test_an_old_ack_does_not_hide_the_stopped_reply(self) -> None:
        ack = HANDOVER_DOC["pendingReplies"][0]["marker"]
        self.api.discussion[DISC] = [
            {"body": f"Running.\n\n{ack}", "author": {"id": 4242}}
        ]
        self.run_("owed")
        self.assertIn(MR_DISC_NOTES, self.api.note_posts())
        self.assertEqual(len(self.api.discussion[DISC]), 2)

    def test_guard_binds_the_discussion_path(self) -> None:
        note = {"projectId": 101, "kind": "mr", "iid": 12, "discussionId": DISC}
        plain = "/projects/101/merge_requests/12/notes"
        for path in (plain, MR_DISC_NOTES.replace(DISC, "ab" * 20)):
            g = WriteGuard(self.api, {"mergeRequests": [], "pushes": [], "note": note})
            with self.assertRaises(REFUSED):
                g("POST", path, {"body": "x"})
        g = WriteGuard(self.api, {"mergeRequests": [], "pushes": [], "note": note})
        g("POST", MR_DISC_NOTES, {"body": "x"})
        with self.assertRaises(REFUSED):
            g("POST", MR_DISC_NOTES, {"body": "x"})
        self.assertIsNotNone(
            write_policy.check_api("POST", MR_DISC_NOTES, {"body": "x"})
        )
        for bad in (
            "/projects/101/merge_requests/12/discussions/XYZ/notes",
            "/projects/101/issues/3/discussions/ab12/notes",
            f"{MR_DISC_NOTES}/5",
        ):
            with self.assertRaises(write_policy.WriteRefused, msg=bad):
                write_policy.check_api("POST", bad, {"body": "x"})

    def test_owed_refuses_another_account(self) -> None:
        self.api.me = 1
        with self.assertRaises(PublishError):
            self.run_("owed")
        self.assertEqual(self.api.writes(), [])

    def test_owed_outside_the_job_scope_is_refused(self) -> None:
        del self.f.manifest["jobRepositories"]["202"]
        self.f.write_manifest()
        out = {
            r["kind"]: r for r in self.run_("owed")["replies"] if "202" in r["jobId"]
        }
        self.assertEqual(out["failed"]["status"], "refused")

    def request(self, name: str, **over) -> None:
        doc = {
            "schema": "khr-reply-request/1",
            "projectId": 7,
            "noteableType": "issue",
            "noteableIid": 5,
            "noteId": NOTE_ID,
            "reason": "empty-command",
            **over,
        }
        (self.queue / name).write_text(json.dumps(doc))

    def test_rejection_replies_post_once_and_settle_the_queue(self) -> None:
        self.request("p7-n40.json")
        self.request("bad.json", reason="unauthorized")
        (self.queue / "junk.json").write_text("{")
        self.assertEqual(
            [r["status"] for r in self.run_("rejections", execute=False)["replies"]],
            ["refused", "refused", "verified"],
        )
        self.assertEqual(len(list(self.queue.glob("*.json"))), 3)
        got = {r["file"]: r["status"] for r in self.run_("rejections")["replies"]}
        self.assertEqual(
            got,
            {"p7-n40.json": "replied", "bad.json": "refused", "junk.json": "refused"},
        )
        self.assertEqual(
            self.api.writes(),
            [("POST", "/projects/7/issues/5/notes"), ("POST", "/todos/1/mark_as_done")],
        )
        self.assertIn("<!-- khr-reply:rejected:p7:n40 -->", self.api.notes[0]["body"])
        self.assertEqual(
            sorted(p.name for p in (self.queue / "done").iterdir()), ["p7-n40.json"]
        )
        self.assertEqual(len(list((self.queue / "refused").iterdir())), 2)
        # The same request queued again (a second intake) posts nothing.
        self.request("p7-n40.json")
        self.run_("rejections")
        self.assertEqual(len(self.api.note_posts()), 1)

    def test_temporary_failures_stay_queued(self) -> None:
        self.request("p7-n40.json")
        for exc in (
            publish.RetryablePublishError("GitLab POST /x -> 503"),
            publish.RetryablePublishError("GitLab POST unreachable: timeout"),
        ):
            self.api.fail_posts = [exc]
            out = self.run_("rejections")["replies"]
            self.assertEqual(out[0]["status"], "pending")
            self.assertTrue((self.queue / "p7-n40.json").exists())
            self.assertFalse((self.queue / "refused").exists())
        self.assertEqual(self.run_("rejections")["replies"][0]["status"], "replied")
        self.assertTrue((self.queue / "done" / "p7-n40.json").exists())
        self.assertEqual(len(self.api.notes), 1)

    def test_rejection_request_shape(self) -> None:
        good = json.loads(
            json.dumps(
                {
                    "schema": "khr-reply-request/1",
                    "projectId": 7,
                    "noteableType": "mr",
                    "noteableIid": 5,
                    "noteId": 9,
                    "reason": "unknown-model",
                }
            )
        )
        self.assertEqual(reply.parse_request(json.dumps(good).encode()), good)
        for over in (
            {"schema": "x"},
            {"noteableType": "Issue"},
            {"projectId": True},
            {"noteId": 0},
            {"reason": "deleted"},
            {"extra": 1},
        ):
            with self.assertRaises(PublishError, msg=over):
                reply.parse_request(json.dumps({**good, **over}).encode())

    def test_execute_needs_the_manifest_switch(self) -> None:
        self.f.manifest["publishEnabled"] = False
        self.f.write_manifest()
        self.request("p7-n40.json")
        out = self.run_("rejections")
        self.assertIn("not enabled", out["reason"])
        self.assertEqual(self.api.writes(), [])
        self.assertTrue((self.queue / "p7-n40.json").exists())


class DiscussionReplyTest(unittest.TestCase):
    """Every reply to an MR request goes into the request's discussion, as khrbot's."""

    def setUp(self) -> None:
        self.f = Fixture()
        self.api = GapLab()
        self.api.trigger = {"d1": [NOTE_ID], "d2": [77]}
        self.root = Path(self.f.manifest["publishRoot"])
        self.root.mkdir(parents=True)
        publish.append_log(self.root, {"kind": "mr", "projectId": 7, "iid": 3})
        self.job = self.f.root / "jobs" / "job-1"
        self.queue = self.f.root / "replies"
        self.queue.mkdir()

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def reply_package(self, **req) -> tuple[Path, str]:
        (self.job / "result").mkdir(parents=True, exist_ok=True)
        (self.job / "outcome.json").write_text(
            json.dumps({"job": "job-1", "status": "no-change", "repositories": []})
        )
        (self.job / "request.json").write_text(
            json.dumps(
                {"project_id": 7, "kind": "mr", "iid": 3, "note_id": NOTE_ID, **req}
            )
        )
        (self.job / "result" / "note.md").write_text(ReplyPackageTest.NOTE)
        return package_job.package(self.job, reply=True)

    def reply(self, pkg: Path, sha: str) -> dict:
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=True)
        return publish.run_reply(args, self.api, str(self.f.root / "manifest.json"))

    def test_no_change_reply_goes_into_the_discussion(self) -> None:
        for req in ({}, {"discussion_id": "d1"}):
            self.api.discussion.clear()
            shutil.rmtree(self.root / "jobs", ignore_errors=True)
            (self.root / "publish-log.jsonl").write_text(
                json.dumps({"kind": "mr", "projectId": 7, "iid": 3}) + "\n"
            )
            pkg, sha = self.reply_package(**req)
            self.assertEqual(self.reply(pkg, sha)["status"], "replied")
            self.assertEqual(len(self.api.discussion["d1"]), 1, req)
        self.assertEqual(
            self.api.note_posts(),
            ["/projects/7/merge_requests/3/discussions/d1/notes"] * 2,
        )

    def test_package_keeps_the_mr_discussion_only(self) -> None:
        import tarfile

        pkg, _ = self.reply_package(discussion_id="d1")
        with tarfile.open(pkg) as tar:
            req = json.loads(tar.extractfile("request.json").read())
        self.assertEqual(req["discussion_id"], "d1")
        with self.assertRaises(PublishError):
            publish.note_target({**req, "kind": "issue"})
        with self.assertRaises(PublishError):
            publish.note_target({**req, "discussion_id": "../x"})

    def test_a_wrong_or_unknown_discussion_is_refused(self) -> None:
        for trigger, req in (
            ({"d2": [77]}, {}),  # no discussion holds the note
            ({"d1": [NOTE_ID], "d2": [NOTE_ID]}, {}),  # more than one
            ({"d1": [NOTE_ID]}, {"discussion_id": "d2"}),  # not the given one
        ):
            self.api.trigger = trigger
            pkg, sha = self.reply_package(**req)
            with self.assertRaises(PublishError, msg=str(trigger)):
                self.reply(pkg, sha)
        self.assertEqual(self.api.writes(), [])

    def test_mr_rejection_reply_goes_into_the_discussion(self) -> None:
        doc = {
            "schema": "khr-reply-request/1",
            "projectId": 7,
            "noteableType": "mr",
            "noteableIid": 3,
            "noteId": NOTE_ID,
            "reason": "empty-command",
        }
        (self.queue / "p7-n40.json").write_text(json.dumps(doc))
        (self.queue / "p7-n77.json").write_text(json.dumps({**doc, "noteId": 99}))
        args = argparse.Namespace(cmd="rejections", queue=str(self.queue), execute=True)
        out = reply.run(args, self.api, str(self.f.root / "manifest.json"))
        got = {r["file"]: r["status"] for r in out["replies"]}
        self.assertEqual(got, {"p7-n40.json": "replied", "p7-n77.json": "refused"})
        self.assertEqual(
            self.api.note_posts(), ["/projects/7/merge_requests/3/discussions/d1/notes"]
        )

    def test_publish_note_on_an_mr_goes_into_the_discussion(self) -> None:
        pkg, _ = self.f.package()
        req = {"project_id": 7, "kind": "mr", "iid": 3, "note_id": NOTE_ID}
        sha = retar(pkg, {"request.json": json.dumps(req).encode()})
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=True)
        publish.run(args, self.api, str(self.f.root / "manifest.json"))
        self.assertEqual(
            self.api.note_posts(), ["/projects/7/merge_requests/3/discussions/d1/notes"]
        )
        self.assertIn("<!-- khr-publish:", self.api.discussion["d1"][0]["body"])


class RetryableErrorTest(unittest.TestCase):
    def call(self, exc: Exception) -> Exception:
        api = publish.gitlab_api("https://gl.invalid")
        with mock.patch("urllib.request.urlopen", side_effect=exc):
            try:
                api("POST", "/projects/7/issues/5/notes", {"body": "x"})
            except PublishError as err:
                return err
        raise AssertionError("no error")

    def http(self, code: int) -> Exception:
        return urllib.error.HTTPError("https://gl.invalid", code, "x", None, None)

    def test_429_5xx_and_unreachable_are_retryable(self) -> None:
        for exc in (self.http(429), self.http(502), urllib.error.URLError("down")):
            self.assertIsInstance(self.call(exc), publish.RetryablePublishError)
        for code in (400, 403, 404, 409):
            err = self.call(self.http(code))
            self.assertNotIsInstance(err, publish.RetryablePublishError, code)


if __name__ == "__main__":
    unittest.main()
