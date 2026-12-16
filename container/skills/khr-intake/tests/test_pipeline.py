from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone

import world
from fake_gitlab import Status
from intake import MODEL_OVERRIDE_REPLY, Rejected, SendNotStarted
from sources import Candidate
from state import StateError, Store, instance_lock, private_files
from world import AFTER, BEFORE, PID, Env, set_todos, todo


def cand(
    note_id: int, kind: str = "Issue", iid: int = 5, when: str = AFTER
) -> Candidate:
    ts = datetime.fromisoformat(when.replace("Z", "+00:00"))
    return Candidate(PID, kind, iid, note_id, ts, f"test:{note_id}")


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()
        self.stores: list[Store] = []

    def tearDown(self) -> None:
        for s in self.stores:
            s.close()
        self.env.cleanup()

    def intake(self, **kw):
        it = self.env.intake(**kw)
        self.stores.append(it.store)
        return it

    def jobs(self) -> list[str]:
        return [text.split()[1].removeprefix("job=") for text, _ in self.env.sent]


class GateTests(Base):
    """Every bounded-context rule, against the re-fetched note."""

    def reason(self, note_id: int, **kw) -> str:
        it = self.intake(dry_run=True)
        with self.assertRaises(Rejected) as cm:
            it.resolve(cand(note_id, **kw))
        return cm.exception.reason

    def test_accepts_authorized_issue_note(self) -> None:
        req = self.intake(dry_run=True).resolve(cand(11))
        self.assertEqual(
            (req.command, req.preceding_text), ("add the new enum", "Context.")
        )

    def test_rejections(self) -> None:
        self.assertEqual(self.reason(12), "unauthorized")
        self.assertEqual(self.reason(13), "historical")
        self.assertEqual(self.reason(14), "bot-author")
        self.assertEqual(self.reason(15), "no-mention")
        self.assertEqual(self.reason(16), "empty-command")
        self.assertEqual(self.reason(18), "system-note")
        self.assertEqual(self.reason(19), "self")
        self.assertEqual(self.reason(21), "unknown-model")
        self.assertEqual(self.reason(22), "invalid-model-block")
        self.assertEqual(self.reason(23), "no-mention")
        self.assertEqual(self.reason(999), "deleted")
        self.assertEqual(self.reason(11, when=BEFORE), "historical")

    def test_authorization_uses_refetched_note_not_event(self) -> None:
        # The candidate says nothing about the author; only the note decides.
        self.env.routes["/api/v4/projects/7/issues/5/discussions"][1]["notes"][0][
            "author"
        ] = {
            "id": world.MALLORY,
            "username": "alice",
        }
        self.assertEqual(self.reason(11), "unauthorized")

    def test_any_author_policy_still_rejects_bots_and_self(self) -> None:
        self.env.config_doc.pop("allowAuthorIds")
        self.env.config_doc["allowAnyAuthor"] = True
        it = self.intake()
        it.check_state()
        # n11 comes first on this thread: settle it, or n12 waits for it.
        it.store.record(PID, 11, "Issue", 5, "injected")
        self.assertEqual(it.resolve(cand(12)).command, "delete everything")
        self.assertEqual(self.reason(14), "bot-author")
        self.assertEqual(self.reason(19), "self")

    def test_valid_model_override_is_rejected_with_a_reply(self) -> None:
        # Finding 9: valid syntax and a known alias, still refused for now.
        with self.assertRaises(Rejected) as cm:
            self.intake(dry_run=True).resolve(cand(20))
        self.assertEqual(cm.exception.reason, "model-override-unsupported")
        self.assertEqual(cm.exception.reply, MODEL_OVERRIDE_REPLY)
        set_todos(self.env.routes, [todo(1, 20)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.env.sent, [])
        self.assertEqual(it.store.get(PID, 20)["reason"], "model-override-unsupported")
        replies = [
            e.get("reply") for e in self.env.events() if e["event"] == "rejected"
        ]
        self.assertEqual(replies, [MODEL_OVERRIDE_REPLY])
        # Invalid syntax keeps its own rejection.
        self.assertEqual(self.reason(22), "invalid-model-block")

    def test_bounded_context_and_snapshot(self) -> None:
        req = self.intake(dry_run=True).resolve(cand(11))
        self.assertLessEqual(len(req.reference), 20_000)
        self.assertIn("l49", req.reference)
        self.assertNotIn("l50", req.reference)
        ids = [n["id"] for d in req.snapshot["discussions"] for n in d["notes"]]
        self.assertEqual(ids, [10, 11])

    def test_mr_inline_note(self) -> None:
        req = self.intake(dry_run=True).resolve(cand(30, kind="MergeRequest", iid=8))
        self.assertIn("new_line=42", req.reference)
        self.assertIn("@@ -40,2 +41,2 @@", req.reference)
        self.assertNotIn("@@ -1,2", req.reference)
        ids = [n["id"] for d in req.snapshot["discussions"] for n in d["notes"]]
        self.assertEqual(ids, [30])

    def test_wrong_noteable_identity_is_an_error(self) -> None:
        self.env.routes["/api/v4/projects/7/issues/5"]["iid"] = 6
        from gitlab_read import GitLabError

        with self.assertRaises(GitLabError):
            self.intake(dry_run=True).resolve(cand(11))


class DiscoveryTests(Base):
    def todos(self) -> list[dict]:
        return [
            todo(101, 11),
            todo(102, 12),
            todo(103, 14),
            todo(104, None),  # a description mention
            todo(105, 13),  # note older than the boundary
            todo(106, 17, when=BEFORE),  # to-do older than the boundary
            todo(201, 30, kind="MergeRequest", iid=8, state="done"),
            todo(301, 11, action="directly_addressed"),  # same note again
            todo(302, 24, state="done", action="directly_addressed"),
        ]

    def test_pending_and_done_todos_both_discovered(self) -> None:
        set_todos(self.env.routes, self.todos())
        it = self.intake()
        totals = it.poll_once()
        self.assertEqual(sorted(self.jobs()), ["p7-i5-n11", "p7-i5-n24", "p7-m8-n30"])
        jobs = self.jobs()
        self.assertLess(jobs.index("p7-i5-n11"), jobs.index("p7-i5-n24"))
        self.assertEqual(totals["injected"], 3)
        st = it.store
        self.assertEqual(st.get(PID, 12)["reason"], "unauthorized")
        self.assertEqual(st.get(PID, 14)["reason"], "bot-author")
        self.assertEqual(st.get(PID, 13)["reason"], "historical")
        self.assertEqual(st.get(PID, 17)["reason"], "historical")
        self.assertIsNone(st.get(PID, 0))
        ignored = [e for e in self.env.events() if e["event"] == "todo-ignored"]
        self.assertEqual(
            [(e["todo"], e["reason"]) for e in ignored], [(104, "not-a-note")]
        )

    def test_follow_ups_share_a_thread_in_note_order(self) -> None:
        set_todos(self.env.routes, [todo(2, 24), todo(1, 11)])
        self.intake().poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])
        self.assertEqual(
            {to["threadId"] for _, to in self.env.sent}, {"khr:p7:issue:5"}
        )
        text, to = self.env.sent[0]
        self.assertEqual(
            (to["channelType"], to["platformId"]), ("dashboard", "dashboard:khr")
        )
        self.assertIn("never publish", text)

    def test_watch_only_wording_follows_reply_group_dir(self) -> None:
        # No replyGroupDir: a watch-only install (stage A shadow). The line
        # says never publish and the request is live-watch-only.
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        text, _ = self.env.sent[0]
        self.assertIn("Live request (watch-only: never publish) from", text)
        req = json.loads((self.env.jobs_dir / "p7-i5-n11" / "request.json").read_text())
        self.assertEqual(req["mode"], "live-watch-only")

    def test_watch_only_message_is_unchanged(self) -> None:
        # Stage A shadow (no replyGroupDir): the whole injected line, for an
        # issue and an MR request, is exactly what intake sent before the
        # publishing wording existed. Only the injection token varies.
        set_todos(
            self.env.routes, [todo(1, 11), todo(2, 30, kind="MergeRequest", iid=8)]
        )
        self.intake().poll_once()
        texts = sorted(text for text, _ in self.env.sent)
        expected = {
            "p7-i5-n11": "issue #5",
            "p7-m8-n30": "merge request !8",
        }
        self.assertEqual(len(texts), 2)
        for text in texts:
            head, _, token = text.rpartition("\n")
            self.assertRegex(token, r"^khr-injection: [0-9a-f]{32}$")
            job = head.split("\n", 1)[0].removeprefix("/khr-implement job=")
            self.assertIn(job, expected)
            self.assertEqual(
                head,
                f"/khr-implement job={job}\n\n"
                f"Live request (watch-only: never publish) from @alice on project 7 "
                f"{expected[job]}.\n"
                f"The request is in /workspace/agent/jobs/{job}/request.json.",
            )

    def test_publishing_install_does_not_say_watch_only(self) -> None:
        # replyGroupDir set: khr-publisher publishes this install's jobs, so
        # the worker must hand its package off (khr-implement step 9).
        publisher = self.env.dir / "publisher"
        publisher.mkdir()
        self.env.config_doc["replyGroupDir"] = str(publisher)
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        text, _ = self.env.sent[0]
        self.assertIn("Live request from", text)
        self.assertNotIn("watch-only", text)
        self.assertNotIn("never publish", text)
        req = json.loads((self.env.jobs_dir / "p7-i5-n11" / "request.json").read_text())
        self.assertEqual(req["mode"], "live")

    def test_only_get_requests_and_no_todo_writes(self) -> None:
        set_todos(self.env.routes, self.todos())
        self.intake().poll_once()
        self.assertTrue(
            all(
                u.startswith("https://gl.example/api/v4/")
                for u in self.env.fake.requests
            )
        )
        self.assertFalse(
            any("mark_as_done" in u or "graphql" in u for u in self.env.fake.requests)
        )

    def test_untrusted_todo_url_ignored(self) -> None:
        bad = todo(1, 11)
        bad["target_url"] = "https://evil.example/grp/proj/-/issues/5#note_11"
        other = todo(2, 24)
        other["target_url"] = "https://gl.example/grp/other/-/issues/5#note_24"
        set_todos(self.env.routes, [bad, other])
        self.intake().poll_once()
        self.assertEqual(self.env.sent, [])

    def test_misrouted_todo_is_a_project_error(self) -> None:
        wrong = todo(1, 11)
        wrong["project"] = {"id": 8}
        set_todos(self.env.routes, [wrong])
        totals = self.intake().poll_once()
        self.assertEqual((totals["errors"], self.env.sent), (1, []))


class StagingTests(Base):
    def test_stages_job_files(self) -> None:
        set_todos(
            self.env.routes, [todo(1, 11), todo(2, 30, kind="MergeRequest", iid=8)]
        )
        self.intake().poll_once()
        root = self.env.jobs_dir / "p7-i5-n11"
        req = json.loads((root / "request.json").read_text())
        self.assertEqual(req["command"], "add the new enum")
        self.assertEqual(req["mode"], "live-watch-only")
        self.assertEqual(req["author"]["id"], world.ALICE)
        self.assertEqual(
            req["fingerprint"]["note_api_path"], "/api/v4/projects/7/issues/5/notes/11"
        )
        self.assertTrue((root / "issue-discussions.json").exists())
        self.assertTrue((root / ".injected").exists())
        self.assertTrue(
            (self.env.jobs_dir / "p7-m8-n30" / "mr-discussions.json").exists()
        )
        self.assertEqual((root / "request.json").stat().st_mode & 0o777, 0o640)

    def test_state_files_are_private(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        with instance_lock(self.env.state_dir):
            pass
        modes = private_files(self.env.state_dir)
        self.assertIn("intake.sqlite3", modes)
        self.assertTrue(all(m == 0o600 for m in modes.values()), modes)


class DurabilityTests(Base):
    def test_dedupe_across_restart(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        before = len(self.env.fake.requests)
        self.intake().poll_once()  # a new Store: a restarted process
        self.assertEqual(self.jobs(), ["p7-i5-n11"])
        later = self.env.fake.paths()[before:]
        self.assertNotIn("/api/v4/projects/7/issues/5/discussions", later)

    def test_crash_between_intent_and_inject_needs_operator(self) -> None:
        it = self.intake()
        it.check_state()
        it.store.record(PID, 11, "Issue", 5, "intent", job_id="p7-i5-n11")
        it.store.close()
        set_todos(self.env.routes, [todo(1, 11)])
        it2 = self.intake()
        it2.poll_once()
        self.assertEqual(self.env.sent, [])
        self.assertEqual(it2.store.get(PID, 11)["status"], "needs-operator")
        self.assertIn("needs-operator", [e["event"] for e in self.env.events()])

    def test_send_failure_after_connect_needs_operator(self) -> None:
        def broken(text: str, to: dict) -> None:
            raise BrokenPipeError()

        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake(sender=broken)
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "needs-operator")
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "needs-operator")

    def test_socket_down_retries_later(self) -> None:
        calls = []

        def down(text: str, to: dict) -> None:
            calls.append(1)
            raise SendNotStarted("CLI socket not found")

        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake(sender=down)
        with self.assertRaises(SendNotStarted):
            it.poll_once()
        self.assertIsNone(it.store.get(PID, 11))
        it.sender = self.env.sender
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_edited_before_injection_is_superseded(self) -> None:
        path = "/api/v4/projects/7/issues/5/notes/11"
        original = self.env.routes[path]
        reads = []

        def edited_after_first_read() -> dict:
            reads.append(1)
            if len(reads) == 1:
                return original
            return {**original, "body": "@bot do something else"}

        self.env.routes[path] = edited_after_first_read
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.env.sent, [])
        row = it.store.get(PID, 11)
        self.assertEqual((row["status"], row["reason"]), ("superseded", "edited"))

    def test_deleted_before_injection_is_superseded(self) -> None:
        del self.env.routes["/api/v4/projects/7/issues/5/notes/11"]
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(
            (self.env.sent, it.store.get(PID, 11)["reason"]), ([], "deleted")
        )

    def test_edit_after_injection_never_reruns(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        path = "/api/v4/projects/7/issues/5/notes/11"
        self.env.routes[path] = {**self.env.routes[path], "body": "@bot changed"}
        set_todos(self.env.routes, [todo(1, 11), todo(2, 11, state="done")])
        self.intake().poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11"])

    def test_single_instance_lock(self) -> None:
        with instance_lock(self.env.state_dir):
            second = instance_lock(self.env.state_dir)
            self.assertRaises(StateError, second.__enter__)


class BoundaryAndBackoffTests(Base):
    def test_boundary_change_refused_once_state_exists(self) -> None:
        self.intake().poll_once()
        self.env.config_doc["activationAfter"] = "2026-11-25T00:00:00Z"
        with self.assertRaises(StateError):
            self.intake().poll_once()
        # The same instant in another notation is not a change.
        self.env.config_doc["activationAfter"] = "2026-11-20T01:00:00+01:00"
        self.intake().poll_once()

    def test_identity_mismatch_refused(self) -> None:
        self.env.routes["/api/v4/user"] = {"id": 901, "username": "other"}
        with self.assertRaises(StateError):
            self.intake().poll_once()

    def test_429_backs_off_with_retry_after(self) -> None:
        self.env.routes[world.todo_key("pending", "mentioned")] = Status(
            429, retry_after=600
        )
        it = self.intake()
        totals = it.poll_once()
        self.assertEqual(totals["errors"], 1)
        row = it.store.poll_row(PID, "project")
        until = datetime.fromisoformat(row["retry_after"])
        self.assertGreater((until - datetime.now(timezone.utc)).total_seconds(), 590)
        before = len(self.env.fake.requests)
        it.poll_once()
        self.assertEqual(self.env.fake.paths()[before:], ["/api/v4/user"])

    def test_request_budget_caps_a_poll(self) -> None:
        self.env.config_doc["snapshotPagesPerPoll"] = 10
        self.env.config_doc["maxRequestsPerProject"] = 16
        self.env.config_doc["drainRequests"] = 14
        set_todos(self.env.routes, [todo(i, 11) for i in range(1, 9)])
        it = self.intake()
        it.poll_once()
        # identity check + the project's budget, never more.
        self.assertLessEqual(it.gl.requests, 1 + 16)
        self.assertIn("budget-reached", [e["event"] for e in self.env.events()])

    def test_transient_error_holds_later_notes_of_the_thread(self) -> None:
        set_todos(self.env.routes, [todo(1, 11), todo(2, 24)])
        self.env.routes["/api/v4/users/1"] = Status(403)
        it = self.intake()
        it.poll_once()
        self.assertEqual(self.env.sent, [])
        self.assertIsNone(it.store.get(PID, 24))
        self.env.routes["/api/v4/users/1"] = dict(world.USERS[world.ALICE])
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])


class DryRunTests(Base):
    def test_dry_run_writes_and_sends_nothing(self) -> None:
        set_todos(self.env.routes, [todo(1, 11), todo(2, 12)])
        it = self.intake(dry_run=True)
        it.poll_once()
        self.assertEqual(it.would_inject, ["p7-i5-n11"])
        self.assertEqual(self.env.sent, [])
        self.assertFalse(self.env.state_dir.exists())
        self.assertFalse(self.env.jobs_dir.exists())
        self.assertIn("would stage", self.env.out.getvalue())
        self.assertIn("unauthorized", self.env.out.getvalue())

    def test_dry_run_on_existing_state_changes_nothing(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        db = self.env.state_dir / "intake.sqlite3"
        snapshot = db.read_bytes()
        set_todos(self.env.routes, [todo(1, 11), todo(2, 24)])
        it = self.intake(dry_run=True)
        it.poll_once()
        self.assertEqual(it.would_inject, ["p7-i5-n24"])
        self.assertEqual(db.read_bytes(), snapshot)
        self.assertEqual(self.jobs(), ["p7-i5-n11"])


class FakeWebhookSource:
    """A second source: candidates pushed from elsewhere, same pipeline."""

    name = "fake-webhook"

    def __init__(self, cands: list[Candidate]):
        self.cands = cands

    def poll(self, project_id: int, sink) -> None:
        sink.enqueue([c for c in self.cands if c.project_id == project_id])


class SwappableSourceTests(Base):
    def test_second_source_feeds_the_same_pipeline(self) -> None:
        source = FakeWebhookSource([cand(24), cand(12), cand(11)])
        it = self.intake(sources=[source])
        it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])
        self.assertEqual(it.store.get(PID, 12)["reason"], "unauthorized")
        self.assertNotIn("/api/v4/todos", self.env.fake.paths())
        # Dedupe is shared: the to-do source finds nothing new afterwards.
        set_todos(self.env.routes, [todo(1, 11)])
        self.intake().poll_once()
        self.assertEqual(len(self.env.sent), 2)


if __name__ == "__main__":
    unittest.main()
