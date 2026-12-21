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
        flow, _ = self.run_points([row], [])
        self.assertEqual((flow["waiting"], flow["overdue"]), ("1i", "0i"))

    def test_retired_rows_and_unrouted_repos_are_ignored(self):
        retired = (SLANG, 14928, _iso(NOW - 9 * H), None)
        other = _released(42, 4 * H, repo="shader-slang/slangpy")
        flow, _ = self.run_points([retired, other], [])
        self.assertEqual((flow["overdue"], flow["released_24h"], flow["waiting"]), ("0i", "0i", "0i"))



def _run(runs, name, started, log_at=None, done=False):
    """Make run directory `name` under `runs`, started (pid written) at `started`, its run.log last written
    at `log_at`, and with an exit-status when `done`."""
    d = os.path.join(runs, name)
    os.makedirs(d)
    with open(os.path.join(d, "pid"), "w") as fh:
        fh.write("1\n")
    os.utime(os.path.join(d, "pid"), (started, started))
    if log_at is not None:
        with open(os.path.join(d, "run.log"), "w") as fh:
            fh.write("log\n")
        os.utime(os.path.join(d, "run.log"), (log_at, log_at))
    if done:
        with open(os.path.join(d, "exit-status"), "w") as fh:
            fh.write("0\n")


class ReviewQueue(unittest.TestCase):
    """A release whose review waits in the run queue is late but not overdue; a stalled queue is."""

    def overdue_with(self, make_runs):
        mod = _load()
        runs = tempfile.mkdtemp()
        make_runs(runs)
        mod.review_flow_points([_released(15346, 4 * H)], [], NOW, mod.review_runs_in_flight(runs, NOW))
        return [x for x in mod._out if x.startswith("nanoclaw_review_overdue,")]

    def test_a_queued_run_while_another_run_progresses_is_not_overdue(self):
        def runs(d):
            _run(d, "A-15346-r1", NOW - 3.5 * H, log_at=NOW - 3.5 * H)
            _run(d, "C-15342-r2", NOW - 1 * H, log_at=NOW - 60)
        self.assertEqual(self.overdue_with(runs), [])

    def test_a_queued_run_in_a_stalled_queue_is_overdue(self):
        def runs(d):
            _run(d, "A-15346-r1", NOW - 3.5 * H, log_at=NOW - 3.5 * H)
            _run(d, "C-15342-r2", NOW - 2 * H, log_at=NOW - 45 * 60)
        self.assertEqual(len(self.overdue_with(runs)), 1)

    def test_a_finished_run_without_a_review_is_overdue(self):
        def runs(d):
            _run(d, "A-15346-r1", NOW - 3.5 * H, log_at=NOW - 60, done=True)
        self.assertEqual(len(self.overdue_with(runs)), 1)

    def test_a_run_started_before_the_release_does_not_hold_it(self):
        def runs(d):
            _run(d, "A-15346-r1", NOW - 5 * H, log_at=NOW - 60)
        self.assertEqual(len(self.overdue_with(runs)), 1)

    def test_retry_run_names_count_and_other_entries_are_ignored(self):
        mod = _load()
        runs = tempfile.mkdtemp()
        _run(runs, "C-15346-r1-retry", NOW - 2 * H, log_at=NOW - 60)
        _run(runs, "B-15350-r1", NOW - 2 * H)
        open(os.path.join(runs, "pr-15346-r1.diff"), "w").close()
        self.assertEqual(mod.review_runs_in_flight(runs, NOW), {15346: NOW - 2 * H})

    def test_a_run_older_than_12h_no_longer_counts_and_a_missing_dir_is_empty(self):
        mod = _load()
        runs = tempfile.mkdtemp()
        _run(runs, "A-15346-r1", NOW - 13 * H)
        _run(runs, "A-15342-r1", NOW - 1 * H, log_at=NOW - 60)
        self.assertEqual(mod.review_runs_in_flight(runs, NOW), {15342: NOW - 1 * H})
        self.assertEqual(mod.review_runs_in_flight(os.path.join(runs, "none"), NOW), {})


if __name__ == "__main__":
    unittest.main()
