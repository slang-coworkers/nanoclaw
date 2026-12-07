"""Regressions for the eleventh review round: lost access is not deletion."""

from __future__ import annotations

import unittest
from typing import Any

import test_hardening
from fake_gitlab import Status
from test_pipeline import Base
from world import PID, set_todos, todo

ISSUE5 = f"/api/v4/projects/{PID}/issues/5"
LOST = (ISSUE5, f"{ISSUE5}/notes/11", f"{ISSUE5}/notes/24", f"{ISSUE5}/discussions")


class LostAccessTests(Base):
    """A parent that cannot be read holds the request; it never ends it."""

    def lose(self, status: int) -> dict[str, Any]:
        saved = {k: self.env.routes[k] for k in LOST}
        for k in LOST:
            self.env.routes[k] = Status(status)
        return saved

    def test_access_lost_then_restored(self) -> None:
        for status in (404, 403, 401):
            with self.subTest(status=status):
                self.tearDown()
                self.setUp()
                set_todos(self.env.routes, [todo(1, 11), todo(2, 24)])
                saved = self.lose(status)
                it = self.intake()
                for _ in range(4):
                    it.poll_once()
                self.assertEqual(self.env.sent, [])
                self.assertIsNone(it.store.get(PID, 11))
                self.assertIsNone(it.store.get(PID, 24))
                queued = [r["note_id"] for r in it.store.queued(PID)]
                self.assertEqual(queued, [11, 24])
                events = [
                    e for e in self.env.events() if e["event"] == "source-unavailable"
                ]
                self.assertTrue(events)
                self.assertNotIn("body", events[0])
                self.env.routes.update(saved)  # the token works again
                for _ in range(3):
                    it.poll_once()
                self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])

    def test_access_lost_between_parent_and_note(self) -> None:
        # The parent reads once, then access goes: the note 404 is not proof.
        set_todos(self.env.routes, [todo(1, 11)])
        parent = self.env.routes[ISSUE5]
        reads = {"n": 0}

        def flaky() -> Any:
            reads["n"] += 1
            return parent if reads["n"] == 1 else Status(404)

        self.env.routes[ISSUE5] = flaky
        self.env.routes[f"{ISSUE5}/notes/11"] = Status(404)
        it = self.intake()
        it.poll_once()
        self.assertIsNone(it.store.get(PID, 11))
        self.assertEqual([r["note_id"] for r in it.store.queued(PID)], [11])

    def test_parent_readable_note_404_is_still_deleted(self) -> None:
        set_todos(self.env.routes, [todo(1, 24)])
        self.env.routes[f"{ISSUE5}/notes/24"] = Status(404)
        it = self.intake()
        it.poll_once()
        row = it.store.get(PID, 24)
        self.assertEqual((row["status"], row["reason"]), ("superseded", "deleted"))


class VerifySourceAccessTests(unittest.TestCase):
    """verify_source.py: a parent that cannot be read is unverified."""

    # The fixture of the existing verify_source tests, without their tests
    # (no module-level name for the class, so the loader does not run it twice).
    PATH = test_hardening.VerifySourceTests.PATH
    setUp = test_hardening.VerifySourceTests.setUp
    tearDown = test_hardening.VerifySourceTests.tearDown
    write = test_hardening.VerifySourceTests.write
    run_verify = test_hardening.VerifySourceTests.run_verify

    def test_parent_404_is_unverified(self) -> None:
        for status in (404, 403, 401):
            with self.subTest(status=status):
                self.tearDown()
                self.setUp()
                self.routes[self.PATH] = Status(404)
                self.routes[ISSUE5] = Status(status)
                self.assertEqual(
                    self.run_verify(),
                    (2, "KHR_SOURCE_UNVERIFIED reason=source-unavailable"),
                )

    def test_parent_readable_note_404_is_deleted(self) -> None:
        self.routes[self.PATH] = Status(404)
        self.assertEqual(self.run_verify(), (3, "KHR_SOURCE_SUPERSEDED reason=deleted"))
