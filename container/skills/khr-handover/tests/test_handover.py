from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import stat
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import handover
import validate_manifest

DEP = "demo-dep"
ACCOUNT = 4242
BOUNDARY = "2030-01-02T03:04:05.000001+00:00"
DISCUSSION = "0123456789abcdef0123456789abcdef01234567"
NOW = "2030-02-01T00:00:00+00:00"

# Our own description of the source state: table -> (column, declaration).
# It mirrors the source's columns; it is not the source's DDL.
SOURCE_TABLES: dict[str, list[tuple[str, str]]] = {
    "metadata": [("key", "TEXT PRIMARY KEY"), ("value", "TEXT NOT NULL")],
    "jobs": [
        ("source_key", "TEXT PRIMARY KEY"),
        ("source_kind", "TEXT NOT NULL"),
        ("todo_id", "INTEGER"),
        ("project_id", "INTEGER NOT NULL"),
        ("issue_iid", "INTEGER NOT NULL"),
        ("author_id", "INTEGER NOT NULL"),
        ("issue_url", "TEXT NOT NULL"),
        ("command", "TEXT NOT NULL"),
        ("state", "TEXT NOT NULL"),
        ("error", "TEXT"),
        ("result_json", "TEXT"),
        ("targets_json", "TEXT"),
        ("author_username", "TEXT NOT NULL DEFAULT 'unknown'"),
        ("trigger_url", "TEXT NOT NULL DEFAULT ''"),
        ("discussion_id", "TEXT"),
        ("source_created_at", "TEXT NOT NULL DEFAULT ''"),
        ("lane_key", "TEXT NOT NULL DEFAULT ''"),
        ("change_set_id", "TEXT NOT NULL DEFAULT ''"),
        ("source_body_hash", "TEXT NOT NULL DEFAULT ''"),
        ("source_reply_completed", "INTEGER NOT NULL DEFAULT 0"),
        ("created_at", "TEXT NOT NULL"),
        ("updated_at", "TEXT NOT NULL"),
        ("model", "TEXT NOT NULL DEFAULT ''"),
        ("reasoning_effort", "TEXT NOT NULL DEFAULT ''"),
    ],
    "project_poll_state": [
        ("project_id", "INTEGER NOT NULL"),
        ("source_kind", "TEXT NOT NULL"),
        ("cursor", "TEXT"),
        ("failures", "INTEGER NOT NULL DEFAULT 0"),
        ("retry_after", "TEXT"),
        ("degraded_reason", "TEXT"),
        ("updated_at", "TEXT NOT NULL"),
    ],
    "publications": [
        ("source_key", "TEXT NOT NULL"),
        ("project_id", "INTEGER NOT NULL"),
        ("repository", "TEXT NOT NULL"),
        ("project_path", "TEXT NOT NULL"),
        ("target_branch", "TEXT NOT NULL"),
        ("base_commit", "TEXT NOT NULL"),
        ("topic_branch", "TEXT NOT NULL"),
        ("committed_sha", "TEXT NOT NULL"),
        ("pushed_at", "TEXT"),
        ("mr_iid", "INTEGER"),
        ("mr_url", "TEXT"),
        ("source_reply_completed", "INTEGER NOT NULL DEFAULT 0"),
        ("last_error", "TEXT"),
        ("terminal_failure", "INTEGER NOT NULL DEFAULT 0"),
        ("updated_at", "TEXT NOT NULL"),
    ],
    "notifications": [
        ("source_key", "TEXT NOT NULL"),
        ("kind", "TEXT NOT NULL"),
        ("body", "TEXT NOT NULL"),
        ("marker", "TEXT NOT NULL"),
        ("state", "TEXT NOT NULL DEFAULT 'pending'"),
        ("attempts", "INTEGER NOT NULL DEFAULT 0"),
        ("last_error", "TEXT"),
        ("created_at", "TEXT NOT NULL"),
        ("updated_at", "TEXT NOT NULL"),
    ],
    "job_status": [
        ("source_key", "TEXT PRIMARY KEY"),
        ("body", "TEXT NOT NULL"),
        ("marker", "TEXT NOT NULL"),
        ("job_status", "TEXT NOT NULL DEFAULT 'queued'"),
        ("agent_status", "TEXT NOT NULL DEFAULT ''"),
        ("job_root", "TEXT"),
        ("note_id", "INTEGER"),
        ("revision", "INTEGER NOT NULL DEFAULT 1"),
        ("sent_revision", "INTEGER NOT NULL DEFAULT 0"),
        ("delivered_job_status", "TEXT"),
        ("delivered_agent_status", "TEXT NOT NULL DEFAULT ''"),
        ("agent_attempted_at", "TEXT"),
        ("retry_after", "TEXT"),
        ("attempts", "INTEGER NOT NULL DEFAULT 0"),
        ("last_error", "TEXT"),
    ],
    "inbox_notifications": [
        ("account_id", "INTEGER NOT NULL"),
        ("project_id", "INTEGER NOT NULL"),
        ("todo_id", "INTEGER NOT NULL"),
        ("target_type", "TEXT NOT NULL"),
        ("target_iid", "INTEGER NOT NULL"),
        ("target_url", "TEXT NOT NULL"),
        ("action", "TEXT NOT NULL"),
        ("source_key", "TEXT"),
        ("disposition", "TEXT NOT NULL DEFAULT 'captured'"),
        ("cleanup_state", "TEXT NOT NULL DEFAULT 'retained'"),
        ("attempts", "INTEGER NOT NULL DEFAULT 0"),
        ("retry_after", "TEXT"),
        ("last_error", "TEXT"),
        ("created_at", "TEXT NOT NULL"),
        ("updated_at", "TEXT NOT NULL"),
    ],
}


def issue_key(project: int, note: int) -> str:
    return f"{DEP}:p{project}:issue-note:{note}"


def mr_key(project: int, mr: int, note: int) -> str:
    return f"{DEP}:p{project}:merge-request-discussion-note:{mr}:{DISCUSSION}:{note}"


class State:
    """A synthetic source state DB built the way the source bot fills it."""

    def __init__(
        self,
        path: Path,
        *,
        drop_table: str = "",
        drop_column: tuple[str, str] = ("", ""),
    ):
        self.path = path
        self.db = sqlite3.connect(path)
        for table, cols in SOURCE_TABLES.items():
            if table == drop_table:
                continue
            decl = ", ".join(f"{c} {d}" for c, d in cols if (table, c) != drop_column)
            self.db.execute(f"CREATE TABLE {table} ({decl})")

    def meta(self, key: str, value: str) -> State:
        self.db.execute("INSERT INTO metadata VALUES (?, ?)", (key, value))
        return self

    def identity(self) -> State:
        return (
            self.meta("inbox_activation_after", BOUNDARY)
            .meta("inbox_account_id", str(ACCOUNT))
            .meta("inbox_deployment_id", DEP)
        )

    def job(
        self, key: str, state: str, *, kind: str = "", project: int = 101, iid: int = 7
    ) -> State:
        kind = kind or (
            "issue-note" if ":issue-note:" in key else "merge-request-discussion-note"
        )
        self.db.execute(
            "INSERT INTO jobs (source_key, source_kind, project_id, issue_iid, author_id, issue_url,"
            " command, state, discussion_id, lane_key, change_set_id, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 900, 'https://git.example.invalid/x', 'SECRET REQUEST TEXT', ?, ?,"
            " ?, ?, ?, ?)",
            (
                key,
                kind,
                project,
                iid,
                state,
                DISCUSSION if kind.startswith("merge") else None,
                key,
                key,
                NOW,
                NOW,
            ),
        )
        return self

    def status(
        self,
        key: str,
        *,
        note_id: int | None,
        revision: int,
        sent: int,
        marker: str = "",
    ) -> State:
        self.db.execute(
            "INSERT INTO job_status (source_key, body, marker, note_id, revision, sent_revision)"
            " VALUES (?, 'SECRET STATUS BODY', ?, ?, ?, ?)",
            (key, marker or handover.marker_for("ack", key), note_id, revision, sent),
        )
        return self

    def reply(self, key: str, kind: str, state: str, *, attempts: int = 0) -> State:
        self.db.execute(
            "INSERT INTO notifications (source_key, kind, body, marker, state, attempts, last_error,"
            " created_at, updated_at) VALUES (?, ?, 'SECRET REPLY BODY', ?, ?, ?, ?, ?, ?)",
            (
                key,
                kind,
                handover.marker_for(kind, key),
                state,
                attempts,
                "SECRET ERROR" if attempts else None,
                NOW,
                NOW,
            ),
        )
        return self

    def publication(
        self,
        key: str,
        project: int,
        branch: str,
        mr: int | None,
        *,
        repo: str = "repo",
        pushed: bool = True,
        terminal: int = 0,
        target: str = "main",
    ) -> State:
        self.db.execute(
            "INSERT INTO publications (source_key, project_id, repository, project_path,"
            " target_branch, base_commit, topic_branch, committed_sha, pushed_at, mr_iid, mr_url,"
            " last_error, terminal_failure, updated_at)"
            " VALUES (?, ?, ?, 'group/repo', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                key,
                project,
                repo,
                target,
                "a" * 40,
                branch,
                "b" * 40,
                NOW if pushed else None,
                mr,
                f"https://git.example.invalid/mr/{mr}" if mr else None,
                "SECRET ERROR" if terminal else None,
                terminal,
                NOW,
            ),
        )
        return self

    def inbox(
        self,
        todo: int,
        disposition: str,
        *,
        project: int = 101,
        target: str = "Issue",
        iid: int = 7,
        note: int | None = None,
        source_key: str | None = None,
    ) -> State:
        url = f"https://git.example.invalid/group/repo/-/issues/{iid}"
        if note is not None:
            url += f"#note_{note}"
        self.db.execute(
            "INSERT INTO inbox_notifications (account_id, project_id, todo_id, target_type,"
            " target_iid, target_url, action, source_key, disposition, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, 'mentioned', ?, ?, ?, ?)",
            (
                ACCOUNT,
                project,
                todo,
                target,
                iid,
                url,
                source_key,
                disposition,
                NOW,
                NOW,
            ),
        )
        return self

    def done(self) -> Path:
        self.db.commit()
        self.db.close()
        return self.path


def run(argv: list[str]) -> tuple[int, dict]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = handover.main(argv)
    line = buf.getvalue().strip()
    assert line.startswith("KHR_HANDOVER="), line
    return code, json.loads(line[len("KHR_HANDOVER=") :])


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="khr-handover-test-")
        self.tmp = Path(self._tmp.name)
        self.n = 0

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def state(self, **kw) -> State:
        self.n += 1
        return State(self.tmp / f"state{self.n}.sqlite3", **kw)

    def out(self) -> Path:
        self.n += 1
        return self.tmp / f"manifest{self.n}.json"

    def export(self, state: Path, *extra: str) -> tuple[int, dict, Path]:
        out = self.out()
        code, result = run(
            [
                "export",
                "--state",
                str(state),
                "--out",
                str(out),
                "--account-username",
                "bot-user",
                *extra,
            ]
        )
        return code, result, out

    def manifest(self, state: Path, *extra: str) -> dict:
        code, result, out = self.export(state, *extra)
        self.assertEqual(code, 0, result)
        return json.loads(out.read_text())

    def full_state(self) -> Path:
        s = self.state().identity()
        a = issue_key(101, 5001)
        b = mr_key(101, 12, 5002)
        c = issue_key(202, 6001)
        d = issue_key(101, 5003)
        s.job(a, "complete").status(a, note_id=8001, revision=4, sent=4).reply(
            a, "complete", "sent"
        )
        s.publication(a, 101, "codex/khrbot-demo-dep-a", 31, repo="spec")
        # A continuation job keeps the existing branch of another repository.
        s.publication(a, 303, "khr/earlier-topic", 77, repo="tools", target="dev")
        s.job(b, "publishing", iid=12).status(b, note_id=8002, revision=6, sent=5)
        s.publication(b, 101, "codex/khrbot-demo-dep-b", 12, repo="spec")
        s.publication(b, 404, "codex/khrbot-demo-dep-b", None, repo="cts", pushed=False)
        s.publication(b, 505, "codex/khrbot-demo-dep-b", None, repo="vvl", terminal=1)
        s.job(c, "failed", project=202, iid=3).status(
            c, note_id=None, revision=3, sent=0
        )
        s.reply(c, "failed", "pending", attempts=2)
        s.job(d, "rejected").reply(d, "rejected", "sent")
        s.inbox(1, "queued", note=5001, source_key=a)
        s.inbox(2, "superseded", note=5000)
        s.inbox(3, "historical", note=4000)
        s.inbox(4, "unauthorized", note=5004)
        s.inbox(5, "captured", note=5001, source_key=a)
        return s.done()


class StateMappingTests(Base):
    def test_every_state_maps(self) -> None:
        expected = {
            "complete": "done",
            "failed": "failed",
            "rejected": "rejected",
            "queued": "queued",
            "claimed": "running",
            "preparing": "running",
            "running": "running",
            "publishing": "publish-pending",
        }
        self.assertEqual(handover.STATE_MAP, expected)
        s = self.state().identity()
        for i, state in enumerate(expected):
            s.job(issue_key(101, 100 + i), state)
        s.inbox(1, "superseded", note=99)
        m = self.manifest(s.done())
        got = {r["noteId"]: r["state"] for r in m["requests"]}
        for i, state in enumerate(expected):
            self.assertEqual(got[100 + i], expected[state])
        self.assertEqual(got[99], "superseded")
        self.assertEqual(set(got.values()), set(validate_manifest.STATES))

    def test_unknown_state_refused(self) -> None:
        s = self.state().identity().job(issue_key(101, 1), "paused")
        code, result, out = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("unknown job state 'paused'", result["error"])
        self.assertFalse(out.exists())

    def test_unsupported_source_kind_refused(self) -> None:
        s = self.state().identity().job("todo:5", "complete", kind="todo")
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("unsupported source kind", result["error"])

    def test_superseded_without_note_anchor_refused(self) -> None:
        s = self.state().identity().inbox(1, "superseded", note=None)
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("no exact note anchor", result["error"])

    def test_job_id_must_agree_with_columns(self) -> None:
        s = self.state().identity().job(issue_key(101, 1), "complete", project=999)
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("differs from the job id", result["error"])

    def test_orphan_rows_refused(self) -> None:
        s = self.state().identity().reply(issue_key(101, 1), "complete", "pending")
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("unknown or rejected job", result["error"])


class SchemaTests(Base):
    def test_missing_table_refused(self) -> None:
        s = self.state(drop_table="job_status").identity()
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("missing tables ['job_status']", result["error"])

    def test_missing_column_refused(self) -> None:
        s = self.state(drop_column=("publications", "terminal_failure")).identity()
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn(
            "table publications: missing columns ['terminal_failure']", result["error"]
        )

    def test_unknown_table_and_column_refused(self) -> None:
        s = self.state().identity()
        s.db.execute("CREATE TABLE jobs_todo_v1 (x)")
        s.db.execute("ALTER TABLE jobs ADD COLUMN surprise TEXT")
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("unknown tables ['jobs_todo_v1']", result["error"])
        self.assertIn("unknown columns ['surprise']", result["error"])

    def test_unknown_metadata_key_refused(self) -> None:
        s = self.state().identity().meta("schema_version", "9")
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("unknown metadata keys", result["error"])

    def test_corrupt_db_refused(self) -> None:
        path = self.full_state()
        data = bytearray(path.read_bytes())
        for offset in range(4096, len(data), 7):
            data[offset] = 0xFF
        bad = self.tmp / "corrupt.sqlite3"
        bad.write_bytes(bytes(data))
        code, result, out = self.export(bad)
        self.assertEqual(code, 2)
        self.assertEqual(result["status"], "refused")
        self.assertFalse(out.exists())

    def test_not_a_database_refused(self) -> None:
        bad = self.tmp / "junk.sqlite3"
        bad.write_bytes(b"not sqlite at all" * 100)
        code, result, _ = self.export(bad)
        self.assertEqual(code, 2)
        self.assertIn("not a readable SQLite database", result["error"])

    def test_backup_is_not_modified(self) -> None:
        path = self.full_state()
        before = path.read_bytes()
        mtime = path.stat().st_mtime_ns
        self.manifest(path)
        run(["inspect", "--state", str(path)])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(path.stat().st_mtime_ns, mtime)
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir() if "state" in p.name), [path.name]
        )

    def test_wal_mode_backup_is_read(self) -> None:
        s = self.state()
        s.db.execute("PRAGMA journal_mode=WAL")
        s.identity().job(issue_key(101, 1), "complete")
        s.db.commit()
        s.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        m = self.manifest(s.done())
        self.assertEqual(len(m["requests"]), 1)


class OutputTests(Base):
    def test_out_inside_repo_refused(self) -> None:
        repo = Path(handover.__file__).resolve().parents[4]
        target = (
            repo / "container" / "skills" / "khr-handover" / "should-not-exist.json"
        )
        code, result = run(
            [
                "export",
                "--state",
                str(self.full_state()),
                "--out",
                str(target),
                "--account-username",
                "bot-user",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("inside the repository checkout", result["error"])
        self.assertFalse(target.exists())

    def test_out_inside_any_git_checkout_refused(self) -> None:
        other = self.tmp / "other-checkout"
        (other / ".git").mkdir(parents=True)
        code, result = run(
            [
                "export",
                "--state",
                str(self.full_state()),
                "--out",
                str(other / "m.json"),
                "--account-username",
                "bot-user",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("inside a git checkout", result["error"])

    def test_existing_out_refused(self) -> None:
        out = self.out()
        out.write_text("keep me")
        code, result = run(
            [
                "export",
                "--state",
                str(self.full_state()),
                "--out",
                str(out),
                "--account-username",
                "bot-user",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("existing path", result["error"])
        self.assertEqual(out.read_text(), "keep me")

    def test_existing_symlink_out_refused(self) -> None:
        out = self.out()
        out.symlink_to(self.tmp / "nowhere")
        code, result = run(
            [
                "export",
                "--state",
                str(self.full_state()),
                "--out",
                str(out),
                "--account-username",
                "bot-user",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("existing path", result["error"])

    def test_mode_0600_and_no_temp_left(self) -> None:
        code, _, out = self.export(self.full_state())
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        self.assertEqual(
            [p for p in self.tmp.iterdir() if p.name.startswith(".khr-handover-")], []
        )

    def test_deterministic_output(self) -> None:
        state = self.full_state()
        first = self.manifest(state)
        second = self.manifest(state)
        for m in (first, second):
            m["source"].pop("exportedAt")
        self.assertEqual(
            json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True)
        )
        _, _, out_a = self.export(state)
        _, _, out_b = self.export(state)
        strip = lambda p: [
            ln for ln in p.read_text().splitlines() if '"exportedAt"' not in ln
        ]
        self.assertEqual(strip(out_a), strip(out_b))

    def test_no_text_copied(self) -> None:
        _, _, out = self.export(self.full_state())
        text = out.read_text()
        for secret in ("SECRET", "example.invalid", "group/repo", "https://"):
            self.assertNotIn(secret, text)
        _, summary = run(["inspect", "--state", str(self.full_state())])
        dumped = json.dumps(summary)
        for secret in ("SECRET", "example.invalid", "group/repo"):
            self.assertNotIn(secret, dumped)


class ManifestContentTests(Base):
    def test_full_manifest(self) -> None:
        state = self.full_state()
        m = self.manifest(state)
        self.assertEqual(validate_manifest.validate(m), [])
        self.assertEqual(m["schema"], "khr-handover/1")
        self.assertEqual(m["source"]["deploymentId"], DEP)
        self.assertEqual(m["source"]["sourceSchema"], handover.SOURCE_SCHEMA)
        self.assertEqual(len(m["source"]["stateSha256"]), 64)
        self.assertEqual(m["activationAfter"], BOUNDARY)
        self.assertEqual(m["account"], {"username": "bot-user", "userId": ACCOUNT})
        keys = [(r["projectId"], r["noteId"]) for r in m["requests"]]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(
            keys, [(101, 5000), (101, 5001), (101, 5002), (101, 5003), (202, 6001)]
        )
        by_note = {r["noteId"]: r for r in m["requests"]}
        self.assertEqual(
            by_note[5001],
            {
                "projectId": 101,
                "noteableType": "Issue",
                "noteableIid": 7,
                "noteId": 5001,
                "jobId": issue_key(101, 5001),
                "state": "done",
                "replyNoteId": 8001,
                "topicBranch": "codex/khrbot-demo-dep-a",
                "mergeRequestIid": 31,
            },
        )
        self.assertEqual(by_note[5002]["noteableType"], "MergeRequest")
        self.assertEqual(by_note[5002]["state"], "publish-pending")
        self.assertEqual(by_note[5002]["mergeRequestIid"], 12)
        self.assertEqual(by_note[5000]["jobId"], None)
        self.assertEqual(by_note[5000]["state"], "superseded")
        self.assertIsNone(by_note[6001]["replyNoteId"])
        self.assertNotIn(4000, by_note)
        self.assertNotIn(5004, by_note)

    def test_publications(self) -> None:
        m = self.manifest(self.full_state())
        a, b = issue_key(101, 5001), mr_key(101, 12, 5002)
        pubs = m["publications"]
        keys = [(p["jobId"], p["projectId"], p["repository"]) for p in pubs]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(
            [(p["jobId"], p["projectId"], p["status"]) for p in pubs],
            [
                (a, 101, "mr-open"),
                (a, 303, "mr-open"),
                (b, 101, "mr-open"),
                (b, 404, "unpushed"),
                (b, 505, "failed"),
            ],
        )
        self.assertEqual(
            pubs[1],
            {
                "jobId": a,
                "projectId": 303,
                "repository": "tools",
                "topicBranch": "khr/earlier-topic",
                "targetBranch": "dev",
                "committedSha": "b" * 40,
                "pushed": True,
                "mergeRequestIid": 77,
                "status": "mr-open",
            },
        )
        self.assertFalse(pubs[3]["pushed"])
        by_job = {r["jobId"]: r for r in m["requests"] if r["jobId"]}
        self.assertEqual(by_job[a]["topicBranch"], "codex/khrbot-demo-dep-a")
        self.assertEqual(by_job[a]["mergeRequestIid"], 31)
        self.assertEqual(by_job[b]["mergeRequestIid"], 12)

    def test_publication_status_mapping(self) -> None:
        s = self.state().identity()
        key = issue_key(101, 1)
        s.job(key, "publishing")
        s.publication(key, 101, "t1", None, repo="r1", pushed=False)
        s.publication(key, 102, "t2", None, repo="r2", pushed=True)
        s.publication(key, 103, "t3", 9, repo="r3", pushed=True)
        s.publication(key, 104, "t4", 9, repo="r4", pushed=True, terminal=1)
        m = self.manifest(s.done())
        self.assertEqual(
            [p["status"] for p in m["publications"]],
            ["unpushed", "pushed", "mr-open", "failed"],
        )
        req = m["requests"][0]
        self.assertEqual((req["topicBranch"], req["mergeRequestIid"]), ("t1", None))

    def test_no_trigger_project_publication_leaves_nulls(self) -> None:
        s = self.state().identity()
        key = issue_key(101, 1)
        s.job(key, "complete").publication(key, 707, "t", 4, repo="other")
        m = self.manifest(s.done())
        self.assertEqual(m["requests"][0]["topicBranch"], None)
        self.assertEqual(m["requests"][0]["mergeRequestIid"], None)
        self.assertEqual(len(m["publications"]), 1)

    def test_partial_reply(self) -> None:
        for partial, final, pending in (
            ("pending", None, ["partial"]),
            ("sent", None, []),
            ("sent", "pending", ["complete"]),
            ("pending", "sent", ["partial"]),
        ):
            s = self.state().identity()
            key = issue_key(101, 1)
            s.job(key, "complete" if final else "publishing").reply(
                key, "partial", partial
            )
            if final:
                s.reply(key, "complete", final)
            m = self.manifest(s.done())
            self.assertEqual(
                [p["marker"] for p in m["pendingReplies"]],
                [handover.marker_for(k, key) for k in pending],
                (partial, final),
            )
            self.assertEqual(
                m["requests"][0]["state"], "done" if final else "publish-pending"
            )

    def test_unauthorized_disposition_accepted(self) -> None:
        s = self.state().identity().inbox(1, "unauthorized", note=55)
        m = self.manifest(s.done())
        self.assertEqual(m["requests"], [])
        self.assertIn("unauthorized", handover.INBOX_DISPOSITIONS)

    def test_inbox_link_to_unrelated_job_refused(self) -> None:
        done = issue_key(101, 1)
        mr_job = mr_key(101, 12, 3)
        cases = [
            # (disposition, inbox kwargs) -- each row names a job for another target.
            ("captured", {"note": 2, "source_key": done}),
            ("unresolved", {"note": 2, "source_key": done}),
            ("queued", {"note": 2, "source_key": done}),
            ("queued", {"note": 1, "project": 202, "source_key": done}),
            ("queued", {"note": 1, "iid": 8, "source_key": done}),
            ("queued", {"note": 1, "target": "MergeRequest", "source_key": done}),
            ("queued", {"note": None, "source_key": done}),
            (
                "queued",
                {"note": 3, "target": "MergeRequest", "iid": 13, "source_key": mr_job},
            ),
            ("captured", {"note": 2, "source_key": "demo-dep:p101:issue-note:999"}),
        ]
        for disposition, kw in cases:
            s = self.state().identity()
            s.job(done, "complete").job(mr_job, "complete", iid=12)
            s.inbox(1, disposition, **kw)
            code, result, out = self.export(s.done())
            self.assertEqual(code, 2, (disposition, kw))
            self.assertTrue(
                "different project, target or note" in result["error"]
                or "without a known job" in result["error"],
                result,
            )
            self.assertFalse(out.exists())

    def test_inbox_link_to_matching_job_accepted(self) -> None:
        done = issue_key(101, 1)
        mr_job = mr_key(101, 12, 3)
        s = self.state().identity()
        s.job(done, "complete").job(mr_job, "complete", iid=12)
        s.inbox(1, "queued", note=1, source_key=done)
        s.inbox(2, "captured", note=1, source_key=done)
        s.inbox(3, "queued", note=3, target="MergeRequest", iid=12, source_key=mr_job)
        self.assertEqual(len(self.manifest(s.done())["requests"]), 2)

    def test_mr_without_push_refused(self) -> None:
        key = issue_key(101, 1)
        s = self.state().identity().job(key, "publishing")
        s.publication(key, 101, "t", 9, pushed=False)
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("MR recorded without a push", result["error"])

    def test_second_publication_per_job_and_project_refused(self) -> None:
        key = issue_key(101, 1)
        s = self.state().identity().job(key, "complete")
        s.publication(key, 101, "t", 9, repo="a").publication(
            key, 101, "u", 10, repo="b"
        )
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn(
            "second publication for the same job and project", result["error"]
        )

    def test_open_inbox_without_job_refused(self) -> None:
        for disposition in ("captured", "unresolved"):
            s = self.state().identity()
            s.inbox(1, disposition, note=55).inbox(2, disposition, note=56)
            state = s.done()
            code, result, out = self.export(state)
            self.assertEqual(code, 2, disposition)
            self.assertIn("2 inbox item(s) are captured or unresolved", result["error"])
            self.assertIn("let the source drain or resolve them", result["error"])
            self.assertFalse(out.exists())
            code, summary = run(["inspect", "--state", str(state)])
            self.assertEqual(code, 2)
            self.assertEqual(summary["openWork"]["inboxWithoutJob"], 2)
            self.assertEqual(summary["inboxByDisposition"], {disposition: 2})

    def test_pending_replies(self) -> None:
        m = self.manifest(self.full_state())
        self.assertEqual(
            m["pendingReplies"],
            [
                {
                    "projectId": 101,
                    "noteableType": "MergeRequest",
                    "noteableIid": 12,
                    "jobId": mr_key(101, 12, 5002),
                    "marker": handover.marker_for("ack", mr_key(101, 12, 5002)),
                },
                {
                    "projectId": 202,
                    "noteableType": "Issue",
                    "noteableIid": 3,
                    "jobId": issue_key(202, 6001),
                    "marker": handover.marker_for("ack", issue_key(202, 6001)),
                },
                {
                    "projectId": 202,
                    "noteableType": "Issue",
                    "noteableIid": 3,
                    "jobId": issue_key(202, 6001),
                    "marker": handover.marker_for("failed", issue_key(202, 6001)),
                },
            ],
        )

    def test_inspect_summary(self) -> None:
        code, s = run(["inspect", "--state", str(self.full_state())])
        self.assertEqual(code, 0, s)
        self.assertEqual(s["sourceSchema"], handover.SOURCE_SCHEMA)
        self.assertEqual(
            s["jobsBySourceState"],
            {"complete": 1, "failed": 1, "publishing": 1, "rejected": 1},
        )
        self.assertEqual(s["openWork"]["nonTerminalJobs"], [mr_key(101, 12, 5002)])
        self.assertEqual(len(s["openWork"]["pendingReplies"]), 3)
        self.assertEqual(len(s["openWork"]["publications"]), 5)
        self.assertEqual(s["openWork"]["inboxWithoutJob"], 0)
        self.assertEqual(s["inboxByDisposition"]["captured"], 1)
        self.assertEqual(s["problems"], [])

    def test_inspect_reports_problems(self) -> None:
        s = self.state().identity().job(issue_key(101, 1), "paused")
        code, summary = run(["inspect", "--state", str(s.done())])
        self.assertEqual(code, 2)
        self.assertTrue(summary["problems"])

    def test_missing_identity_needs_flags(self) -> None:
        state = self.state().job(issue_key(101, 1), "complete").done()
        code, result, _ = self.export(state)
        self.assertEqual(code, 2)
        self.assertIn("--deployment-id", result["error"])
        code, result, _ = self.export(state, "--deployment-id", DEP)
        self.assertIn("--account-id", result["error"])
        code, result, _ = self.export(
            state, "--deployment-id", DEP, "--account-id", "77"
        )
        self.assertIn("--activation-after", result["error"])
        m = self.manifest(
            state,
            "--deployment-id",
            DEP,
            "--account-id",
            "77",
            "--activation-after",
            "2031-01-01T00:00:00Z",
        )
        self.assertEqual(m["account"]["userId"], 77)
        self.assertEqual(m["activationAfter"], "2031-01-01T00:00:00Z")

    def test_flags_never_override_state(self) -> None:
        state = self.state().identity().done()
        for flag, value in (
            ("--deployment-id", "other-dep"),
            ("--account-id", "1"),
            ("--activation-after", "2030-01-02T03:04:06+00:00"),
        ):
            code, result, _ = self.export(state, flag, value)
            self.assertEqual(code, 2, flag)
            self.assertIn("differs", result["error"])
        self.manifest(state, "--activation-after", "2030-01-02T03:04:05.000001Z")

    def test_naive_activation_flag_refused(self) -> None:
        state = (
            self.state()
            .meta("inbox_account_id", "5")
            .meta("inbox_deployment_id", DEP)
            .done()
        )
        code, result, _ = self.export(
            state, "--activation-after", "2031-01-01T00:00:00"
        )
        self.assertEqual(code, 2)
        self.assertIn("time zone", result["error"])

    def test_username_required(self) -> None:
        out = self.out()
        code, result = run(
            ["export", "--state", str(self.full_state()), "--out", str(out)]
        )
        self.assertEqual(code, 2)
        self.assertIn("--account-username", result["error"])

    def test_foreign_deployment_jobs_refused(self) -> None:
        s = self.state().identity().job("legacy:p101:issue-note:9", "complete")
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("other deployment ids", result["error"])

    def test_status_marker_mismatch_refused(self) -> None:
        key = issue_key(101, 1)
        s = self.state().identity().job(key, "queued")
        s.status(
            key, note_id=None, revision=1, sent=0, marker="<!-- khrbot:ack:other -->"
        )
        code, result, _ = self.export(s.done())
        self.assertEqual(code, 2)
        self.assertIn("status marker differs", result["error"])


class MarkerTests(unittest.TestCase):
    def setUp(self) -> None:
        import re

        self.rx = re.compile(handover.REPLY_MARKER_PATTERN)

    def test_matches_markers_built_the_source_way(self) -> None:
        for kind in ("ack", "complete", "failed", "rejected"):
            for key in (issue_key(101, 5001), mr_key(202, 12, 6001)):
                marker = handover.marker_for(kind, key)
                m = self.rx.fullmatch(marker)
                self.assertIsNotNone(m, marker)
                self.assertEqual(m.group(1), kind)
                self.assertEqual(m.group(2), key)
                body = f"Job status: complete\n\n{marker}"
                self.assertEqual(self.rx.search(body).group(2), key)

    def test_rejects_near_misses(self) -> None:
        key = issue_key(101, 5001)
        near = [
            f"<!-- khrbot:done:{key} -->",
            f"<!-- khrbotnv:ack:{key} -->",
            f"<!--khrbot:ack:{key} -->",
            f"<!-- khrbot:ack:{key}-->",
            f"<!-- KHRBOT:ack:{key} -->",
            f"<!-- khrbot:ack:{DEP}:101:issue-note:5001 -->",
            f"<!-- khrbot:ack:{DEP}:p101:issue-description:5001 -->",
            f"<!-- khrbot:ack:{DEP}:p101:issue-note:abc -->",
            f"<!-- khrbot:ack:{DEP}:p101:merge-request-discussion-note:12:5001 -->",
            f"<!-- khrbot:ack:{DEP}:p101:merge-request-discussion-note:12:XYZ:5001 -->",
            "<!-- khrbot:ack:de p:p101:issue-note:5001 -->",
            f"<!-- khrbot:ack:{key} --> trailing",
            "<!-- khrbot:ack: -->",
        ]
        for marker in near:
            self.assertIsNone(self.rx.fullmatch(marker), marker)

    def test_partial_kind(self) -> None:
        marker = handover.marker_for("partial", issue_key(101, 1))
        self.assertEqual(self.rx.fullmatch(marker).group(1), "partial")
        self.assertIsNone(self.rx.fullmatch(marker.replace("partial", "partially")))

    def test_portable_syntax(self) -> None:
        self.assertNotIn("(?P", handover.REPLY_MARKER_PATTERN)


class ValidatorTests(Base):
    def good(self) -> dict:
        return self.manifest(self.full_state())

    def test_valid_manifest(self) -> None:
        self.assertEqual(validate_manifest.validate(self.good()), [])

    def test_rejects_contract_violations(self) -> None:
        cases = [
            (lambda m: m.update(schema="khr-handover/2"), "schema"),
            (lambda m: m.update(extra=1), "unknown keys"),
            (lambda m: m.pop("account"), "missing keys"),
            (lambda m: m["source"].update(stateSha256="ABC"), "stateSha256"),
            (
                lambda m: m["source"].update(exportedAt="2030-01-01T00:00:00+00:00"),
                "exportedAt",
            ),
            (lambda m: m["source"].update(deploymentId="a b"), "deploymentId"),
            (
                lambda m: m.update(activationAfter="2030-01-01T00:00:00"),
                "activationAfter",
            ),
            (lambda m: m["account"].update(userId=True), "userId"),
            (lambda m: m["account"].update(userId=0), "userId"),
            (lambda m: m["requests"][0].update(state="pending"), "state"),
            (lambda m: m["requests"][0].update(noteableType="Epic"), "noteableType"),
            (lambda m: m["requests"][0].update(noteId="5"), "noteId"),
            (lambda m: m["requests"][0].update(replyNoteId=-1), "replyNoteId"),
            (lambda m: m["requests"][0].update(topicBranch=""), "topicBranch"),
            (lambda m: m["requests"][0].update(body="x"), "unknown keys"),
            (lambda m: m["requests"].reverse(), "not sorted"),
            (lambda m: m["requests"].append(dict(m["requests"][-1])), "duplicate"),
            (lambda m: m["pendingReplies"].reverse(), "not sorted"),
            (
                lambda m: m["pendingReplies"][0].update(marker="<!-- x -->"),
                "replyMarkerPattern",
            ),
            (
                lambda m: m["pendingReplies"][0].update(noteableIid=99),
                "differs from its request",
            ),
            (lambda m: m["pendingReplies"][0].update(jobId="nope"), "jobId"),
            (lambda m: m.update(replyMarkerPattern="("), "must equal the source"),
            (lambda m: m.update(requests={}), "must be a list"),
            (lambda m: m.pop("publications"), "missing keys"),
            (lambda m: m.update(publications={}), "publications: must be a list"),
            (lambda m: m["publications"].reverse(), "not sorted"),
            (
                lambda m: m["publications"].append(dict(m["publications"][-1])),
                "duplicate",
            ),
            (lambda m: m["publications"][0].update(status="open"), "status"),
            (lambda m: m["publications"][0].update(pushed="yes"), "pushed"),
            (lambda m: m["publications"][0].update(committedSha="xyz"), "committedSha"),
            (lambda m: m["publications"][0].update(repository=""), "repository"),
            (lambda m: m["publications"][0].update(extra=1), "unknown keys"),
            (
                lambda m: m["publications"][0].update(mergeRequestIid=None),
                "mr-open needs",
            ),
            (lambda m: m["publications"][3].update(pushed=True), "unpushed needs"),
            (
                lambda m: m["publications"][0].update(jobId="nope"),
                "jobId has no request",
            ),
            (lambda m: m["publications"][0].update(topicBranch="x"), "trigger-project"),
            (lambda m: m["requests"][1].update(mergeRequestIid=999), "trigger-project"),
        ]
        for mutate, needle in cases:
            m = self.good()
            mutate(m)
            problems = validate_manifest.validate(m)
            self.assertTrue(problems, needle)
            self.assertTrue(any(needle in p for p in problems), (needle, problems))

    def test_marker_job_id_compared_exactly(self) -> None:
        # A marker for job "...:12" must not satisfy a jobId that is a prefix of it.
        s = self.state().identity()
        short, long_ = issue_key(101, 12), issue_key(101, 123)
        s.job(short, "queued").status(short, note_id=None, revision=1, sent=0)
        s.job(long_, "queued")
        m = self.manifest(s.done())
        self.assertEqual(validate_manifest.validate(m), [])
        m["pendingReplies"][0]["marker"] = handover.marker_for("ack", long_)
        problems = validate_manifest.validate(m)
        self.assertTrue(any("differs from jobId" in p for p in problems), problems)
        m["replyMarkerPattern"] = "<!-- khrbot:.* -->"
        problems = validate_manifest.validate(m)
        self.assertTrue(any("differs from jobId" in p for p in problems), problems)

    def test_request_identity(self) -> None:
        def req(m: dict, note: int) -> dict:
            return next(r for r in m["requests"] if r["noteId"] == note)

        cases = [
            (
                lambda m: req(m, 5001).update(
                    jobId=issue_key(101, 5001).replace(DEP, "other")
                ),
                "deployment differs",
            ),
            (lambda m: m["source"].update(deploymentId="other"), "deployment differs"),
            (
                lambda m: req(m, 5001).update(jobId=issue_key(101, 5009)),
                "noteId differs",
            ),
            (
                lambda m: req(m, 5001).update(jobId=issue_key(102, 5001)),
                "projectId differs",
            ),
            (
                lambda m: req(m, 5001).update(jobId=mr_key(101, 7, 5001)),
                "noteableType differs",
            ),
            (lambda m: req(m, 5002).update(noteableIid=13), "MR iid differs"),
            (lambda m: req(m, 5001).update(jobId="free-text"), "source job id form"),
            (
                lambda m: req(m, 5000).update(jobId=issue_key(101, 5000)),
                "null for a superseded",
            ),
            (lambda m: req(m, 5001).update(jobId=None), "unless superseded"),
        ]
        for mutate, needle in cases:
            m = self.good()
            mutate(m)
            problems = validate_manifest.validate(m)
            self.assertTrue(any(needle in p for p in problems), (needle, problems))

    def test_pattern_checked_without_pending_replies(self) -> None:
        s = self.state().identity().job(issue_key(101, 1), "complete")
        m = self.manifest(s.done())
        self.assertEqual(m["pendingReplies"], [])
        self.assertEqual(
            m["replyMarkerPattern"], validate_manifest.REPLY_MARKER_PATTERN
        )
        self.assertEqual(
            handover.REPLY_MARKER_PATTERN, validate_manifest.REPLY_MARKER_PATTERN
        )
        m["replyMarkerPattern"] = "<!-- khrbot:(.*):(.*) -->"
        self.assertIn(
            "replyMarkerPattern: must equal the source marker pattern exactly",
            validate_manifest.validate(m),
        )

    def test_publication_rules(self) -> None:
        m = self.good()
        m["publications"][0]["pushed"] = False
        self.assertTrue(
            any("mr-open needs" in p for p in validate_manifest.validate(m))
        )
        m = self.good()
        dup = dict(
            m["publications"][0],
            repository="zzz",
            mergeRequestIid=None,
            status="failed",
        )
        m["publications"].insert(1, dup)
        self.assertTrue(
            any(
                "duplicate (jobId, projectId)" in p
                for p in validate_manifest.validate(m)
            )
        )

    def test_not_an_object(self) -> None:
        self.assertEqual(
            validate_manifest.validate([]), ["manifest: must be an object"]
        )

    def test_cli(self) -> None:
        _, _, out = self.export(self.full_state())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(validate_manifest.main([str(out)]), 0)
        self.assertEqual(buf.getvalue().strip(), "valid")
        bad = self.tmp / "bad.json"
        bad.write_text(json.dumps({"schema": "x"}))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(validate_manifest.main([str(bad)]), 1)
        junk = self.tmp / "junk.json"
        junk.write_text("{")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(validate_manifest.main([str(junk)]), 2)


if __name__ == "__main__":
    os.umask(0o022)
    unittest.main()
