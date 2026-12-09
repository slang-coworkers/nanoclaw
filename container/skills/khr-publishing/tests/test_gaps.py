"""The publisher gaps: the request's to-do, reply packages, owed and rejection replies, status notes."""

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
import status_note
import write_policy
from khrjob import load_ste_checker, reply_header, ste_findings
from publish import PublishError, WriteGuard
from test_publish import ME, FakeGitLab, Fixture, retar

HANDOVER = (
    HERE.parents[1] / "khr-intake" / "tests" / "fixtures" / "producer-manifest.json"
)
NOTE_ID = 40
#: The body of a no-change finish note, after its first line.
NO_CHANGE = "\n\nThe job made no change. The file is correct.\n"


def reply_note(request: dict, status: str = "no-change") -> str:
    """A reply package's note.md: the source bot's first line for the request."""
    return reply_header(request, status) + NO_CHANGE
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
        self.awards: dict[str, list[dict]] = {}  # award_emoji path -> awards
        self.fail_awards: list[Exception] = []
        self.fail_edits: list[Exception] = []
        self.next_id = 500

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
        if bare.endswith("/award_emoji"):
            self.calls.append((method, path, body))
            awards = self.awards.setdefault(bare, [])
            if method == "GET":
                return list(awards) if "page=1" in path else []
            if self.fail_awards:
                raise self.fail_awards.pop(0)
            awards.append({"name": body["name"], "user": {"id": self.me}})
            return awards[-1]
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
            return {"iid": int(parts[3]), "title": "Add the enum"}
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
                return self.add(notes, body["body"])
        if method == "POST" and bare.endswith("/notes") and self.fail_posts:
            self.calls.append((method, path, body))
            raise self.fail_posts.pop(0)
        if method == "POST" and bare.endswith("/notes"):
            self.calls.append((method, path, body))
            return self.add(self.notes, body["body"])
        if method in ("GET", "PUT") and len(parts) == 6 and parts[4] == "notes":
            self.calls.append((method, path, body))
            found = self.find_note(int(parts[5]))
            if method == "GET":
                # A note the fake does not hold is the request's own note.
                return dict(found) if found else {"id": int(parts[5])}
            if self.fail_edits:
                raise self.fail_edits.pop(0)
            if found is None:
                raise PublishError(f"GitLab PUT {bare} -> 404")
            found["body"] = body["body"]
            return dict(found)
        return super().__call__(method, path, body)

    def add(self, notes: list[dict], body: str) -> dict:
        self.next_id += 1
        notes.append({"id": self.next_id, "body": body, "author": {"id": self.me}})
        return {"id": self.next_id}

    def find_note(self, note_id: int) -> dict | None:
        everything = self.notes + [n for d in self.discussion.values() for n in d]
        return next((n for n in everything if n.get("id") == note_id), None)

    def edits(self) -> list[str]:
        return [p for m, p in self.writes() if m == "PUT"]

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


REPLY_REQUEST = {"project_id": 7, "kind": "issue", "iid": 5, "note_id": NOTE_ID}


class ReplyPackageTest(unittest.TestCase):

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
        (self.job / "request.json").write_text(json.dumps({**REPLY_REQUEST, **req}))
        (result / "note.md").write_text(
            note if note is not None else reply_note({**REPLY_REQUEST, **req}, status)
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
        self.assertTrue(body.startswith("khrbot job `p7-i5-note-40` completed.\n"))
        self.assertTrue(
            body.rstrip().endswith(
                "<!-- khrbot:complete:khrbot-production:p7:issue-note:40 -->"
            )
        )
        self.assertTrue(self.run_(pkg, sha)["repeat"])
        self.assertEqual(len(self.api.writes()), 2)

    def test_marker_on_the_thread_stops_a_second_note(self) -> None:
        pkg, sha = self.package()
        self.run_(pkg, sha)
        (Path(self.f.manifest["publishRoot"]) / "publish-log.jsonl").unlink()
        self.assertTrue(self.run_(pkg, sha)["repeatNote"])
        self.assertEqual(len(self.api.note_posts()), 1)

    def test_reply_kind_follows_the_outcome(self) -> None:
        for status, first, kind in (
            ("blocked", "failed before completion:", "failed"),
            ("complete-with-incidents", "failed before completion:", "failed"),
            ("rejected", "failed before completion:", "rejected"),
        ):
            with self.subTest(status=status):
                self.api.notes.clear()
                (Path(self.f.manifest["publishRoot"]) / "publish-log.jsonl").unlink(
                    missing_ok=True
                )
                pkg, sha = self.package(status=status)
                self.assertEqual(self.run_(pkg, sha)["status"], "replied")
                body = self.api.notes[-1]["body"].rstrip()
                self.assertTrue(body.startswith(f"khrbot job `p7-i5-note-40` {first}\n"))
                self.assertTrue(
                    body.endswith(
                        f"<!-- khrbot:{kind}:khrbot-production:p7:issue-note:40 -->"
                    )
                )

    def test_source_bots_reply_counts_as_the_answer(self) -> None:
        # The source bot already answered (same account, same key, another kind):
        # no second terminal reply; the to-do is still done, and the status note
        # shows the answer on the thread.
        self.api.notes.append(
            {
                "body": "khrbot job `p7-i5-note-40` failed before completion:\n\nx\n\n"
                "<!-- khrbot:failed:khrbot-production:p7:issue-note:40 -->",
                "author": {"id": ME},
            }
        )
        pkg, sha = self.package()
        got = self.run_(pkg, sha)
        self.assertEqual(
            (got["status"], got["repeatNote"], got["answeredAs"]),
            ("replied", True, "failed"),
        )
        self.assertEqual(self.api.note_posts(), [])
        self.assertEqual(self.api.writes(), [("POST", "/todos/1/mark_as_done")])
        log = publish.read_log(Path(self.f.manifest["publishRoot"]))
        self.assertEqual(
            [e["state"] for e in log if e.get("kind") == "final"], ["failed"]
        )

    def test_switch_off_writes_nothing(self) -> None:
        self.f.manifest["publishEnabled"] = False
        self.f.write_manifest()
        pkg, sha = self.package()
        self.assertIn("not enabled", self.run_(pkg, sha)["reason"])
        self.assertEqual(self.api.writes(), [])

    def test_refusals(self) -> None:
        cases = [
            (
                {"note": reply_note(REPLY_REQUEST, "blocked")},
                "does not state",
            ),
            (
                {"note": "**Job status:** no-change" + NO_CHANGE},
                "does not state",
            ),
            (
                {"note": reply_note({**REPLY_REQUEST, "note_id": 41})},
                "does not state",
            ),
            (
                {"note": reply_note(REPLY_REQUEST) + "\nIt utilizes a very nice approach.\n"},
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
        for label, text in {
            **reply.REJECTED,
            **reply.OWED,
            reply.STALLED_REASON: reply.STALLED,
        }.items():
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

    def test_owed_takes_over_the_source_status_notes(self) -> None:
        # A done request whose last status edit the source did not deliver.
        done_job = "demo-dep:p101:issue-note:5001"
        doc = json.loads(self.handover.read_text())
        doc["pendingReplies"].insert(
            0,
            {
                "jobId": done_job,
                "marker": f"<!-- khrbot:ack:{done_job} -->",
                "noteableIid": 7,
                "noteableType": "Issue",
                "projectId": 101,
            },
        )
        self.handover.write_text(json.dumps(doc))
        self.api.notes.append(
            {
                "id": 8001,
                "body": status_body("p101-i7-note-5001", "running", done_job),
                "author": {"id": 4242},
            }
        )
        self.api.discussion[DISC] = [
            {
                "id": 8002,
                "body": status_body("p101-i12-mr-note-5002", "running", MR_JOB),
                "author": {"id": 4242},
            }
        ]
        out = self.run_("owed")
        got = {(r["jobId"], r["kind"]): r for r in out["replies"]}
        self.assertEqual(got[(done_job, "ack")]["status"], "adopted")
        self.assertEqual(got[(MR_JOB, "ack")]["status"], "replied")  # stopped
        self.assertEqual(got[(MR_JOB, "ack")]["statusNote"]["status"], "adopted")
        self.assertEqual(
            sorted(self.api.edits()),
            [
                "/projects/101/issues/7/notes/8001",
                "/projects/101/merge_requests/12/notes/8002",
            ],
        )
        self.assertIn("Job status: complete\n", self.api.notes[0]["body"])
        self.assertIn("Job status: failed\n", self.api.discussion[DISC][0]["body"])
        self.assertTrue(
            self.api.discussion[DISC][0]["body"].endswith(
                f"<!-- khrbot:ack:{MR_JOB} -->"
            )
        )
        # Never a second ack note for the same request, and no edit twice.
        self.run_("owed")
        self.assertEqual(len(self.api.edits()), 2)
        self.assertFalse(
            any("Job status:" in n["body"] for n in self.api.notes[1:]),
        )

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


ISSUE_AWARDS = f"/projects/7/issues/5/notes/{NOTE_ID}/award_emoji"
ISSUE_KEY = f"khrbot-production:p7:issue-note:{NOTE_ID}"


def status_body(short: str, state: str, key: str) -> str:
    """The source bot's status note, byte for byte."""
    return (
        f"khrbot accepted this request as `{short}`.\n\n"
        f"Job status: {state}\n\n<!-- khrbot:ack:{key} -->"
    )


def issue_status(state: str) -> str:
    return status_body(f"p7-i5-note-{NOTE_ID}", state, ISSUE_KEY)


class AckTest(unittest.TestCase):
    """The acknowledgement of a started request, in the install's ackStyle, once.

    The note form is the source bot's status note, edited as the job moves on.
    """

    def setUp(self) -> None:
        self.f = Fixture()
        self.api = GapLab()
        self.queue = self.f.root / "replies"
        self.queue.mkdir()
        self.root = Path(self.f.manifest["publishRoot"])

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def style(self, style: str) -> None:
        self.f.manifest["ackStyle"] = style
        self.f.write_manifest()

    def queue_ack(
        self, note_id: int = NOTE_ID, reason: str = "accepted", **over
    ) -> None:
        doc = {
            "schema": "khr-reply-request/1",
            "projectId": 7,
            "noteableType": "issue",
            "noteableIid": 5,
            "noteId": note_id,
            "reason": reason,
            **over,
        }
        name = "ack" if reason == "accepted" else reason
        (self.queue / f"p7-n{note_id}-{name}.json").write_text(json.dumps(doc))

    def run_all(self, execute: bool = True) -> dict:
        args = argparse.Namespace(
            cmd="rejections", queue=str(self.queue), execute=execute
        )
        return reply.run(args, self.api, str(self.f.root / "manifest.json"))

    def run_(self, execute: bool = True) -> list[dict]:
        return self.run_all(execute)["replies"]

    def test_template_follows_ste_and_the_edit_shape(self) -> None:
        check = load_ste_checker()
        for kind, extra in (("issue", {}), ("mr", {"discussionId": "d1"})):
            note = {"projectId": 7, "kind": kind, "iid": 5, "noteId": NOTE_ID, **extra}
            key = status_note.source_key("khrbot-production", note)
            for state in status_note.RANK:
                text = status_note.text(note, state)
                self.assertEqual(ste_findings(check, "ack", text), [], (kind, state))
                body = status_note.render(note, key, state)
                self.assertIsNotNone(write_policy.STATUS_NOTE.fullmatch(body))
        self.assertEqual(
            status_note.render(
                {"projectId": 7, "kind": "issue", "iid": 5, "noteId": NOTE_ID},
                ISSUE_KEY,
                "queued",
            ),
            issue_status("queued"),
        )

    def test_note_is_the_default_and_posts_once(self) -> None:
        self.queue_ack()
        self.assertEqual(self.run_(execute=False)[0]["status"], "verified")
        self.assertEqual(self.api.writes(), [])
        out = self.run_()
        self.assertEqual((out[0]["status"], out[0]["style"]), ("acknowledged", "note"))
        self.assertEqual(
            self.api.writes(),
            [("POST", "/projects/7/issues/5/notes"), ("POST", "/todos/1/mark_as_done")],
        )
        self.assertEqual(self.api.notes[0]["body"], issue_status("queued"))
        self.assertTrue((self.queue / "done" / "p7-n40-ack.json").exists())
        # Queued again (an intake restart) or a new publisher journal: no repeat.
        self.queue_ack()
        self.run_()
        shutil.rmtree(self.root)
        self.queue_ack()
        self.assertTrue(self.run_()[0]["note"]["adopted"])
        self.assertEqual(len(self.api.note_posts()), 1)
        self.assertEqual(self.api.edits(), [])

    def test_status_moves_forward_by_editing_the_same_note(self) -> None:
        self.queue_ack()
        self.run_()
        sid = self.api.notes[0]["id"]
        path = f"/projects/7/issues/5/notes/{sid}"
        self.queue_ack(reason="running")
        out = self.run_all()
        self.assertEqual(out["replies"][0]["status"], "recorded")
        self.assertEqual(out["statusNotes"][0]["status"], "edited")
        self.assertEqual(self.api.edits(), [path])
        self.assertEqual(self.api.notes[0]["body"], issue_status("running"))
        publish.log_final(self.root, {"projectId": 7, "noteId": NOTE_ID}, "complete")
        self.run_()
        self.assertEqual(self.api.edits(), [path, path])
        self.assertEqual(self.api.notes[0]["body"], issue_status("complete"))
        # Never back, never again.
        self.queue_ack(reason="running")
        self.queue_ack()
        self.run_()
        self.assertEqual(self.api.edits(), [path, path])
        self.assertEqual(len(self.api.note_posts()), 1)

    def test_running_before_the_ack_posts_at_running(self) -> None:
        self.queue_ack(reason="running")
        self.assertEqual(self.run_()[0]["status"], "recorded")
        self.assertEqual(self.api.writes(), [])
        self.queue_ack()
        self.run_()
        self.assertEqual(self.api.notes[0]["body"], issue_status("running"))
        self.assertEqual(self.api.edits(), [])

    def test_edits_only_its_own_marked_status_note(self) -> None:
        for change in (
            {"author": {"id": ME + 1}},
            {"body": issue_status("queued").replace(ISSUE_KEY, ISSUE_KEY + "1")},
            {"body": issue_status("queued").replace("khrbot accepted", "Accepted")},
            {"body": issue_status("queued") + "\n\n/close"},
        ):
            self.api = GapLab()
            shutil.rmtree(self.root, ignore_errors=True)
            self.queue_ack()
            self.run_()
            self.api.notes[0].update(change)
            self.queue_ack(reason="running")
            out = self.run_all()["statusNotes"]
            self.assertEqual(out[0]["status"], "refused", change)
            self.assertEqual(self.api.edits(), [], change)
            self.assertEqual(self.run_all()["statusNotes"], [], change)

    def test_an_interrupted_adoption_never_moves_back(self) -> None:
        # A note already at "running" is adopted, and the run stops before it
        # journals what the note shows: the queued ack must not move it back.
        self.api.notes.append(
            {"id": 8001, "body": issue_status("running"), "author": {"id": ME}}
        )
        target = {"projectId": 7, "kind": "issue", "iid": 5, "noteId": NOTE_ID}
        self.root.mkdir(parents=True)
        status_note.adopt(self.root, target, ISSUE_KEY, 8001)
        self.queue_ack()
        self.run_()
        self.assertEqual(self.api.edits(), [])
        self.assertEqual(self.api.notes[0]["body"], issue_status("running"))

    def test_a_note_posted_before_an_interruption_still_ends(self) -> None:
        # The note is on GitLab but not journaled; then the final reply.
        self.api.notes.append(
            {"id": 8001, "body": issue_status("queued"), "author": {"id": ME}}
        )
        self.root.mkdir(parents=True)
        publish.log_final(self.root, {"projectId": 7, "noteId": NOTE_ID}, "complete")
        self.queue_ack()
        out = self.run_()[0]
        self.assertEqual(out["status"], "skipped")
        self.assertEqual(out["note"]["statusNote"], 8001)
        self.assertEqual(self.api.note_posts(), [])
        self.assertEqual(self.api.notes[0]["body"], issue_status("complete"))

    def test_a_temporary_edit_failure_is_tried_again(self) -> None:
        self.queue_ack()
        self.run_()
        self.api.fail_edits = [publish.RetryablePublishError("GitLab PUT x -> 503")]
        self.queue_ack(reason="running")
        self.assertEqual(self.run_all()["statusNotes"][0]["status"], "pending")
        self.assertEqual(self.run_all()["statusNotes"][0]["status"], "edited")
        self.assertEqual(self.api.notes[0]["body"], issue_status("running"))

    def test_deployment_id_is_install_config(self) -> None:
        self.f.manifest["deploymentId"] = "other-dep"
        self.f.write_manifest()
        self.queue_ack()
        self.run_()
        self.assertTrue(
            self.api.notes[0]["body"].endswith(
                f"<!-- khrbot:ack:other-dep:p7:issue-note:{NOTE_ID} -->"
            )
        )
        for bad in ("", "a b", "x" * 65, 3):
            self.f.manifest["deploymentId"] = bad
            self.f.write_manifest()
            with self.assertRaises(PublishError, msg=repr(bad)):
                self.run_()

    def test_the_source_bots_status_note_is_adopted(self) -> None:
        self.api.notes += [
            {"id": 7001, "body": issue_status("queued"), "author": {"id": ME + 1}},
            {"id": 8001, "body": issue_status("queued"), "author": {"id": ME}},
        ]
        self.queue_ack()
        out = self.run_()[0]["note"]
        self.assertEqual((out["statusNote"], out["adopted"]), (8001, True))
        self.assertEqual(self.api.note_posts(), [])
        publish.log_final(self.root, {"projectId": 7, "noteId": NOTE_ID}, "failed")
        self.run_()
        self.assertEqual(self.api.edits(), ["/projects/7/issues/5/notes/8001"])
        self.assertEqual(self.api.notes[1]["body"], issue_status("failed"))
        self.assertEqual(self.api.notes[0]["body"], issue_status("queued"))

    def test_emoji_style_awards_eyes_once(self) -> None:
        self.style("emoji")
        self.queue_ack()
        out = self.run_()
        self.assertEqual(out[0]["status"], "acknowledged")
        self.assertEqual(
            self.api.writes(),
            [("POST", ISSUE_AWARDS), ("POST", "/todos/1/mark_as_done")],
        )
        self.assertEqual(
            self.api.awards[ISSUE_AWARDS], [{"name": "eyes", "user": {"id": ME}}]
        )
        self.assertEqual(self.api.note_posts(), [])
        shutil.rmtree(self.root)  # a lost journal: the award list still stops a repeat
        self.queue_ack()
        self.assertTrue(self.run_()[0]["emoji"]["repeatAward"])
        self.assertEqual(len(self.api.awards[ISSUE_AWARDS]), 1)

    def test_eyes_from_someone_else_does_not_count(self) -> None:
        self.style("emoji")
        self.api.awards[ISSUE_AWARDS] = [{"name": "eyes", "user": {"id": ME + 1}}]
        self.queue_ack()
        self.run_()
        self.assertIn(("POST", ISSUE_AWARDS), self.api.writes())

    def test_a_409_counts_as_awarded(self) -> None:
        self.style("emoji")
        self.api.fail_awards = [publish.ConflictPublishError("GitLab POST x -> 409")]
        self.queue_ack()
        out = self.run_()
        self.assertEqual(out[0]["status"], "acknowledged")
        self.assertTrue(out[0]["emoji"]["repeatAward"])
        self.assertTrue((self.queue / "done" / "p7-n40-ack.json").exists())

    def test_a_temporary_award_failure_stays_queued(self) -> None:
        self.style("emoji")
        self.api.fail_awards = [publish.RetryablePublishError("GitLab POST x -> 503")]
        self.queue_ack()
        self.assertEqual(self.run_()[0]["status"], "pending")
        self.assertTrue((self.queue / "p7-n40-ack.json").exists())
        self.assertEqual(self.run_()[0]["status"], "acknowledged")

    def test_note_and_emoji(self) -> None:
        self.style("note+emoji")
        self.queue_ack()
        self.run_()
        self.assertEqual(
            self.api.writes(),
            [
                ("POST", "/projects/7/issues/5/notes"),
                ("POST", "/todos/1/mark_as_done"),
                ("POST", ISSUE_AWARDS),
            ],
        )

    def test_skipped_when_the_final_reply_is_already_posted(self) -> None:
        self.root.mkdir(parents=True)
        publish.log_final(self.root, {"projectId": 7, "noteId": NOTE_ID}, "complete")
        for style in reply.ACK_STYLES:
            self.style(style)
            self.queue_ack()
            out = self.run_()
            self.assertEqual(out[0]["status"], "skipped", style)
        self.assertEqual(self.api.writes(), [])
        self.assertTrue((self.queue / "done" / "p7-n40-ack.json").exists())

    def test_unknown_style_refuses_the_run(self) -> None:
        for bad in ("", "Note", "thumbsup", "emoji+note", 1):
            self.style(bad)
            self.queue_ack()
            with self.assertRaises(PublishError, msg=repr(bad)):
                self.run_()
        self.assertEqual(self.api.writes(), [])

    def test_outside_the_job_scope_is_refused(self) -> None:
        self.style("emoji")
        self.queue_ack(projectId=99)
        self.assertEqual(self.run_()[0]["status"], "refused")
        self.assertEqual(self.api.writes(), [])

    def test_award_guard(self) -> None:
        note = {"projectId": 7, "kind": "issue", "iid": 5, "noteId": NOTE_ID}
        g = WriteGuard(self.api)
        with self.assertRaises(REFUSED):
            g("POST", ISSUE_AWARDS, {"name": "eyes"})  # not allowed yet
        self.assertEqual(g.allow_award(note), ISSUE_AWARDS)
        with self.assertRaises(REFUSED):
            g("POST", ISSUE_AWARDS.replace("/40/", "/41/"), {"name": "eyes"})
        with self.assertRaises(REFUSED):
            g("POST", ISSUE_AWARDS, {"name": "thumbsup"})
        with self.assertRaises(REFUSED):
            g("POST", "/projects/7/issues/5/notes", {"body": "x"})  # no note
        g("POST", ISSUE_AWARDS, {"name": "eyes"})
        with self.assertRaises(REFUSED):
            g("POST", ISSUE_AWARDS, {"name": "eyes"})  # once
        with self.assertRaises(PublishError):
            g.allow_award({**note, "noteId": None})

    def test_award_write_shape(self) -> None:
        ok = "/projects/7/merge_requests/3/notes/9/award_emoji"
        self.assertEqual(write_policy.check_api("POST", ok, {"name": "eyes"}), "award")
        for path, body in (
            (ok, {"name": "thumbsup"}),
            (ok, {"name": "eyes", "x": 1}),
            (ok, {}),
            (ok + "?x=1", {"name": "eyes"}),
            ("/projects/7/issues/5/award_emoji", {"name": "eyes"}),
            (
                "/projects/7/merge_requests/3/discussions/ab/notes/9/award_emoji",
                {"name": "eyes"},
            ),
            ("/projects/7/issues/5/notes/9/award_emoji/1", {"name": "eyes"}),
            ("/projects/grp%2Fx/issues/5/notes/9/award_emoji", {"name": "eyes"}),
        ):
            with self.assertRaises(write_policy.WriteRefused, msg=path):
                write_policy.check_api("POST", path, body)
        for method in ("PUT", "PATCH", "DELETE"):
            with self.assertRaises(write_policy.WriteRefused):
                write_policy.check_api(method, ok + "/1", None)

    def test_edit_guard_and_write_shape(self) -> None:
        ok = "/projects/7/issues/5/notes/9"
        body = {"body": issue_status("running")}
        for path in (ok, "/projects/7/merge_requests/3/notes/9"):
            self.assertEqual(write_policy.check_api("PUT", path, body), "edit")
        for path, b in (
            (ok, {"body": "Done."}),
            (ok, {"body": issue_status("running") + "\n/close"}),
            (ok, {"body": issue_status("Running")}),
            (ok, {**body, "state_event": "close"}),
            (ok, {}),
            (ok + "?x=1", body),
            ("/projects/7/merge_requests/3/discussions/ab/notes/9", body),
            ("/projects/7/issues/5", body),
            ("/projects/7/issues/5/notes", body),
            ("/projects/7/issues/5/notes/9/award_emoji", body),
            ("/projects/grp%2Fx/issues/5/notes/9", body),
        ):
            with self.assertRaises(write_policy.WriteRefused, msg=(path, b)):
                write_policy.check_api("PUT", path, b)
        for method in ("PATCH", "DELETE", "POST"):
            with self.assertRaises(write_policy.WriteRefused, msg=method):
                write_policy.check_api(method, ok, body)
        self.api.notes.append({"id": 9, "body": "", "author": {"id": ME}})
        g = WriteGuard(self.api)
        with self.assertRaises(REFUSED):
            g("PUT", ok, body)  # not allowed yet
        g.allow_edit(ok)
        with self.assertRaises(REFUSED):
            g("PUT", ok.replace("/9", "/8"), body)
        g("PUT", ok, body)
        with self.assertRaises(REFUSED):
            g("PUT", ok, body)  # once
        plan = WriteGuard(
            self.api,
            {
                "mergeRequests": [],
                "pushes": [],
                "note": {"projectId": 7, "kind": "issue", "iid": 5},
            },
        )
        with self.assertRaises(REFUSED):
            plan("PUT", ok, body)  # a plan's note is a post, never an edit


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
        request = {"project_id": 7, "kind": "mr", "iid": 3, "note_id": NOTE_ID, **req}
        (self.job / "result" / "note.md").write_text(reply_note(request))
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

    def mr_ack(self, style: str) -> dict:
        self.f.manifest["ackStyle"] = style
        self.f.write_manifest()
        doc = {
            "schema": "khr-reply-request/1",
            "projectId": 7,
            "noteableType": "mr",
            "noteableIid": 3,
            "noteId": NOTE_ID,
            "reason": "accepted",
        }
        (self.queue / "p7-n40-ack.json").write_text(json.dumps(doc))
        args = argparse.Namespace(cmd="rejections", queue=str(self.queue), execute=True)
        return reply.run(args, self.api, str(self.f.root / "manifest.json"))["replies"][
            0
        ]

    def test_mr_ack_goes_into_the_discussion(self) -> None:
        self.assertEqual(self.mr_ack("note+emoji")["status"], "acknowledged")
        self.assertEqual(
            self.api.note_posts(), ["/projects/7/merge_requests/3/discussions/d1/notes"]
        )
        status = self.api.discussion["d1"][0]
        key = f"khrbot-production:p7:merge-request-discussion-note:3:d1:{NOTE_ID}"
        self.assertEqual(
            status["body"], status_body(f"p7-i3-mr-note-{NOTE_ID}", "queued", key)
        )
        self.assertIn(
            ("POST", f"/projects/7/merge_requests/3/notes/{NOTE_ID}/award_emoji"),
            self.api.writes(),
        )
        # The final reply moves the same note to its state, by its plain note path.
        pkg, sha = self.reply_package()
        self.assertEqual(self.reply(pkg, sha)["status"], "replied")
        self.mr_ack("note+emoji")
        self.assertEqual(
            self.api.edits(), [f"/projects/7/merge_requests/3/notes/{status['id']}"]
        )
        self.assertEqual(
            status["body"], status_body(f"p7-i3-mr-note-{NOTE_ID}", "complete", key)
        )
        self.assertEqual(len(self.api.note_posts()), 2)  # the status note, the reply

    def test_ack_after_the_final_reply_is_skipped(self) -> None:
        pkg, sha = self.reply_package()
        self.assertEqual(self.reply(pkg, sha)["status"], "replied")
        posts = self.api.note_posts()
        out = self.mr_ack("note+emoji")
        self.assertEqual(out["status"], "skipped")
        self.assertEqual(self.api.note_posts(), posts)
        self.assertFalse(any(p.endswith("/award_emoji") for _, p in self.api.writes()))

    def stalled(self) -> dict:
        doc = {
            "schema": "khr-reply-request/1",
            "projectId": 7,
            "noteableType": "mr",
            "noteableIid": 3,
            "noteId": NOTE_ID,
            "reason": "stalled",
        }
        (self.queue / "p7-n40-stalled.json").write_text(json.dumps(doc))
        args = argparse.Namespace(cmd="rejections", queue=str(self.queue), execute=True)
        return reply.run(args, self.api, str(self.f.root / "manifest.json"))["replies"][
            0
        ]

    def test_stalled_job_gets_the_one_failure_reply(self) -> None:
        self.assertEqual(self.stalled()["status"], "replied")
        self.assertEqual(
            self.api.note_posts(), ["/projects/7/merge_requests/3/discussions/d1/notes"]
        )
        body = self.api.discussion["d1"][0]["body"]
        key = f"khrbot-production:p7:merge-request-discussion-note:3:d1:{NOTE_ID}"
        self.assertTrue(
            body.startswith(
                f"khrbot job `p7-i3-mr-note-{NOTE_ID}` failed before completion:\n\n"
            )
        )
        self.assertIn(reply.STALLED, body)
        self.assertTrue(body.rstrip().endswith(f"<!-- khrbot:failed:{key} -->"))
        # Queued again: never a second post.
        self.assertTrue(self.stalled()["repeat"])
        self.assertEqual(len(self.api.note_posts()), 1)
        # The job's own late reply finds the failure reply: nothing is posted.
        pkg, sha = self.reply_package()
        out = self.reply(pkg, sha)
        self.assertEqual(out["answeredAs"], "failed")
        self.assertEqual(len(self.api.note_posts()), 1)

    def test_stalled_after_the_final_reply_posts_nothing(self) -> None:
        pkg, sha = self.reply_package()
        self.assertEqual(self.reply(pkg, sha)["status"], "replied")
        out = self.stalled()
        self.assertEqual(out["answeredAs"], "complete")
        self.assertEqual(len(self.api.note_posts()), 1)

    def test_publish_note_on_an_mr_goes_into_the_discussion(self) -> None:
        req = {"project_id": 7, "kind": "mr", "iid": 3, "note_id": NOTE_ID}
        self.f.use_request({**req, "discussion_id": "d1"})
        pkg, sha = self.f.package()
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=True)
        publish.run(args, self.api, str(self.f.root / "manifest.json"))
        self.assertEqual(
            self.api.note_posts(), ["/projects/7/merge_requests/3/discussions/d1/notes"]
        )
        self.assertTrue(
            self.api.discussion["d1"][0]["body"].rstrip().endswith(
                "<!-- khrbot:complete:khrbot-production:"
                "p7:merge-request-discussion-note:3:d1:40 -->"
            )
        )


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
