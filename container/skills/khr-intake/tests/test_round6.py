"""Regressions for the sixth review round: snapshot stability and dry-run dedupe."""

from __future__ import annotations

import json
import urllib.parse
from typing import Any

from intake import _cand
from test_pipeline import Base
from world import ALICE, PID, note, set_todos, todo

BASE = f"/api/v4/projects/{PID}/issues/9"


class StableSnapshotTests(Base):
    """A discussion deleted mid-traversal must not hide an earlier request."""

    def setUp(self) -> None:
        super().setUp()
        self.env.fake.page_size = 100  # GitLab's per_page
        self.env.config_doc["snapshotPagesPerPoll"] = 1  # one page per poll
        # 100 plain discussions, then n150 (101st) and n160 (102nd, the
        # trigger). Only n160 has a to-do.
        notes = [note(40 + i, ALICE, f"plain comment {i}") for i in range(100)]
        notes += [
            note(150, ALICE, "@bot first request"),
            note(160, ALICE, "@bot second"),
        ]
        self.discussions = [
            {"id": f"d{n['id']}", "individual_note": True, "notes": [n]} for n in notes
        ]
        self.page_one_reads = 0
        self.deleted = False
        r = self.env.routes
        r[BASE] = {
            "project_id": PID,
            "iid": 9,
            "title": "Issue",
            "labels": [],
            "description": "d",
        }
        r[f"{BASE}/discussions"] = self.listing
        for n in notes:
            r[f"{BASE}/notes/{n['id']}"] = n
        set_todos(r, [todo(1, 160, iid=9)])

    def listing(self) -> list[dict[str, Any]]:
        # Serve page 1 as it is, then delete one page-1 discussion: n150
        # moves onto page 1, which this traversal already read.
        query = urllib.parse.parse_qs(
            urllib.parse.urlsplit(self.env.fake.requests[-1]).query
        )
        if query.get("page") == ["1"]:
            self.page_one_reads += 1
        elif self.page_one_reads == 1 and not self.deleted:
            # Page 1 was read once; d40 goes before page 2 is served.
            self.deleted = True
            self.discussions = [d for d in self.discussions if d["id"] != "d40"]
        return self.discussions

    def test_deleted_discussion_cannot_reorder_requests(self) -> None:
        it = self.intake()
        for _ in range(12):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i9-n150", "p7-i9-n160"])
        unstable = [e for e in self.env.events() if e["event"] == "snapshot-unstable"]
        self.assertTrue(unstable)

    def test_hold_survives_a_restart(self) -> None:
        it = self.intake()
        for _ in range(3):
            it.poll_once()
        self.assertEqual(self.env.sent, [])
        _, _, previous = it.store.snapshot_progress(PID, 160)
        self.assertIsNotNone(previous)
        it.store.close()
        self.stores.remove(it.store)
        it = self.intake()  # a new process
        self.assertEqual(it.store.snapshot_progress(PID, 160)[2], previous)
        for _ in range(12):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i9-n150", "p7-i9-n160"])

    def test_one_traversal_alone_never_releases(self) -> None:
        # Stable listing, but the page budget ends after the first traversal:
        # the request waits for the second one.
        self.deleted = True  # a stable listing
        it = self.intake()
        for _ in range(2):
            it.poll_once()
        self.assertEqual(self.env.sent, [])
        self.assertIsNone(it.store.get(PID, 160))
        evidence = json.loads(it.store.snapshot_progress(PID, 160)[2])
        self.assertEqual(len(evidence["ids"]), 102)


class DryRunDedupeTests(Base):
    """A dry run on a durable queue reports each request once."""

    def test_durable_queue_is_not_processed_twice(self) -> None:
        self.env.config_doc["maxPagesPerScan"] = 20  # one full sweep
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.gl.set_budget(100)
        it.check_state()
        for source in it.sources:
            source.poll(PID, it.store)  # discovery only, then stop
        self.assertEqual(it.store.queue_size(), 1)
        it.store.close()
        self.stores.remove(it.store)
        dry = self.intake(dry_run=True)
        dry.poll_once()
        self.assertEqual(dry.would_inject, ["p7-i5-n11", "p7-i5-n24"])
        dry.poll_once()
        self.assertEqual(dry.would_inject, ["p7-i5-n11", "p7-i5-n24"])
        self.assertEqual(self.env.sent, [])

    def test_queued_merges_durable_and_memory_rows(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        it = self.intake()
        it.gl.set_budget(100)
        it.check_state()
        for source in it.sources:
            source.poll(PID, it.store)
        it.store.close()
        self.stores.remove(it.store)
        dry = self.intake(dry_run=True)
        dry.check_state()
        rows = dry.store.queued(PID)
        dry.store.enqueue([_cand(rows[0])])  # the same key again, in memory
        self.assertEqual([r["note_id"] for r in dry.store.queued(PID)], [11])
