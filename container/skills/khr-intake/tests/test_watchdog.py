"""The stalled-job watchdog: resume a job that stopped without an outcome, then fail it."""

from __future__ import annotations

import fcntl
import json
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import world  # noqa: F401  (sets sys.path)
from confirm import token_line
from intake import STALLED_REASON, SendNotStarted, cmd_status
from test_pipeline import Base
from watchdog import model_wait, temporary_model_failure
from world import PID, set_todos, todo

JOB = f"p{PID}-i5-n11"
THREAD = f"khr:p{PID}:issue:5"


class WatchdogTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.replies = self.env.dir / "publisher"
        self.replies.mkdir()
        self.env.config_doc["replyGroupDir"] = str(self.replies)

    # -- helpers --

    def inject(self):
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["status"], "injected")
        self.assertEqual(len(self.env.sent), 1)
        return it

    @property
    def job(self) -> Path:
        return self.env.jobs_dir / JOB

    def age(self, minutes: float, path: Path | None = None) -> None:
        """Make every file of the job (or ``path``) look ``minutes`` old."""
        when = time.time() - minutes * 60
        root = path or self.job
        for p in [root, *root.rglob("*")]:
            os.utime(p, (when, when), follow_symlinks=False)

    def age_resume(self, it, minutes: float) -> None:
        at = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
        it.store.db.execute(
            "UPDATE requests SET resume_at = ? WHERE project_id = ? AND note_id = ?",
            (at, PID, 11),
        )

    def resumes(self) -> list[str]:
        return [
            t
            for t, _ in self.env.sent
            if t.startswith(f"/khr-implement job={JOB} resume")
        ]

    def queued(self) -> dict[str, dict]:
        q = self.replies / "replies"
        return {p.name: json.loads(p.read_text()) for p in q.glob("*.json")}

    def session_dir(self) -> Path:
        return self.env.host.session(THREAD)

    # -- the path --

    def test_idle_job_is_resumed_twice_then_failed_once(self) -> None:
        it = self.inject()
        it.poll_once()
        self.assertEqual(self.resumes(), [])  # just injected: not idle
        self.age(30)
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)
        text, to = self.env.sent[-1]
        self.assertEqual(to["threadId"], THREAD)
        self.assertIn("resume 1 of 2", text)
        row = it.store.get(PID, 11)
        self.assertEqual((row["resume_count"], row["resume_state"]), (1, "confirmed"))
        # The resume itself is fresh progress: nothing more until it is old too.
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)
        self.age_resume(it, 25)
        it.poll_once()
        self.assertEqual(len(self.resumes()), 2)
        self.assertIn("resume 2 of 2", self.env.sent[-1][0])
        self.age_resume(it, 25)
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertIsNotNone(row["stalled_at"])
        self.assertEqual(row["status"], "injected")
        self.assertEqual(row["stall_reply_state"], "queued")
        self.assertEqual(
            self.queued()[f"p{PID}-n11-stalled.json"]["reason"], STALLED_REASON
        )
        # Terminal: no further resume, no second reply.
        (self.replies / "replies" / f"p{PID}-n11-stalled.json").unlink()
        it.poll_once()
        self.assertEqual(len(self.resumes()), 2)
        self.assertNotIn(f"p{PID}-n11-stalled.json", self.queued())
        events = [e["event"] for e in self.env.events()]
        self.assertEqual(events.count("resumed"), 2)
        self.assertEqual(events.count("stalled"), 1)

    def test_no_reply_without_the_reply_queue(self) -> None:
        del self.env.config_doc["replyGroupDir"]
        self.env.config_doc["maxResumes"] = 0
        it = self.inject()
        self.age(30)
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertIsNotNone(row["stalled_at"])
        self.assertIsNone(row["stall_reply_state"])
        self.assertEqual(self.resumes(), [])

    def test_finished_or_missing_job_is_left_alone(self) -> None:
        it = self.inject()
        (self.job / "outcome.json").write_text("{}")
        self.age(30)
        it.poll_once()
        self.assertEqual(self.resumes(), [])
        (self.job / "outcome.json").unlink()
        self.job.rename(self.env.dir / "archived")
        it.poll_once()
        self.assertEqual(self.resumes(), [])
        self.assertIsNone(it.store.get(PID, 11)["stalled_at"])

    def test_off_and_dry_run_do_nothing(self) -> None:
        it = self.inject()
        self.age(30)
        self.env.config_doc["stallMinutes"] = 0
        self.intake().poll_once()
        self.assertEqual(self.resumes(), [])
        self.env.config_doc["stallMinutes"] = 20
        self.intake(dry_run=True).poll_once()
        self.assertEqual(self.resumes(), [])
        self.assertEqual(it.store.get(PID, 11)["resume_count"], 0)

    def test_owed_failure_reply_is_queued_after_the_watchdog_is_off(self) -> None:
        self.env.config_doc["maxResumes"] = 0
        it = self.inject()
        self.age(30)
        it.store.db.execute(  # the reply queue failed when the job was given up
            "UPDATE requests SET stalled_at = ?, stall_reply_state = 'pending' "
            "WHERE project_id = ? AND note_id = ?",
            (datetime.now(timezone.utc).isoformat(), PID, 11),
        )
        self.env.config_doc["stallMinutes"] = 0
        it2 = self.intake()
        it2.poll_once()
        self.assertIn(f"p{PID}-n11-stalled.json", self.queued())
        self.assertEqual(it2.store.get(PID, 11)["stall_reply_state"], "queued")
        self.assertEqual(self.resumes(), [])

    # -- busy evidence --

    def test_held_activity_lock_is_busy(self) -> None:
        it = self.inject()
        ev = self.job / ".khr-validation"
        ev.mkdir()
        lock = ev / "activity.lock"
        lock.write_text("")
        self.age(30)
        fd = os.open(lock, os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH)  # as run_check.py holds it
            it.poll_once()
            self.assertEqual(self.resumes(), [])
        finally:
            os.close(fd)
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)

    def test_recent_check_log_is_progress(self) -> None:
        it = self.inject()
        out = self.job / ".khr-validation" / "outputs"
        out.mkdir(parents=True)
        self.age(30)
        (out / "c1.log").write_text("building\n")  # fresh
        it.poll_once()
        self.assertEqual(self.resumes(), [])

    def test_future_times_are_ignored(self) -> None:
        it = self.inject()
        self.age(30)
        later = time.time() + 3600
        os.utime(self.job / "request.json", (later, later))
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)

    def test_link_in_place_of_evidence_is_no_evidence(self) -> None:
        it = self.inject()
        elsewhere = self.env.dir / "elsewhere"
        elsewhere.mkdir()
        (self.job / ".khr-validation").symlink_to(elsewhere)
        self.age(30)
        (elsewhere / "fresh").write_text("x")
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)

    def test_recent_heartbeat_or_claim_is_a_turn(self) -> None:
        it = self.inject()
        self.age(30)
        sess = self.session_dir()
        (sess / ".heartbeat").write_text("")
        it.poll_once()
        self.assertEqual(self.resumes(), [])
        old = time.time() - 30 * 60
        os.utime(sess / ".heartbeat", (old, old))
        db = sqlite3.connect(sess / "outbound.db")
        db.execute(
            "CREATE TABLE processing_ack (message_id TEXT PRIMARY KEY, "
            "status TEXT NOT NULL, status_changed TEXT NOT NULL)"
        )
        now = datetime.now(timezone.utc)
        db.execute(
            "INSERT INTO processing_ack VALUES ('m1', 'processing', ?)",
            ((now - timedelta(minutes=2)).isoformat().replace("+00:00", "Z"),),
        )
        db.commit()
        it.poll_once()
        self.assertEqual(self.resumes(), [])
        # A claim older than the provider's turn ceiling is a leftover, not a turn.
        db.execute(
            "UPDATE processing_ack SET status_changed = ?",
            ((now - timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),),
        )
        db.commit()
        db.close()
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)

    # -- sending --

    def test_send_not_started_gives_the_attempt_back(self) -> None:
        it = self.inject()
        self.age(30)

        def refuse(text: str, to: dict) -> None:
            raise SendNotStarted("CLI socket not found")

        it.sender = refuse
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual((row["resume_count"], row["resume_state"]), (0, "not-sent"))
        it.sender = self.env.sender
        it.poll_once()
        self.assertEqual(it.store.get(PID, 11)["resume_count"], 1)
        self.assertEqual(len(self.resumes()), 1)

    def test_unconfirmed_resume_counts_and_is_never_resent(self) -> None:
        it = self.inject()
        self.age(30)
        self.env.host.accepting = False
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual((row["resume_count"], row["resume_state"]), (1, "uncertain"))
        self.assertEqual(len(self.resumes()), 1)
        # A later confirmed resume does not hide the unconfirmed one.
        self.env.host.accepting = True
        self.age_resume(it, 25)
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual((row["resume_count"], row["resume_state"]), (2, "confirmed"))
        self.assertEqual(row["resume_uncertain"], 1)
        self.assertEqual(it.store.watch_summary()["resumesUncertain"], 1)

    def test_interrupted_resume_is_settled_not_resent(self) -> None:
        it = self.inject()
        self.age(30)
        token = "cd" * 16
        at = datetime.now(timezone.utc)
        self.assertTrue(it.store.reserve_resume(PID, 11, token, at.isoformat(), 0))
        # The line did reach the session before the crash.
        self.env.host.accept(
            f"/khr-implement job={JOB} resume\n\nx\n" + token_line(token),
            {
                "channelType": "dashboard",
                "platformId": "dashboard:khr",
                "threadId": THREAD,
            },
        )
        sent = len(self.env.sent)
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual((row["resume_count"], row["resume_state"]), (1, "confirmed"))
        self.assertEqual(len(self.env.sent), sent)
        # A second reservation is refused while one is open, and with a stale count.
        self.assertFalse(it.store.reserve_resume(PID, 11, "ef" * 16, at.isoformat(), 0))

    # -- temporary model failures --

    RATE_LIMIT = "exceeded retry limit, last status: 429 Too Many Requests"

    def notice(self, minutes_ago: float, text: str | None = None, flagged: bool = True) -> None:
        """The runner's newest ``messages_out`` row in the job's session."""
        sess = self.session_dir()
        db = sqlite3.connect(sess / "outbound.db")
        db.execute(
            "CREATE TABLE IF NOT EXISTS processing_ack (message_id TEXT PRIMARY KEY, "
            "status TEXT NOT NULL, status_changed TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS messages_out (id TEXT PRIMARY KEY, "
            "seq INTEGER UNIQUE, in_reply_to TEXT, timestamp TEXT NOT NULL, "
            "deliver_after TEXT, recurrence TEXT, kind TEXT NOT NULL, platform_id TEXT, "
            "channel_type TEXT, thread_id TEXT, content TEXT NOT NULL)"
        )
        # Each call stands for the session as it is now: its one newest row.
        seq = db.execute("SELECT COALESCE(MAX(seq), -1) + 2 FROM messages_out").fetchone()[0]
        db.execute("DELETE FROM messages_out")
        when = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
        doc: dict = {"text": text if text is not None else self.RATE_LIMIT}
        if flagged:
            doc["failureNotice"] = True
        db.execute(
            "INSERT INTO messages_out (id, seq, timestamp, kind, content) "
            "VALUES (?, ?, ?, 'chat', ?)",
            (f"m{seq}", seq, when.isoformat().replace("+00:00", "Z"), json.dumps(doc)),
        )
        db.commit()
        db.close()

    def test_model_failure_waits_with_backoff_then_gives_up(self) -> None:
        self.env.config_doc["maxModelWaits"] = 2
        it = self.inject()
        self.age(30)
        self.notice(3)  # the turn hit a 429 three minutes ago
        it.poll_once()
        self.assertEqual(self.resumes(), [])  # first wait is 5 minutes
        self.notice(6)
        it.poll_once()
        # Sooner than stallMinutes (20): a model wait, not a stall resume.
        self.assertEqual(len(self.resumes()), 1)
        self.assertIn("model wait 1 of 2", self.env.sent[-1][0])
        row = it.store.get(PID, 11)
        self.assertEqual(
            (row["resume_count"], row["model_waits"], row["resume_kind"]), (1, 1, "model")
        )
        # The resumed turn fails the same way: the next wait is 10 minutes.
        self.age_resume(it, 9)
        self.notice(8)
        it.poll_once()
        self.assertEqual(len(self.resumes()), 1)
        self.age_resume(it, 12)
        self.notice(11)
        it.poll_once()
        self.assertEqual(len(self.resumes()), 2)
        self.assertIn("model wait 2 of 2", self.env.sent[-1][0])
        # Every model wait used: one more backoff (20 minutes), then given up.
        self.age_resume(it, 21)
        self.notice(15)
        it.poll_once()
        self.assertIsNone(it.store.get(PID, 11)["stalled_at"])
        self.notice(20.5)
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertIsNotNone(row["stalled_at"])
        self.assertEqual(row["resume_count"], 2)
        self.assertIn(f"p{PID}-n11-stalled.json", self.queued())
        stalled = [e for e in self.env.events() if e["event"] == "stalled"]
        self.assertEqual((stalled[0]["modelWaits"], stalled[0]["modelFailure"]), (2, True))
        kinds = [e.get("kind") for e in self.env.events() if e["event"] == "resumed"]
        self.assertEqual(kinds, ["model", "model"])
        # No stall resume was spent on it.
        self.assertFalse(any("resume 1 of 2" in t for t in self.resumes()))

    def test_model_waits_leave_the_stall_resumes(self) -> None:
        self.env.config_doc["maxModelWaits"] = 1
        it = self.inject()
        self.age(30)
        self.notice(6)
        it.poll_once()
        self.assertIn("model wait 1 of 1", self.env.sent[-1][0])
        # The resumed turn worked for a while, then the job went quiet: a stall.
        self.age_resume(it, 40)
        (self.job / "progress").write_text("x")
        self.age(25)
        self.notice(25, "Working on the change.", flagged=False)
        it.poll_once()
        self.assertIn("resume 1 of 2", self.env.sent[-1][0])
        row = it.store.get(PID, 11)
        self.assertEqual(
            (row["resume_count"], row["model_waits"], row["resume_kind"]), (2, 1, "stall")
        )

    def test_other_failures_are_plain_stalls(self) -> None:
        cases = [
            ("exceeded retry limit, last status: 401 Unauthorized", True),
            ("unexpected status 403 Forbidden: billing_error", True),
            ("Budget has been exceeded! last status: 429", True),
            ("I saw a 429 Too Many Requests earlier; the job goes on.", False),
            ("Rate limit noted in the build log.", False),
        ]
        for text, flagged in cases:
            doc = {"text": text, "failureNotice": True} if flagged else {"text": text}
            with self.subTest(text=text):
                self.assertFalse(temporary_model_failure(json.dumps(doc)))
        it = self.inject()
        self.age(30)
        self.notice(6, "exceeded retry limit, last status: 401 Unauthorized")
        it.poll_once()
        self.assertEqual(self.resumes(), [])  # a stall waits stallMinutes
        self.notice(25, "exceeded retry limit, last status: 401 Unauthorized")
        it.poll_once()
        self.assertIn("resume 1 of 2", self.env.sent[-1][0])

    def test_temporary_failure_shapes(self) -> None:
        yes = [
            {"text": self.RATE_LIMIT, "failureNotice": True},
            {"text": self.RATE_LIMIT},  # unflagged, codex's own shape
            {"text": "Error: unexpected status 503 Service Unavailable"},
            {"text": "stream disconnected before completion", "failureNotice": True},
            {"text": "upstream overloaded, try later", "failureNotice": True},
            {
                "text": 'API Error: 500 {"error":{"type":"api_error","message":"Internal server error"}}',
                "failureNotice": True,
            },
        ]
        no = [
            {"text": "stream disconnected before completion"},  # unflagged prose
            {"text": "done", "failureNotice": True},
            {"text": "exceeded retry limit, last status: 400 Bad Request", "failureNotice": True},
            {"failureNotice": True},
            {"text": "API Error: 401 invalid api key", "failureNotice": True},
            ["not", "a", "dict"],
        ]
        for doc in yes:
            self.assertTrue(temporary_model_failure(json.dumps(doc)), doc)
        for doc in no:
            self.assertFalse(temporary_model_failure(json.dumps(doc)), doc)
        self.assertFalse(temporary_model_failure("not json"))
        # The agent can write this row: deep nesting or a huge row is no notice, never a crash.
        self.assertFalse(temporary_model_failure("[" * 200_000 + "]" * 200_000))
        with mock.patch("watchdog.json.loads", side_effect=RecursionError):
            self.assertFalse(temporary_model_failure(json.dumps({"text": self.RATE_LIMIT})))
        self.assertFalse(
            temporary_model_failure(
                json.dumps({"text": self.RATE_LIMIT + " " * 70_000, "failureNotice": True})
            )
        )
        self.assertFalse(temporary_model_failure(None))
        self.assertEqual(
            [model_wait(n).total_seconds() / 60 for n in range(6)],
            [5, 10, 20, 40, 60, 60],
        )

    def test_progress_after_the_failure_is_not_a_model_wait(self) -> None:
        it = self.inject()
        self.age(30)
        self.notice(10)
        (self.job / "later").write_text("x")
        self.age(30)
        self.age(8, self.job / "later")  # the job moved on after the failure
        it.poll_once()
        self.assertEqual(self.resumes(), [])  # 8 minutes idle: not a stall yet
        self.age(25, self.job / "later")
        self.notice(26)
        it.poll_once()
        self.assertIn("resume 1 of 2", self.env.sent[-1][0])

    def test_model_waits_off_treats_a_failure_as_a_stall(self) -> None:
        self.env.config_doc["maxModelWaits"] = 0
        it = self.inject()
        self.age(30)
        self.notice(6)
        it.poll_once()
        self.assertEqual(self.resumes(), [])
        self.notice(25)
        self.age(25)
        it.poll_once()
        self.assertIn("resume 1 of 2", self.env.sent[-1][0])

    def test_not_sent_model_wait_is_given_back(self) -> None:
        it = self.inject()
        self.age(30)
        self.notice(6)

        def refuse(text: str, to: dict) -> None:
            raise SendNotStarted("CLI socket not found")

        it.sender = refuse
        it.poll_once()
        row = it.store.get(PID, 11)
        self.assertEqual(
            (row["resume_count"], row["model_waits"], row["resume_state"]), (0, 0, "not-sent")
        )

    def test_status_reports_the_counts(self) -> None:
        it = self.inject()
        self.age(30)
        it.poll_once()
        it.store.close()
        out = __import__("io").StringIO()
        cmd_status(self.env.config(), out)
        wd = json.loads(out.getvalue())["watchdog"]
        self.assertEqual((wd["resumedJobs"], wd["resumes"], wd["stalled"]), (1, 1, []))
        self.assertEqual(wd["modelWaits"], 0)
