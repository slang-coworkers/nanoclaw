"""Regression for the fifth review round: a to-do skipped by offset paging."""

from __future__ import annotations

from test_pipeline import Base
from world import PID, set_todos, todo


class OffsetPagingTests(Base):
    """The snapshot, not to-do coverage, decides what came first on a thread."""

    def setUp(self) -> None:
        super().setUp()
        self.env.fake.page_size = 100  # GitLab's per_page
        self.env.config_doc["maxPagesPerScan"] = 1  # one page per poll
        # 101 pending to-dos: n24 first, 99 for a note intake rejects (n12),
        # and n11's to-do as the 101st, on page 2.
        self.pending = (
            [todo(1, 24)] + [todo(i, 12) for i in range(2, 101)] + [todo(101, 11)]
        )
        set_todos(self.env.routes, self.pending)

    def complete_one_on_page_one(self) -> None:
        """The source bot marks to-do 2 done: n11's to-do moves up to page 1."""
        done = dict(self.pending[1], state="done")
        set_todos(self.env.routes, [t for t in self.pending if t["id"] != 2] + [done])

    def test_101st_todo_skipped_by_paging_still_runs_first(self) -> None:
        it = self.intake()
        it.poll_once()  # page 1 of pending/mentioned: n24 and n12, not n11
        self.complete_one_on_page_one()
        for _ in range(6):
            it.poll_once()
        # Page 2 came back empty, so the to-dos never showed n11. The snapshot
        # of the thread did, before n24 was released.
        todo_pages = [
            u
            for u in self.env.fake.requests
            if "state=pending" in u and "action=mentioned" in u
        ]
        self.assertTrue(any("page=2" in u for u in todo_pages))
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])
        self.assertEqual(it.store.get(PID, 11)["status"], "injected")
        found = [e for e in self.env.events() if e["event"] == "snapshot-found-earlier"]
        self.assertTrue(found and 11 in found[0]["earlier"])

    def test_earlier_notes_pass_every_gate(self) -> None:
        # Unauthorized, bot, empty and model-block notes before n24 are found
        # the same way, and each is rejected by its own gate.
        it = self.intake()
        it.poll_once()
        self.complete_one_on_page_one()
        for _ in range(6):
            it.poll_once()
        reasons = {n: it.store.get(PID, n)["reason"] for n in (12, 14, 16, 20, 21, 22)}
        self.assertEqual(
            reasons,
            {
                12: "unauthorized",
                14: "bot-author",
                16: "empty-command",
                20: "model-override-unsupported",
                21: "unknown-model",
                22: "invalid-model-block",
            },
        )
        # Not requests at all: no row (no mention, system, self, historical).
        for n in (10, 13, 15, 17, 18, 19, 23):
            self.assertIsNone(it.store.get(PID, n), n)

    def test_dry_run_finds_the_skipped_note(self) -> None:
        self.env.config_doc["maxPagesPerScan"] = 20  # one full sweep in one poll
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake(dry_run=True)
        it.poll_once()
        self.assertEqual(it.would_inject, ["p7-i5-n11", "p7-i5-n24"])
