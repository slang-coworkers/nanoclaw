from __future__ import annotations

import unittest

import world
from context import (
    CONTEXT_MAX_CHARS,
    HUNK_MAX_CHARS,
    MAX_LABELS,
    find_hunk,
    reference_context,
    snapshot,
)


class ContextTests(unittest.TestCase):
    def test_cap_and_labels(self) -> None:
        noteable = world.routes()["/api/v4/projects/7/issues/5"]
        text = reference_context("issue", noteable, {})
        self.assertLessEqual(len(text), CONTEXT_MAX_CHARS)
        self.assertIn("truncated", text)
        self.assertIn(f"l{MAX_LABELS - 1}", text)
        self.assertNotIn(f"l{MAX_LABELS},", text)
        self.assertNotIn(f"l{MAX_LABELS}\n", text)

    def test_inline_position_and_hunk(self) -> None:
        pos = {"new_path": "f.txt", "new_line": 42}
        hunk = find_hunk(
            [{"old_path": "f.txt", "new_path": "f.txt", "diff": world.DIFF}], pos
        )
        self.assertTrue(hunk.startswith("@@ -40,2 +41,2 @@"))
        noteable = world.routes()["/api/v4/projects/7/merge_requests/8"]
        text = reference_context("mr", noteable, {"position": pos}, hunk)
        self.assertIn("Inline position: f.txt new_line=42", text)
        self.assertIn("@@ -40,2 +41,2 @@", text)
        self.assertNotIn("@@ -1,2", text)

    def test_hunk_cap(self) -> None:
        big = "@@ -1,1 +1,9000 @@\n" + "+x\n" * 9000
        hunk = find_hunk(
            [{"new_path": "g", "diff": big}], {"new_path": "g", "new_line": 5}
        )
        self.assertEqual(len(hunk), HUNK_MAX_CHARS)

    def test_old_line_position(self) -> None:
        pos = {"old_path": "f.txt", "old_line": 41}
        hunk = find_hunk(
            [{"old_path": "f.txt", "new_path": "f.txt", "diff": world.DIFF}], pos
        )
        self.assertTrue(hunk.startswith("@@ -40,2"))

    def test_snapshot_up_to_trigger(self) -> None:
        discussions = [
            {"id": "a", "notes": [world.note(12, 1, "b"), world.note(10, 1, "a")]},
            {"id": "b", "notes": [world.note(30, 1, "later")]},
        ]
        snap = snapshot(discussions, 12)
        self.assertEqual(
            [n["id"] for d in snap["discussions"] for n in d["notes"]], [10, 12]
        )
        self.assertEqual(snap["excluded_later_notes"], 1)
        self.assertIn("untrusted", snap["provenance"])
        self.assertEqual(snap["discussions"][0]["notes"][1]["body"], "b")


if __name__ == "__main__":
    unittest.main()
