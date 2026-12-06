"""Regressions for the eighth review round: the handover contract, dry-run clears."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

import handover
from intake import _evidence
from state import DB_NAME, Store
from test_pipeline import Base
from world import PID, set_todos, todo

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "producer-manifest.json"
# The producer's validator, when its skill is in the same tree. An operator can
# point at another checkout with KHR_HANDOVER_VALIDATOR.
VALIDATOR = Path(
    os.environ.get(
        "KHR_HANDOVER_VALIDATOR",
        HERE.parents[1] / "khr-handover" / "scripts" / "validate_manifest.py",
    )
)
# The producer's test fixture identity (khr-handover tests: DEP, ACCOUNT, BOUNDARY).
ACCOUNT = {"username": "bot-user", "userId": 4242}
BOUNDARY = handover.parse_ts("2030-01-02T03:04:05.000001+00:00")
FAILED_JOB = "demo-dep:p202:issue-note:6001"


class ProducerContractTests(unittest.TestCase):
    """The marker pattern and the manifest come from the producer, unchanged."""

    @unittest.skipUnless(
        VALIDATOR.is_file(),
        "khr-handover/scripts/validate_manifest.py is not in this tree "
        "(the producer skill is on another branch until both merge)",
    )
    def test_marker_pattern_equals_the_producer_constant(self) -> None:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(VALIDATOR.parent))
        try:
            spec = importlib.util.spec_from_file_location("khr_producer", VALIDATOR)
            assert spec and spec.loader
            producer = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(producer)
        finally:
            sys.path.remove(str(VALIDATOR.parent))
        self.assertEqual(handover.REPLY_MARKER_PATTERN, producer.REPLY_MARKER_PATTERN)

    def test_fixture_carries_the_pattern(self) -> None:
        doc = json.loads(FIXTURE.read_bytes())
        self.assertEqual(doc["replyMarkerPattern"], handover.REPLY_MARKER_PATTERN)


class ProducerManifestImportTests(unittest.TestCase):
    """A manifest from the producer's export path, byte for byte, imports."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.store = Store(self.dir / "state")

    def tearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def replies(self) -> list[tuple[str, str]]:
        return [
            (r[0], r[1])
            for r in self.store.db.execute(
                "SELECT job_id, kind FROM pending_replies ORDER BY job_id, kind"
            )
        ]

    def test_producer_manifest_imports(self) -> None:
        doc = handover.validate(FIXTURE.read_bytes(), ACCOUNT, BOUNDARY)
        counts = handover.apply(self.store, doc)
        self.assertEqual(counts["recorded"], len(doc["requests"]))
        # The failed job owes both its ack and its failed reply.
        self.assertIn((FAILED_JOB, "ack"), self.replies())
        self.assertIn((FAILED_JOB, "failed"), self.replies())
        self.assertEqual(len(self.replies()), 3)

    def test_newer_manifest_drops_absent_replies(self) -> None:
        handover.apply(
            self.store, handover.validate(FIXTURE.read_bytes(), ACCOUNT, BOUNDARY)
        )
        newer = json.loads(FIXTURE.read_bytes())
        newer["source"]["exportedAt"] = "2030-03-01T00:00:00Z"
        newer["source"]["stateSha256"] = "b" * 64
        newer["pendingReplies"] = [
            r
            for r in newer["pendingReplies"]
            if not (r["jobId"] == FAILED_JOB and ":failed:" in r["marker"])
        ]
        raw = json.dumps(newer).encode()
        handover.apply(self.store, handover.validate(raw, ACCOUNT, BOUNDARY))
        self.assertIn((FAILED_JOB, "ack"), self.replies())
        self.assertNotIn((FAILED_JOB, "failed"), self.replies())
        self.assertEqual(len(self.replies()), 2)

    def test_same_kind_twice_is_still_refused(self) -> None:
        doc = json.loads(FIXTURE.read_bytes())
        doc["pendingReplies"].append(copy.deepcopy(doc["pendingReplies"][-1]))
        with self.assertRaises(handover.ManifestError):
            handover.validate(json.dumps(doc).encode(), ACCOUNT, BOUNDARY)


class PendingReplyMigrationTests(unittest.TestCase):
    """A state file keyed by (project, job) is rekeyed on open, rows kept."""

    def test_old_table_is_rekeyed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            db = sqlite3.connect(state / DB_NAME)
            db.execute(
                "CREATE TABLE pending_replies (project_id INTEGER NOT NULL, "
                "noteable_type TEXT NOT NULL, noteable_iid INTEGER NOT NULL, "
                "job_id TEXT NOT NULL, marker TEXT NOT NULL, "
                "PRIMARY KEY (project_id, job_id))"
            )
            db.execute(
                "INSERT INTO pending_replies VALUES (202, 'Issue', 3, ?, ?)",
                (FAILED_JOB, f"<!-- khrbot:ack:{FAILED_JOB} -->"),
            )
            db.execute(
                "CREATE TABLE handover_imports (state_sha256 TEXT PRIMARY KEY, "
                "deployment_id TEXT NOT NULL, exported_at TEXT NOT NULL, "
                "source_schema TEXT NOT NULL, imported_at TEXT NOT NULL, "
                "requests INTEGER NOT NULL)"
            )
            db.execute(
                "INSERT INTO handover_imports VALUES "
                "(?, 'demo-dep', '2030-02-01T00:00:00Z', 's', 'x', 5)",
                ("c" * 64,),
            )
            db.commit()
            db.close()
            store = Store(state)
            try:
                rows = store.db.execute(
                    "SELECT job_id, kind FROM pending_replies"
                ).fetchall()
                self.assertEqual([tuple(r) for r in rows], [(FAILED_JOB, "ack")])
                store.db.execute(
                    "INSERT INTO pending_replies(project_id, noteable_type, "
                    "noteable_iid, job_id, kind, marker) VALUES (202, 'Issue', 3, ?, "
                    "'failed', ?)",
                    (FAILED_JOB, f"<!-- khrbot:failed:{FAILED_JOB} -->"),
                )
            finally:
                store.close()


class DryRunClearTests(Base):
    """A dry run's clear hides the durable snapshot instead of showing it again."""

    def test_dry_run_recovers_after_a_crash_left_a_bad_snapshot(self) -> None:
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.check_state()
        # A complete, stable snapshot that lacks the trigger d24: the process
        # crashed after saving it and before clearing it.
        listing = self.env.routes[f"/api/v4/projects/{PID}/issues/5/discussions"]
        bad = [d for d in listing if d["id"] != "d24"]
        ids = _evidence({d["id"]: d for d in bad}, 24)
        it.store.save_snapshot_progress(PID, 24, 0, json.dumps(bad), ids)
        it.store.close()
        self.stores.remove(it.store)
        dry = self.intake(dry_run=True)
        for _ in range(4):
            dry.poll_once()
        self.assertEqual(dry.would_inject, ["p7-i5-n11", "p7-i5-n24"])
        # The durable row is untouched: a dry run writes nothing.
        check = Store(self.env.state_dir)
        try:
            self.assertEqual(check.snapshot_progress(PID, 24)[0], 0)
        finally:
            check.close()

    def test_readonly_clear_overrides_the_durable_row(self) -> None:
        it = self.intake()
        it.check_state()
        it.store.save_snapshot_progress(PID, 24, 0, "[]", "[]")
        it.store.close()
        self.stores.remove(it.store)
        ro = Store(self.env.state_dir, readonly=True)
        try:
            ro.clear_snapshot_progress(PID, 24)
            self.assertEqual(ro.snapshot_progress(PID, 24), (1, "[]", None))
        finally:
            ro.close()
