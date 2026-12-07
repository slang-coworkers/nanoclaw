"""Regressions for the seventh review round: legacy snapshots and lane starvation."""

from __future__ import annotations

import json

from fake_gitlab import Status
from test_pipeline import Base
from world import ALICE, PID, note, routes, set_todos, todo

ISSUE5 = f"/api/v4/projects/{PID}/issues/5"
ISSUE9 = f"/api/v4/projects/{PID}/issues/9"


def plant_legacy_snapshot(store, routes, previous: str | None = None) -> None:
    """A completed snapshot for n24 that missed n11 (an offset shift)."""
    missed = [d for d in routes[f"{ISSUE5}/discussions"] if d["id"] != "d11"]
    store.db.execute(
        "INSERT INTO snapshot_progress(project_id, note_id, next_page, discussions, "
        "previous_ids, updated_at) VALUES (?, 24, 0, ?, ?, '2026-12-01T00:00:00Z')",
        (PID, json.dumps(missed), previous),
    )
    store.db.commit()


class LegacySnapshotTests(Base):
    """A snapshot with no stability evidence is never used as complete."""

    def test_migration_drops_a_legacy_complete_snapshot(self) -> None:
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.check_state()
        plant_legacy_snapshot(it.store, self.env.routes)
        it.store.close()
        self.stores.remove(it.store)
        it = self.intake()  # the upgrade: a new process opens the old file
        it.check_state()
        self.assertEqual(it.store.snapshot_progress(PID, 24), (1, "[]", None))
        for _ in range(4):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])

    def test_complete_row_without_evidence_is_read_again(self) -> None:
        # The row appears after the open, so only the read path can catch it.
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.check_state()
        plant_legacy_snapshot(it.store, self.env.routes)
        for _ in range(4):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])

    def test_evidence_that_does_not_match_is_read_again(self) -> None:
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.check_state()
        plant_legacy_snapshot(it.store, self.env.routes, previous='["d10"]')
        for _ in range(4):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])


class LaneRotationTests(Base):
    """A lane that fails every poll does not starve the next lane."""

    def setUp(self) -> None:
        super().setUp()
        self.env.config_doc["snapshotPagesPerPoll"] = 1
        self.env.config_doc["drainRequests"] = 5
        self.env.config_doc["maxRequestsPerProject"] = 6
        r = self.env.routes
        r[f"{ISSUE5}/discussions"] = Status(403)
        notes = [
            note(150, ALICE, "plain"),
            note(155, ALICE, "plain"),
            note(160, ALICE, "@bot go"),
        ]
        r[ISSUE9] = {
            "project_id": PID,
            "iid": 9,
            "title": "I",
            "labels": [],
            "description": "d",
        }
        r[f"{ISSUE9}/discussions"] = [
            {"id": f"d{n['id']}", "individual_note": True, "notes": [n]} for n in notes
        ]
        for n in notes:
            r[f"{ISSUE9}/notes/{n['id']}"] = n
        set_todos(r, [todo(1, 11), todo(2, 160, iid=9)])

    def test_failing_lane_does_not_starve_the_next(self) -> None:
        it = self.intake()
        for _ in range(30):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i9-n160"])
        # The failing lane keeps its request: queued, not dropped.
        self.assertIsNone(it.store.get(PID, 11))
        self.assertIn(11, [r["note_id"] for r in it.store.queued(PID)])

    def test_order_inside_a_lane_is_kept(self) -> None:
        # Issue 5 is healthy here: its two requests keep their note order.
        self.env.routes[f"{ISSUE5}/discussions"] = routes()[f"{ISSUE5}/discussions"]
        set_todos(self.env.routes, [todo(1, 11), todo(2, 24), todo(3, 160, iid=9)])
        it = self.intake()
        for _ in range(150):
            it.poll_once()
        jobs = self.jobs()
        self.assertEqual(sorted(jobs), ["p7-i5-n11", "p7-i5-n24", "p7-i9-n160"])
        self.assertLess(jobs.index("p7-i5-n11"), jobs.index("p7-i5-n24"))

    def test_dry_run_keeps_the_cursor_in_memory(self) -> None:
        it = self.intake(dry_run=True)
        for _ in range(30):
            it.poll_once()
        self.assertEqual(it.would_inject, ["p7-i9-n160"])
        self.assertFalse(self.env.state_dir.exists())
