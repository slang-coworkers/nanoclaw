"""review_flow_points: which released PRs count as reviewed, overdue or waiting.

The nc-review-overdue alert rules read nanoclaw_review_overdue, one point per PR, so a wrong count here
sends the Orchestrator to re-dispatch a review that already posted, or keeps it silent on a dead one.
Run: python3 -m unittest discover -s ops/metrics -p 'test_*.py'
"""
from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SLANG = "shader-slang/slang"
NOW = 1_800_000_000  # 2027-01-15T08:00:00Z
H = 3600


def _load():
    os.environ["NANOCLAW_DIR"] = tempfile.mkdtemp()
    spec = importlib.util.spec_from_file_location("nanoclaw_metrics", os.path.join(HERE, "nanoclaw-metrics.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _iso(t):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _released(num, ago, repo=SLANG):
    return (repo, num, _iso(NOW - ago), _iso(NOW - ago))


def _fields(line):
    return dict(kv.split("=", 1) for kv in line.split(" ", 1)[1].split(","))


class ReviewFlow(unittest.TestCase):
    def run_points(self, rows, events):
        mod = _load()
        mod.review_flow_points(rows, events, NOW)
        flow = next(x for x in mod._out if x.startswith("nanoclaw_review_flow "))
        overdue = [x for x in mod._out if x.startswith("nanoclaw_review_overdue,")]
        return _fields(flow), overdue

    def test_release_without_a_review_after_3h_is_overdue(self):
        flow, overdue = self.run_points([_released(15145, 4 * H)], [])
        self.assertEqual(flow["overdue"], "1i")
        self.assertEqual(overdue, ["nanoclaw_review_overdue,pr=shader-slang/slang#15145 age_min=240i"])

    def test_release_reviewed_after_it_is_not_overdue_and_counts_latency(self):
        events = [(NOW - 4 * H + 3000, SLANG, 15145, "bot_review")]
        flow, overdue = self.run_points([_released(15145, 4 * H)], events)
        self.assertEqual((flow["overdue"], flow["reviewed_24h"], flow["p50_s"]), ("0i", "1i", "3000i"))
        self.assertEqual(overdue, [])

    def test_a_review_before_the_release_does_not_count(self):
        events = [(NOW - 5 * H, SLANG, 15145, "bot_review")]
        flow, _ = self.run_points([_released(15145, 4 * H)], events)
        self.assertEqual(flow["overdue"], "1i")

    def test_young_release_is_not_yet_overdue(self):
        flow, overdue = self.run_points([_released(15145, 2 * H)], [])
        self.assertEqual((flow["overdue"], flow["released_24h"]), ("0i", "1i"))
        self.assertEqual(overdue, [])

    def test_a_push_after_the_release_waits_again_and_is_not_overdue(self):
        row = (SLANG, 15145, None, _iso(NOW - 4 * H))
        flow, overdue = self.run_points([row], [])
        self.assertEqual((flow["waiting"], flow["overdue"]), ("1i", "0i"))

    def test_retired_rows_and_unrouted_repos_are_ignored(self):
        retired = (SLANG, 14928, _iso(NOW - 9 * H), None)
        other = _released(42, 4 * H, repo="shader-slang/slangpy")
        flow, overdue = self.run_points([retired, other], [])
        self.assertEqual((flow["overdue"], flow["released_24h"], flow["waiting"]), ("0i", "0i", "0i"))


if __name__ == "__main__":
    unittest.main()
