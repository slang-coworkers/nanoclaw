"""Regressions for the ninth review round: later comments never starve a request."""

from __future__ import annotations

import json

from test_pipeline import Base
from world import ALICE, PID, note, set_todos, todo

ISSUE9 = f"/api/v4/projects/{PID}/issues/9"
ISSUE5 = f"/api/v4/projects/{PID}/issues/5"


def thread(*notes: dict) -> dict:
    return {
        "id": f"d{notes[0]['id']}",
        "individual_note": len(notes) == 1,
        "notes": list(notes),
    }


class BusyThreadTests(Base):
    """Only discussions with a note at or before the trigger must match."""

    def setUp(self) -> None:
        super().setUp()
        self.env.config_doc["snapshotPagesPerPoll"] = 1
        r = self.env.routes
        self.n100 = note(100, ALICE, "an older comment")
        self.n150 = note(150, ALICE, "@bot please do it")
        self.discussions = [thread(self.n100), thread(self.n150)]
        r[ISSUE9] = {
            "project_id": PID,
            "iid": 9,
            "title": "I",
            "labels": [],
            "description": "d",
        }
        r[f"{ISSUE9}/discussions"] = lambda: self.discussions
        for n in (self.n100, self.n150):
            r[f"{ISSUE9}/notes/{n['id']}"] = n
        set_todos(r, [todo(1, 150, iid=9)])
        self.next_id = 200

    def later(self) -> dict:
        self.next_id += 1
        return note(self.next_id, ALICE, f"a later comment {self.next_id}")

    def test_new_discussion_every_poll_still_releases(self) -> None:
        it = self.intake()
        for _ in range(20):
            self.discussions = [*self.discussions, thread(self.later())]
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i9-n150"])
        unstable = [e for e in self.env.events() if e["event"] == "snapshot-unstable"]
        self.assertEqual(unstable, [])

    def test_reply_after_the_trigger_in_an_older_discussion(self) -> None:
        it = self.intake()
        for _ in range(20):
            first = self.discussions[0]
            self.discussions = [
                thread(*first["notes"], self.later()),
                *self.discussions[1:],
            ]
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i9-n150"])

    def test_both_kinds_of_later_activity_together(self) -> None:
        it = self.intake()
        for _ in range(20):
            first = self.discussions[0]
            self.discussions = [
                thread(*first["notes"], self.later()),
                *self.discussions[1:],
                thread(self.later()),
            ]
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i9-n150"])


class UnfilteredEvidenceTests(Base):
    """A row saved with the older, unfiltered evidence is not evidence."""

    def plant(self, it) -> None:
        listing = self.env.routes[f"{ISSUE5}/discussions"]
        missed = [d for d in listing if d["id"] != "d11"]  # an offset shift
        old_form = json.dumps([d["id"] for d in missed])
        it.store.save_snapshot_progress(PID, 24, 0, json.dumps(missed), old_form)

    def test_complete_row_in_the_old_form_is_read_again(self) -> None:
        set_todos(self.env.routes, [todo(1, 24)])
        it = self.intake()
        it.check_state()
        self.plant(it)  # after the open, so only the read path can catch it
        for _ in range(4):
            it.poll_once()
        self.assertEqual(self.jobs(), ["p7-i5-n11", "p7-i5-n24"])

    def test_open_drops_a_complete_row_in_the_old_form(self) -> None:
        it = self.intake()
        it.check_state()
        self.plant(it)
        it.store.close()
        self.stores.remove(it.store)
        it = self.intake()
        it.check_state()
        self.assertEqual(it.store.snapshot_progress(PID, 24), (1, "[]", None))
