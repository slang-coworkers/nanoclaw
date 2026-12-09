"""collect_turn_failures and collect_supervisor: the signals of a fleet whose model is out of capacity.

Consider the 2026-12-08 outage: every turn on Kimi K3.1 Pro ended on a 429, the runner acked it 'failed'
and sent "Sorry, something went wrong and I couldn't answer", and every supervise tick died before it saved.
Containers kept running, so the activity panels looked healthy.
Run: python3 -m unittest discover -s ops/metrics -p 'test_*.py'
"""
from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = 1_796_750_000.0  # 2026-12-08T17:13:20Z


def _load(nc_dir):
    os.environ["NANOCLAW_DIR"] = nc_dir
    spec = importlib.util.spec_from_file_location("nanoclaw_metrics", os.path.join(HERE, "nanoclaw-metrics.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _points(mod, measurement):
    out = []
    for line in mod._out:
        head, fields = line.split(" ", 1)
        if head.split(",")[0] != measurement:
            continue
        tags = dict(kv.split("=", 1) for kv in head.split(",")[1:])
        out.append((tags, dict(kv.split("=", 1) for kv in fields.split(","))))
    return out


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.nc = self.tmp.name
        os.makedirs(os.path.join(self.nc, "data", "v2-sessions"))
        con = sqlite3.connect(os.path.join(self.nc, "data", "v2.db"))
        con.execute("CREATE TABLE agent_groups (id TEXT, name TEXT)")
        con.execute("INSERT INTO agent_groups VALUES ('ag-tri', 'slangpy-triager'), ('ag-main', 'Orchestrator')")
        con.commit()
        con.close()
        self.mod = _load(self.nc)

    def tearDown(self):
        os.environ.pop("NANOCLAW_DIR", None)
        self.tmp.cleanup()

    def session(self, gid, sid, acks=(), notices=(), mtime=NOW):
        """A session outbound.db with failed acks and messages at the given ages (seconds before NOW)."""
        d = os.path.join(self.nc, "data", "v2-sessions", gid, sid)
        os.makedirs(d)
        path = os.path.join(d, "outbound.db")
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE processing_ack (message_id TEXT PRIMARY KEY, status TEXT, status_changed TEXT)")
        con.execute("CREATE TABLE messages_out (id TEXT PRIMARY KEY, timestamp TEXT, kind TEXT, content TEXT)")
        for i, (status, age) in enumerate(acks):
            con.execute("INSERT INTO processing_ack VALUES (?, ?, ?)", (f"m{i}", status, self.mod._iso_utc(NOW - age)))
        for i, (text, age) in enumerate(notices):
            con.execute("INSERT INTO messages_out VALUES (?, ?, 'chat', ?)",
                        (f"o{i}", self.mod._iso_utc(NOW - age), json.dumps({"text": text})))
        con.commit()
        con.close()
        os.utime(path, (mtime, mtime))


class TurnFailures(Fixture):
    NOTICE = "Sorry, something went wrong and I couldn't answer. Whoever runs this NanoClaw can look into it."

    def test_counts_failures_of_the_last_hour_per_group_and_fleet(self):
        self.session("ag-tri", "s1", acks=[("failed", 600), ("failed", 7200), ("completed", 60)],
                     notices=[(self.NOTICE, 600), ("[Triage] answer", 60), (self.NOTICE, 7200)])
        self.session("ag-tri", "s2", acks=[("completed", 60)])
        self.session("ag-main", "s3", acks=[("failed", 30)])
        self.mod.collect_turn_failures(NOW)
        pts = {t.get("group", "fleet"): f for t, f in _points(self.mod, "nanoclaw_turn_failures")}
        self.assertEqual(pts["slangpy-triager"], {"failed_turns": "1i", "failure_notices": "1i", "sessions_failed": "1i"})
        self.assertEqual(pts["Orchestrator"], {"failed_turns": "1i", "failure_notices": "0i", "sessions_failed": "1i"})
        self.assertEqual(pts["fleet"]["failed_turns"], "2i")
        self.assertEqual(pts["fleet"]["sessions_failed"], "2i")
        self.assertEqual(pts["fleet"]["sessions_scanned"], "3i")

    def test_skips_a_session_db_older_than_the_window(self):
        self.session("ag-tri", "old", acks=[("failed", 30)], mtime=NOW - 2 * 3600)
        self.mod.collect_turn_failures(NOW)
        (fleet,) = [f for t, f in _points(self.mod, "nanoclaw_turn_failures") if t["scope"] == "fleet"]
        self.assertEqual(fleet["sessions_scanned"], "0i")
        self.assertEqual(fleet["failed_turns"], "0i")

    def test_a_broken_session_db_is_counted_not_fatal(self):
        d = os.path.join(self.nc, "data", "v2-sessions", "ag-tri", "bad")
        os.makedirs(d)
        with open(os.path.join(d, "outbound.db"), "w") as fh:
            fh.write("not a database")
        os.utime(os.path.join(d, "outbound.db"), (NOW, NOW))
        self.session("ag-main", "s3", acks=[("failed", 30)])
        self.mod.collect_turn_failures(NOW)
        (fleet,) = [f for t, f in _points(self.mod, "nanoclaw_turn_failures") if t["scope"] == "fleet"]
        self.assertEqual(fleet["scan_errors"], "1i")
        self.assertEqual(fleet["failed_turns"], "1i")


class Supervisor(Fixture):
    def write(self, rel, obj):
        path = os.path.join(self.nc, "groups", "main", rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump(obj, fh)

    def test_reports_the_age_of_the_last_saved_tick_and_the_last_gate_run(self):
        self.write("memory/supervisor-state.json", {"_meta": {"tick": 449, "at": "2026-12-08T01:00:00Z",
                                                              "savedAt": "2026-12-08T02:48:24Z"}})
        self.write(".supervise-gate/last-run.json", {"at": "2026-12-08T17:00:00Z", "wake": True,
                                                     "flags": ["a|nudge", "b|nudge"], "new_flags": ["a|nudge"],
                                                     "degraded": None, "failures": 0})
        self.mod.collect_supervisor(NOW)
        ((_, f),) = _points(self.mod, "nanoclaw_supervisor")
        self.assertEqual(f["last_tick_age_s"], f"{int(NOW - 1796698104)}i")
        self.assertEqual(f["last_tick"], "449i")
        self.assertEqual(f["gate_age_s"], "800i")
        self.assertEqual((f["gate_wake"], f["gate_flags"], f["gate_new_flags"], f["gate_degraded"]),
                         ("1i", "2i", "1i", "0i"))

    def test_the_newest_meta_stamp_is_the_completed_tick(self):
        # Tick 452 on prod stamped only `at`; savedAt kept tick 451's time.
        self.write("memory/supervisor-state.json", {"_meta": {"tick": 452, "at": "2026-12-08T17:03:20Z",
                                                              "savedAt": "2026-12-08T15:26:01Z"}})
        self.mod.collect_supervisor(NOW)
        ((_, f),) = _points(self.mod, "nanoclaw_supervisor")
        self.assertEqual(f["last_tick_age_s"], "600i")

    def write_history(self, *lines):
        path = os.path.join(self.nc, "groups", "main", ".supervise-gate", "history.log")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write("\n".join(lines) + "\n")

    def test_a_wake_after_the_last_tick_is_unanswered_from_its_own_time(self):
        self.write("memory/supervisor-state.json", {"_meta": {"tick": 451, "savedAt": "2026-12-08T15:26:00Z"}})
        self.write_history("2026-12-08T15:00:00Z wake=true reasons=nudge new=3",
                           "2026-12-08T16:00:00Z wake=true reasons=nudge new=45",
                           "2026-12-08T17:00:00Z wake=false reasons=- new=0")
        self.mod.collect_supervisor(NOW)
        ((_, f),) = _points(self.mod, "nanoclaw_supervisor")
        self.assertEqual(f["unanswered_wake_age_s"], "4400i")

    def test_every_wake_answered_is_zero(self):
        self.write("memory/supervisor-state.json", {"_meta": {"tick": 452, "at": "2026-12-08T16:40:00Z"}})
        self.write_history("2026-12-08T16:00:00Z wake=true reasons=nudge new=45",
                           "2026-12-08T17:00:00Z wake=false reasons=- new=0")
        self.mod.collect_supervisor(NOW)
        ((_, f),) = _points(self.mod, "nanoclaw_supervisor")
        self.assertEqual(f["unanswered_wake_age_s"], "0i")

    def test_missing_files_emit_nothing(self):
        self.mod.collect_supervisor(NOW)
        self.assertEqual(_points(self.mod, "nanoclaw_supervisor"), [])


if __name__ == "__main__":
    unittest.main()
