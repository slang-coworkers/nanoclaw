"""Tests for nightly.py with a fake install: stub intake and shadow tools, invented ids, no network."""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import textwrap
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import nightly

NOW = datetime(2026, 1, 20, 1, 0, tzinfo=timezone.utc)

INTAKE_STUB = textwrap.dedent(
    """
    import json, os, sys
    print(json.dumps(json.load(open(os.environ["FAKE_INTAKE_STATUS"]))))
    """
)
SHADOW_STUB = textwrap.dedent(
    """
    import json, os, sys
    open(os.environ["FAKE_SHADOW_ARGS"], "w").write(json.dumps(sys.argv[1:]))
    print("proxy https://user:secret@proxy.invalid:1", file=sys.stderr)
    sys.exit(int(os.environ.get("FAKE_SHADOW_RC", "0")))
    """
)


def pair(pid, note, status, job=None, dims=None):
    return {
        "projectId": pid,
        "noteId": note,
        "status": status,
        "final": status != "undecided",
        "dimensions": dims or {},
        "reasons": ["free text that must not be copied"],
        "ours": {"job": job, "outcome": "changed"},
        "eric": {"state": "final", "mrs": ["https://forge.invalid/x"]},
    }


class Fixture:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        # Resolved: on macOS the temp dir is behind a symlink, and publish
        # refuses a symlink anywhere in publishDir's path.
        base = self.base = Path(os.path.realpath(self.tmp.name))
        self.install = base / "install"
        for rel, body in ((nightly.INTAKE, INTAKE_STUB), (nightly.SHADOW, SHADOW_STUB)):
            path = self.install / rel
            path.parent.mkdir(parents=True)
            path.write_text(body)
        self.jobs = self.install / "groups" / "bot" / "jobs"
        self.jobs.mkdir(parents=True)
        self.state = base / "state"
        self.state.mkdir()
        self.shadow_reports = base / "shadow-reports"
        self.shadow_reports.mkdir()
        (self.state / "shadow.json").write_text(
            json.dumps({"reportDir": str(self.shadow_reports)})
        )
        (self.state / "intake.json").write_text("{}")
        self.reports = base / "reports"
        self.cfg_path = base / "nightly.json"
        self.cfg = {
            "installRoot": str(self.install),
            "intakeConfig": str(self.state / "intake.json"),
            "shadowConfig": str(self.state / "shadow.json"),
            "jobsDir": str(self.jobs),
            "reportDir": str(self.reports),
            "intakeUnit": "khr-test-unit-that-does-not-exist",
        }
        os.environ["FAKE_INTAKE_STATUS"] = str(self.state / "status.json")
        os.environ["FAKE_SHADOW_ARGS"] = str(self.state / "args.json")
        os.environ["FAKE_SHADOW_RC"] = "0"
        self.intake(activation="2026-01-10T00:00:00Z")
        self.shadow([])

    def intake(self, activation, needs=(), polls=None, watchdog=None):
        (self.state / "status.json").write_text(
            json.dumps(
                {
                    "activationAfter": activation,
                    "counts": {"injected": 3},
                    "queued": 0,
                    "lastPoll": polls
                    or {"101": {"lastOk": "x", "lastError": None, "failures": 0}},
                    "needsOperator": list(needs),
                    "pendingReplies": 0,
                    **({"watchdog": watchdog} if watchdog is not None else {}),
                }
            )
        )

    def shadow(self, pairs):
        counts = {}
        for p in pairs:
            counts[p["status"]] = counts.get(p["status"], 0) + 1
        (self.shadow_reports / "shadow-report.json").write_text(
            json.dumps({"schema": "x", "counts": counts, "pairs": pairs})
        )

    def job(self, name, mode="live", outcome=None, report=None, age_hours=0):
        root = self.jobs / name
        root.mkdir()
        if mode is not None:
            req = {
                "mode": {"replay": "replay-dry-run", "live-publishing": "live"}.get(
                    mode, "live-watch-only"
                )
            }
            (root / "request.json").write_text(json.dumps(req))
        if outcome:
            (root / "outcome.json").write_text(json.dumps({"status": outcome}))
        if report:
            (root / "report.json").write_text(json.dumps(report))
        t = (NOW - timedelta(hours=age_hours)).timestamp()
        for f in root.iterdir():
            os.utime(f, (t, t))
        os.utime(root, (t, t))

    def config(self, **extra):
        cfg = dict(self.cfg, **extra)
        self.cfg_path.write_text(json.dumps(cfg))
        return nightly.load_config(self.cfg_path)

    def close(self):
        self.tmp.cleanup()


class NightlyTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def tearDown(self):
        self.f.close()

    def run_once(self, **extra):
        cfg = self.f.config(**extra)
        report = nightly.build(cfg, NOW)
        nightly.save(cfg, report, NOW)
        return report

    def test_bars_split_live_and_replay(self):
        self.f.job("p1-i1-n10", "live", "complete")
        self.f.job("p1-i2-n11", "replay", "complete")
        self.f.job("p1-i3-n12", "replay", "no-change")
        self.f.shadow(
            [
                pair(1, 10, "match", "p1-i1-n10"),
                pair(
                    1,
                    11,
                    "mismatch",
                    "p1-i2-n11",
                    {"outcome": "same", "files": {"x": 1}, "decidedBy": "files"},
                ),
                pair(1, 12, "undecided", "p1-i3-n12"),
                pair(1, 13, "eric-only"),
            ]
        )
        r = self.run_once()
        b = r["bars"]
        self.assertEqual(b["N1"]["days"], 10)
        self.assertEqual(
            (b["N2"]["compared"], b["N2"]["live"], b["N2"]["replay"]), (3, 1, 2)
        )
        self.assertEqual(b["N4"]["matchRate"], 0.5)
        self.assertEqual(b["N5"]["undecidedShare"], 0.333)
        self.assertEqual(b["N6"]["ericOnly"], 1)
        self.assertIsNone(b["N7"]["met"])
        self.assertEqual(b["N7"]["state"], "unknown")
        self.assertTrue(
            any("mismatch: project 1 note 11 (files)" in a for a in r["attention"])
        )
        self.assertIn("missed by intake: project 1 note 13", r["attention"])
        self.assertFalse(r["allGreen"])

    def test_publishing_install_mode_counts_as_live(self):
        # khr-intake writes mode "live" when khr-publisher publishes the
        # install's jobs (replyGroupDir set); it is a live job, not unknown.
        self.f.job("p1-i1-n10", "live-publishing", "complete")
        self.f.shadow([pair(1, 10, "match", "p1-i1-n10")])
        r = self.run_once()
        self.assertEqual(r["jobs"]["jobs"][0]["mode"], "live")
        self.assertEqual(
            (r["bars"]["N2"]["live"], r["bars"]["N2"]["unknownMode"]), (1, 0)
        )

    def test_job_without_request_is_not_live(self):
        self.f.job("p1-i1-n10", None, "complete")
        self.f.shadow([pair(1, 10, "match", "p1-i1-n10")])
        r = self.run_once()
        self.assertEqual(r["jobs"]["jobs"][0]["mode"], "unknown")
        self.assertEqual(
            (r["bars"]["N2"]["live"], r["bars"]["N2"]["unknownMode"]), (0, 1)
        )

    def test_no_free_text_or_urls_in_report(self):
        self.f.job(
            "p1-i1-n10",
            "live",
            report={"blockedReason": "Preparation failed: secret spec words here"},
        )
        self.f.shadow([pair(1, 10, "mismatch", "p1-i1-n10", {"files": {"a.adoc": 1}})])
        self.run_once()
        text = (self.f.reports / "latest.json").read_text() + (
            self.f.reports / "latest.md"
        ).read_text()
        for leaked in (
            "secret spec words",
            "free text",
            "forge.invalid",
            "a.adoc",
            "proxy.invalid",
            "secret@",
        ):
            self.assertNotIn(leaked, text)
        self.assertIn("prepare-failed", text)

    def test_blocked_reason_codes(self):
        self.f.job(
            "p1-i1-n10",
            report={"blockedReason": "main has no commit before 2026-01-01"},
        )
        self.f.job(
            "p1-m2-n11",
            report={"blockedReason": "this install does not own MR !2 as a Draft MR"},
        )
        self.f.job(
            "p1-i3-n12", outcome="blocked", report={"blockedReason": "something new"}
        )
        jobs = {j["job"]: j for j in self.run_once()["jobs"]["jobs"]}
        self.assertEqual(jobs["p1-i1-n10"]["reason"], "prepare-no-base-commit")
        self.assertEqual(jobs["p1-i1-n10"]["status"], "blocked-no-outcome")
        self.assertEqual(jobs["p1-m2-n11"]["reason"], "prepare-mr-not-owned")
        self.assertEqual(jobs["p1-i3-n12"]["reason"], "other")

    def test_stuck_job(self):
        self.f.job("p1-i1-n10", age_hours=7)
        self.f.job("p1-i2-n11", age_hours=1)
        r = self.run_once()
        jobs = {j["job"]: j["status"] for j in r["jobs"]["jobs"]}
        self.assertEqual(jobs, {"p1-i1-n10": "stuck", "p1-i2-n11": "running"})
        self.assertTrue(
            any(a.startswith("stuck job p1-i1-n10") for a in r["attention"])
        )

    def test_watchdog_counts_and_stalled_jobs(self):
        r = self.run_once()
        self.assertEqual(r["intake"]["watchdog"]["stalled"], [])
        self.assertIn(
            "- watchdog: 0 jobs resumed (0 lines), 0 stalled",
            (self.f.reports / "latest.md").read_text(),
        )
        self.f.intake(
            activation="2026-01-10T00:00:00Z",
            watchdog={
                "resumedJobs": 2,
                "resumes": 3,
                "resumesUncertain": 1,
                "stalled": [
                    {
                        "project_id": 1,
                        "note_id": 10,
                        "job_id": "p1-i1-n10",
                        "stalled_at": "2026-01-19T00:00:00Z",
                        "reply": "queued",
                    }
                ],
            },
        )
        r = self.run_once()
        self.assertEqual(r["intake"]["watchdog"]["resumes"], 3)
        self.assertIn(
            "stalled job p1-i1-n10: project 1 note 10 (resumes did not help)",
            r["attention"],
        )
        self.assertIn("unconfirmed resume lines: 1", r["attention"])
        md = (self.f.reports / "latest.md").read_text()
        self.assertIn("- watchdog: 2 jobs resumed (3 lines), 1 stalled", md)

    def test_judge_flag_and_partial_data(self):
        os.environ["FAKE_SHADOW_RC"] = "1"
        r = self.run_once()
        args = json.loads(Path(os.environ["FAKE_SHADOW_ARGS"]).read_text())
        self.assertIn("--no-judge", args)
        self.assertEqual(r["shadow"]["state"], "error")
        self.assertFalse(r["allGreen"])
        self.assertTrue((self.f.reports / "latest.json").exists())
        self.run_once(shadowJudge=True)
        self.assertNotIn(
            "--no-judge", json.loads(Path(os.environ["FAKE_SHADOW_ARGS"]).read_text())
        )

    def test_changes_since_previous_run(self):
        self.f.shadow([pair(1, 10, "ours-pending", "p1-i1-n10")])
        self.run_once()
        self.f.shadow([pair(1, 10, "match", "p1-i1-n10"), pair(1, 11, "eric-pending")])
        r = nightly.build(self.f.config(), NOW + timedelta(days=1))
        self.assertEqual(
            r["changes"],
            [
                {"projectId": 1, "noteId": 10, "was": "ours-pending", "now": "match"},
                {"projectId": 1, "noteId": 11, "was": None, "now": "eric-pending"},
            ],
        )

    def test_private_files_retention_and_publish(self):
        old = self.f.reports
        old.mkdir(mode=0o700)
        (old / "report-2025-01-01.json").write_text("{}")
        (old / "report-20251201T010000Z.json").write_text("{}")
        (old / "report-20260101T010000Z.json").write_text("{}")
        pub = self.f.base / "pub"
        self.run_once(publishDir=str(pub))
        self.assertFalse((old / "report-2025-01-01.json").exists())
        self.assertFalse((old / "report-20251201T010000Z.json").exists())
        self.assertTrue((old / "report-20260101T010000Z.json").exists())
        self.assertTrue((old / "report-20260120T010000Z.json").exists())
        self.assertEqual(stat.S_IMODE(os.stat(old).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.stat(old / "latest.json").st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(pub / "latest.json").st_mode), 0o644)

    def test_changes_count_against_the_copy_a_day_old(self):
        cfg = self.f.config()
        self.f.shadow([pair(1, 10, "ours-pending", "p1-i1-n10")])
        nightly.save(cfg, nightly.build(cfg, NOW), NOW)
        self.f.shadow([pair(1, 10, "undecided", "p1-i1-n10")])
        later = NOW + timedelta(hours=1)
        nightly.save(cfg, nightly.build(cfg, later), later)
        self.f.shadow([pair(1, 10, "match", "p1-i1-n10")])
        r = nightly.build(cfg, NOW + timedelta(hours=24, minutes=30))
        # Against the newest run at least 24 h back, not the one 23.5 h back.
        self.assertEqual(r["previousAt"], "2026-01-20T01:00:00Z")
        self.assertEqual(r["changes"][0]["was"], "ours-pending")

    def test_production_mode_is_a_health_report_without_khr_shadow(self):
        status = self.f.base / "status.json"
        status.write_text(
            json.dumps(
                {
                    "schema": "khr-ops-status/1",
                    "updatedAt": "2026-01-20T00:59:00Z",
                    "intake": {"state": "running", "restarts24h": 0},
                }
            )
        )
        self.f.intake(activation="2026-01-10T00:00:00Z")
        self.f.job("p1-i1-n10", "live", "blocked", report={"blockedReason": "x"})
        cfg_raw = {k: v for k, v in self.f.cfg.items() if k != "shadowConfig"}
        cfg_raw.update(mode="production", serviceStatusFile=str(status))
        self.f.cfg_path.write_text(json.dumps(cfg_raw))
        cfg = nightly.load_config(self.f.cfg_path)
        r = nightly.build(cfg, NOW)
        nightly.save(cfg, r, NOW)
        self.assertFalse(Path(os.environ["FAKE_SHADOW_ARGS"]).exists())
        self.assertNotIn("shadow", r)
        self.assertNotIn("bars", r)
        self.assertEqual(r["mode"], "production")
        self.assertEqual(r["service"]["active"], "active")
        self.assertIn("blocked job p1-i1-n10: other", r["attention"])
        md = (self.f.reports / "latest.md").read_text()
        self.assertIn("khr production health", md)
        self.assertNotIn("N1", md)
        # A production report config that names khr-shadow is refused.
        self.f.cfg_path.write_text(
            json.dumps(dict(cfg_raw, shadowConfig=self.f.cfg["shadowConfig"]))
        )
        with self.assertRaises(nightly.ConfigError):
            nightly.load_config(self.f.cfg_path)

    def test_ops_status_file_is_the_service_section(self):
        status = self.f.base / "status.json"

        def write(state, updated, restarts=0):
            status.write_text(
                json.dumps(
                    {
                        "schema": "khr-ops-status/1",
                        "updatedAt": updated,
                        "intake": {"state": state, "restarts24h": restarts},
                    }
                )
            )

        write("refused", "2026-01-20T00:58:00Z", 3)
        r = self.run_once(serviceStatusFile=str(status))
        self.assertEqual(
            (r["service"]["active"], r["service"]["restarts"]), ("refused", 3)
        )
        self.assertIn("intake unit is refused", r["attention"])
        write("running", "2026-01-19T20:00:00Z")
        r = self.run_once(serviceStatusFile=str(status))
        self.assertEqual(r["service"]["state"], "unknown")
        self.assertFalse(r["allGreen"])

    def test_publish_never_follows_a_symlink(self):
        target = self.f.base / "elsewhere"
        target.mkdir()
        pub = self.f.base / "pub"
        pub.symlink_to(target)
        cfg = self.f.config(publishDir=str(pub))
        r = nightly.build(cfg, NOW)
        with self.assertRaises(nightly.ConfigError):
            nightly.save(cfg, r, NOW)
        self.assertEqual(list(target.iterdir()), [])
        # A symlinked directory above publishDir is refused too.
        pub.unlink()
        upper = self.f.base / "upper"
        upper.symlink_to(target)
        nested = self.f.config(publishDir=str(upper / "pub"))
        with self.assertRaises(nightly.ConfigError):
            nightly.save(nested, r, NOW)
        self.assertEqual(list(target.iterdir()), [])
        pub.mkdir()
        (pub / f".latest.json.{os.getpid()}.tmp").symlink_to(target / "planted")
        nightly.save(cfg, r, NOW)
        self.assertFalse((target / "planted").exists())
        self.assertTrue((pub / "latest.json").is_file())

    def test_symlinked_job_is_skipped(self):
        target = self.f.base / "elsewhere"
        target.mkdir()
        (target / "outcome.json").write_text(json.dumps({"status": "complete"}))
        os.symlink(target, self.f.jobs / "p1-i9-n99")
        self.assertEqual(self.run_once()["jobs"]["jobs"], [])

    def test_audit_counts_only_gitlab_writes(self):
        lines = [
            {"host": "forge.invalid", "method": "GET", "path": "/api/v4/x"},
            {
                "host": "forge.invalid",
                "method": "POST",
                "path": "/g/p.git/git-upload-pack",
            },
            {"host": "forge.invalid", "method": "PUT", "path": "/api/v4/x"},
            {"host": "other.invalid", "method": "POST", "path": "/x"},
        ]
        script = self.f.base / "audit.py"
        script.write_text(
            "import json\n"
            + "".join(f"print(json.dumps({json.dumps(x)}))\n" for x in lines)
        )
        r = self.run_once(
            gatewayAuditCommand=[sys.executable, str(script)],
            gitlabHost="forge.invalid",
        )
        self.assertEqual(
            r["audit"],
            {
                "state": "ok",
                "gitlabRequests": 3,
                "nonGetWrites": 1,
                "uploadPackPosts": 1,
            },
        )
        self.assertFalse(r["bars"]["N7"]["met"])

    def test_agent_written_values_are_reduced_to_codes(self):
        # outcome.json and report.json are written inside the agent container.
        self.f.job("p1-i1-n10", "live", "see https://forge.invalid/leak")
        self.f.job(
            "p1-i2-n11", "live", report={"blockedReason": {"text": "nested leak"}}
        )
        self.f.shadow(
            [
                pair("https://forge.invalid/p", 10, "match", "p1-i1-n10"),
                pair(1, 11, "free text status", "../../etc"),
                pair(1, 12, "mismatch", "p1-i9-n12", {"decidedBy": "a.adoc"}),
            ]
        )
        r = self.run_once()
        jobs = {j["job"]: j for j in r["jobs"]["jobs"]}
        self.assertEqual(jobs["p1-i1-n10"]["status"], "unknown")
        self.assertEqual(
            (jobs["p1-i2-n11"]["status"], jobs["p1-i2-n11"]["reason"]),
            ("blocked-no-outcome", "other"),
        )
        pairs = r["shadow"]["pairs"]
        self.assertIsNone(pairs[0]["projectId"])
        self.assertEqual((pairs[1]["status"], pairs[1]["job"]), ("unknown", None))
        self.assertEqual(pairs[2]["dimensions"], [])
        # A compared pair whose job dir is absent is never counted as live.
        self.assertEqual(
            (r["bars"]["N2"]["live"], r["bars"]["N2"]["unknownMode"]), (1, 1)
        )
        text = (self.f.reports / "latest.json").read_text() + (
            self.f.reports / "latest.md"
        ).read_text()
        for leaked in ("forge.invalid", "nested leak", "free text", "etc", "a.adoc"):
            self.assertNotIn(leaked, text)

    @unittest.skipIf(os.geteuid() == 0, "root reads a mode 000 directory")
    def test_unreadable_jobs_dir_still_reports(self):
        self.f.shadow([pair(1, 10, "match", "p1-i1-n10")])
        self.f.jobs.chmod(0)
        try:
            self.f.config()
            rc = nightly.main(["--config", str(self.f.cfg_path)])
        finally:
            self.f.jobs.chmod(0o700)
        self.assertEqual(rc, 0)
        r = json.loads((self.f.reports / "latest.json").read_text())
        self.assertEqual(r["jobs"]["state"], "error")
        self.assertEqual(r["shadow"]["state"], "ok")
        self.assertIn("jobs directory could not be read", r["attention"])
        self.assertFalse(r["allGreen"])

    def test_a_crashing_section_does_not_drop_the_report(self):
        def boom(cfg):
            raise RuntimeError("detail that must not be copied")

        original = nightly.service_section
        nightly.service_section = boom
        try:
            r = self.run_once()
        finally:
            nightly.service_section = original
        self.assertEqual(r["service"]["state"], "error")
        self.assertNotIn("must not be copied", json.dumps(r))

    def test_config_refusals(self):
        with self.assertRaises(nightly.ConfigError):
            self.f.config(extra=1)
        with self.assertRaises(nightly.ConfigError):
            self.f.config(reportDir=str(self.f.install / "reports"))
        with self.assertRaises(nightly.ConfigError):
            self.f.config(gatewayAuditCommand=["x"])

    def test_main_exit_codes(self):
        self.f.config()
        self.assertEqual(nightly.main(["--config", str(self.f.cfg_path)]), 0)
        self.f.cfg_path.write_text("{}")
        self.assertEqual(nightly.main(["--config", str(self.f.cfg_path)]), 2)


if __name__ == "__main__":
    unittest.main()
