"""The supervisor loop with fake processes and a fake clock: no docker, no network."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))

import opsconfig
import supervisor
from helpers import Install

ENVIRON = {
    "PATH": "/usr/bin:/bin",
    "KHR_INTAKE_PROXY": "http://intake-secret@gateway:10255",
    "KHR_SHADOW_JUDGE_PROXY": "http://judge-secret@gateway:10255",
    "OPENAI_API_KEY": "placeholder",
    # What docker could put into the container env from the client's proxies.
    "HTTP_PROXY": "http://leak:1",
    "HTTPS_PROXY": "http://leak:2",
    "ALL_PROXY": "http://leak:3",
    "NO_PROXY": "*",
    "UNRELATED": "x",
}


class FakeProc:
    def __init__(self, pid: int, argv: list[str], env: dict, finish_at: float | None):
        self.pid, self.argv, self.env = pid, argv, env
        self.finish_at, self.rc, self.killed = finish_at, 0, []
        self.done = False

    def poll(self):
        return self.rc if self.done else None

    def wait(self, timeout=None):
        if self.done:
            return self.rc
        raise subprocess.TimeoutExpired(self.argv, timeout)


class Harness:
    """A Supervisor with a fake clock, fake spawn and fake killpg."""

    def __init__(self, cfg: dict, environ=ENVIRON):
        self.now = 1000.0
        self.wall0 = datetime(2026, 1, 20, 1, 0, tzinfo=timezone.utc)
        self.procs: list[FakeProc] = []
        self.kills: list[tuple[int, int]] = []
        self.fail_spawn: set[str] = set()
        self.sup = supervisor.Supervisor(
            cfg,
            dict(environ),
            spawn=self.spawn,
            clock=lambda: self.now,
            wall=lambda: self.wall0 + timedelta(seconds=self.now - 1000.0),
            killpg=self.killpg,
        )

    def kind(self, argv: list[str]) -> str:
        return "intake" if argv[2].endswith("intake.py") else "report"

    def spawn(self, argv, **kw):
        if self.kind(argv) in self.fail_spawn:
            raise OSError("cannot start")
        proc = FakeProc(100 + len(self.procs), argv, kw["env"], None)
        self.procs.append(proc)
        return proc

    def killpg(self, pid, sig):
        self.kills.append((pid, sig))
        for p in self.procs:
            if p.pid == pid:
                p.done, p.rc = True, -sig

    def run_for(self, seconds: float, step: float = 1.0) -> None:
        end = self.now + seconds
        while self.now < end:
            self.sup.tick()
            self.now += step

    def of(self, kind: str) -> list[FakeProc]:
        return [p for p in self.procs if self.kind(p.argv) == kind]


class SupervisorTest(unittest.TestCase):
    def setUp(self):
        self.i = Install()
        (self.i.root / "ops/run").mkdir()
        self._tmp = opsconfig.CONTAINER_TMP
        opsconfig.CONTAINER_TMP = str(self.i.root / "ops")

    def tearDown(self):
        opsconfig.CONTAINER_TMP = self._tmp
        self.i.close()

    def cfg(self, mode="shadow", **extra):
        self.i.ops["mode"] = mode
        self.i.ops.update(extra)
        return self.i.load()

    def test_production_mode_never_schedules_khr_shadow(self):
        cfg = self.cfg("production", reportFirstDelaySeconds=0, reportEverySeconds=600)
        plan = supervisor.plan(cfg)
        self.assertEqual(
            plan["intake"][-3:], ["--config", self.i.p("conf/prod-intake.json"), "poll"]
        )
        self.assertEqual(
            plan["report"][-2:], ["--config", self.i.p("conf/prod-report.json")]
        )
        h = Harness(cfg)
        for _ in range(3):
            h.run_for(600)
            for p in h.of("report"):
                p.done = True
        commands = [" ".join(p.argv) for p in h.procs]
        self.assertGreaterEqual(len(h.of("report")), 3)
        for c in commands:
            self.assertNotIn("khr-shadow", c)
            self.assertNotIn("shadow.py", c)
            self.assertNotIn("conf/intake.json", c)  # the shadow intake config
            self.assertNotIn("conf/report.json", c)
        report_env = h.of("report")[0].env
        self.assertFalse([k for k in report_env if "PROXY" in k.upper()])
        self.assertNotIn("CODEX_HOME", report_env)

    def test_shadow_mode_runs_intake_and_the_hourly_report(self):
        cfg = self.cfg(reportFirstDelaySeconds=300)
        h = Harness(cfg)
        h.run_for(299)
        self.assertEqual(len(h.of("intake")), 1)
        self.assertEqual(h.of("report"), [])
        h.run_for(2)
        self.assertEqual(len(h.of("report")), 1)
        self.assertIn(self.i.p("conf/report.json"), h.of("report")[0].argv)
        h.of("report")[0].done = True
        h.run_for(3600)
        self.assertEqual(len(h.of("report")), 2)

    def test_environments_are_built_from_allowlists(self):
        cfg = self.cfg(reportFirstDelaySeconds=0)
        h = Harness(cfg)
        h.run_for(1)
        intake = h.of("intake")[0].env
        self.assertEqual(intake["HTTPS_PROXY"], ENVIRON["KHR_INTAKE_PROXY"])
        self.assertEqual(intake["https_proxy"], ENVIRON["KHR_INTAKE_PROXY"])
        for leaked in (
            "HTTP_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "UNRELATED",
            "OPENAI_API_KEY",
        ):
            self.assertNotIn(leaked, intake)
        self.assertNotIn("KHR_SHADOW_JUDGE_PROXY", intake)
        self.assertNotIn("KHR_INTAKE_PROXY", intake)
        self.assertEqual(intake["SSL_CERT_FILE"], str(self.i.data / "ca.pem"))
        report = h.of("report")[0].env
        self.assertEqual(
            report["KHR_SHADOW_JUDGE_PROXY"], ENVIRON["KHR_SHADOW_JUDGE_PROXY"]
        )
        self.assertEqual(report["HTTPS_PROXY"], ENVIRON["KHR_INTAKE_PROXY"])
        self.assertEqual(report["CODEX_CA_CERTIFICATE"], str(self.i.data / "ca.pem"))
        self.assertEqual(report["OPENAI_API_KEY"], "placeholder")
        for leaked in ("HTTP_PROXY", "ALL_PROXY", "NO_PROXY", "UNRELATED"):
            self.assertNotIn(leaked, report)
        home = report["CODEX_HOME"]
        self.assertTrue(Path(home).is_dir())
        self.assertEqual(list(Path(home).iterdir()), [])
        h.of("report")[0].done = True
        h.run_for(1)
        self.assertFalse(Path(home).exists())  # removed after the run

    def test_report_failures_never_touch_intake(self):
        cfg = self.cfg(
            reportFirstDelaySeconds=0, reportEverySeconds=600, reportTimeoutSeconds=300
        )
        h = Harness(cfg)
        h.fail_spawn.add("report")
        h.run_for(5)
        intake = h.of("intake")[0]
        self.assertEqual(h.sup.report["failures"], 1)
        h.fail_spawn.clear()
        h.run_for(600)  # the next run starts and hangs
        self.assertEqual(len(h.of("report")), 1)
        h.run_for(310)  # killed at the timeout
        report = h.of("report")[0]
        self.assertEqual({pid for pid, _ in h.kills}, {report.pid})
        self.assertEqual(h.sup.report["timeouts"], 1)
        h.run_for(400)
        h.of("report")[1].done, h.of("report")[1].rc = True, 1
        h.run_for(2)
        self.assertEqual(h.sup.report["lastExit"], 1)
        # An exception inside the report part does not stop intake either.
        h.sup._report_tick = lambda now: (_ for _ in ()).throw(RuntimeError("bug"))
        h.run_for(5)
        self.assertEqual(h.of("intake"), [intake])
        self.assertFalse(intake.done)
        self.assertEqual(h.sup.intake["state"], "running")

    def test_intake_restarts_with_backoff_and_waits_after_a_refusal(self):
        cfg = self.cfg(reportFirstDelaySeconds=86400)
        h = Harness(cfg)
        h.run_for(1)
        h.of("intake")[0].done, h.of("intake")[0].rc = True, 1
        h.run_for(5)
        self.assertEqual(h.sup.intake["state"], "restarting")
        self.assertEqual(len(h.of("intake")), 1)
        h.run_for(10)
        self.assertEqual(len(h.of("intake")), 2)
        h.of("intake")[1].done, h.of("intake")[1].rc = True, 2
        h.run_for(300)
        self.assertEqual(h.sup.intake["state"], "refused")
        self.assertEqual(len(h.of("intake")), 2)
        h.run_for(320)
        self.assertEqual(len(h.of("intake")), 3)
        self.assertEqual(h.sup.status()["intake"]["restarts24h"], 2)

    # --- preflight: nothing starts around the khr gateway ---------------------

    def test_preflight_passes_a_complete_setup(self):
        for mode in ("shadow", "production"):
            with self.subTest(mode):
                self.assertEqual(supervisor.preflight(self.cfg(mode), ENVIRON), [])

    def test_preflight_names_each_problem_and_no_secret(self):
        cfg = self.cfg()
        base = dict(ENVIRON)
        without = {k: v for k, v in base.items() if k != "KHR_INTAKE_PROXY"}
        cases = {
            "intake: KHR_INTAKE_PROXY is not set": without,
            "intake: HTTPS_PROXY points at gateway:10256, not the khr gateway at "
            "gateway:10255": dict(
                base, KHR_INTAKE_PROXY="http://intake-secret@gateway:10256"
            ),
            "khr-shadow: HTTPS_PROXY points at 127.0.0.1:10255, not the khr "
            "gateway at gateway:10255": dict(
                base, KHR_INTAKE_PROXY="http://intake-secret@127.0.0.1:10255"
            ),
            "intake: HTTPS_PROXY is not a proxy URL with a host and a port": dict(
                base, KHR_INTAKE_PROXY="gateway"
            ),
            "judge: KHR_SHADOW_JUDGE_PROXY is not set": {
                k: v for k, v in base.items() if k != "KHR_SHADOW_JUDGE_PROXY"
            },
            "judge: KHR_SHADOW_JUDGE_PROXY points at elsewhere:10255, not the khr "
            "gateway at gateway:10255": dict(
                base, KHR_SHADOW_JUDGE_PROXY="http://judge-secret@elsewhere:10255"
            ),
        }
        for want, environ in cases.items():
            with self.subTest(want):
                problems = supervisor.preflight(cfg, environ)
                self.assertIn(want, problems)
                self.assertNotIn("secret", json.dumps(problems))

    def test_preflight_checks_the_ca_and_direct_gitlab(self):
        cfg = self.cfg()
        ca = self.i.data / "ca.pem"
        ca.write_text("")
        self.assertIn(
            "intake: SSL_CERT_FILE is not a non-empty file",
            supervisor.preflight(cfg, ENVIRON),
        )
        ca.unlink()
        self.assertIn(
            "intake: SSL_CERT_FILE does not exist", supervisor.preflight(cfg, ENVIRON)
        )
        ca.write_text("ca\n")
        self.i.shadow["directGitLab"] = True
        cfg = self.cfg()
        self.assertEqual(
            supervisor.preflight(cfg, ENVIRON),
            ["the khr-shadow config sets directGitLab (tests only)"],
        )

    def test_judge_overrides_may_set_only_model_settings(self):
        self.i.shadow["judge"]["configOverrides"] = [
            'model="gpt-test"',
            'model_reasoning_effort="high"',
            'openai_base_url="https://inference.example/v1"',
        ]
        self.assertEqual(supervisor.preflight(self.cfg(), ENVIRON), [])
        for bad in (
            "features.shell_tool=true",
            'model_providers.x.base_url="https://inference.example/v1"',
            'mcp_servers.x.command="sh"',
            'sandbox_mode="workspace-write"',
            'web_search="live"',
        ):
            with self.subTest(bad):
                self.i.shadow["judge"]["configOverrides"] = [bad]
                self.i.shadow["judge"]["enabled"] = False  # checked even when off
                problems = supervisor.preflight(self.cfg(), ENVIRON)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("configOverrides may set only", problems[0])
                self.assertIn(repr(bad.split("=")[0]), problems[0])
        self.i.shadow["judge"]["configOverrides"] = []
        self.i.shadow["judge"]["codex"] = "/tmp/elsewhere/codex"
        self.assertEqual(
            supervisor.preflight(self.cfg(), ENVIRON),
            ["judge: codex must be the image's codex (a bare name)"],
        )
        self.i.shadow["judge"]["codex"] = "codex"
        # Production runs no judge and reads no khr-shadow config.
        self.assertEqual(supervisor.preflight(self.cfg("production"), ENVIRON), [])

    def test_judge_proxy_is_checked_only_when_the_judge_runs(self):
        no_judge = {k: v for k, v in ENVIRON.items() if k != "KHR_SHADOW_JUDGE_PROXY"}
        self.assertEqual(supervisor.preflight(self.cfg("production"), no_judge), [])
        self.i.report["shadowJudge"] = False
        self.assertEqual(supervisor.preflight(self.cfg(), no_judge), [])
        self.i.report["shadowJudge"] = True
        self.i.shadow["judge"]["enabled"] = False
        self.assertEqual(supervisor.preflight(self.cfg(), no_judge), [])

    def test_a_refused_preflight_starts_nothing(self):
        self.cfg()
        environ = {k: v for k, v in ENVIRON.items() if k != "KHR_INTAKE_PROXY"}
        for argv in (["run"], ["intake", "--", "poll", "--dry-run"]):
            with (
                self.subTest(argv),
                mock.patch.dict(os.environ, environ, clear=True),
                mock.patch.object(supervisor, "Supervisor") as sup,
                mock.patch.object(supervisor, "prepare_home") as home,
                mock.patch.object(supervisor.subprocess, "run") as run,
            ):
                code = supervisor.main(["--config", str(self.i.ops_path), *argv])
                self.assertEqual(code, supervisor.PREFLIGHT_EXIT)
                sup.assert_not_called()
                run.assert_not_called()
                home.assert_not_called()

    # --- leftovers of a report run ------------------------------------------

    def test_report_leftovers_are_killed_but_never_intake(self):
        cfg = self.cfg(reportFirstDelaySeconds=0)
        h = Harness(cfg)
        killed = []
        h.sup.kill = lambda pid, sig: killed.append((pid, sig))
        h.run_for(2)
        intake, report = h.of("intake")[0], h.of("report")[0]
        h.sup.procs = lambda: [
            (1, 1),
            (os.getpid(), os.getpgrp()),
            (intake.pid, intake.pid),
            (intake.pid + 500, intake.pid),  # a child of intake
            (900, 900),  # the judge's codex, in its own session
            (901, 900),
        ]
        report.done = True
        h.run_for(1)
        self.assertEqual(sorted(killed), [(900, signal.SIGKILL), (901, signal.SIGKILL)])
        self.assertIsNone(intake.poll())

    def test_report_timeout_also_kills_the_leftovers(self):
        cfg = self.cfg(reportFirstDelaySeconds=0, reportTimeoutSeconds=600)
        h = Harness(cfg)
        killed = []
        h.sup.kill = lambda pid, sig: killed.append(pid)
        h.sup.procs = lambda: [(900, 900)]
        h.run_for(602)
        self.assertEqual(h.sup.report["timeouts"], 1)
        self.assertIn(900, killed)

    def test_the_sweep_is_wired_only_inside_the_container(self):
        self.cfg()
        for inside, want in ((False, None), (True, supervisor.container_procs)):
            with (
                self.subTest(inside=inside),
                mock.patch.dict(os.environ, ENVIRON, clear=True),
                mock.patch.object(supervisor, "in_container", return_value=inside),
                mock.patch.object(supervisor, "prepare_home"),
                mock.patch.object(supervisor, "Supervisor") as sup,
            ):
                supervisor.main(["--config", str(self.i.ops_path), "run"])
                self.assertIs(sup.call_args.kwargs["procs"], want)

    def test_without_procs_nothing_is_swept(self):
        h = Harness(self.cfg(reportFirstDelaySeconds=0))
        self.assertIsNone(h.sup.procs)
        h.run_for(2)
        h.of("report")[0].done = True
        h.run_for(1)  # no /proc scan outside the container

    def test_no_intake_proxy_means_no_intake(self):
        cfg = self.cfg(reportFirstDelaySeconds=86400)
        env = {k: v for k, v in ENVIRON.items() if k != "KHR_INTAKE_PROXY"}
        h = Harness(cfg, env)
        h.run_for(5)
        self.assertEqual(h.of("intake"), [])
        self.assertEqual(h.sup.intake["state"], "refused")

    def test_status_file_holds_no_secret(self):
        cfg = self.cfg(reportFirstDelaySeconds=0)
        h = Harness(cfg)
        h.run_for(31)
        path = opsconfig.status_file(cfg)
        text = path.read_text()
        self.assertNotIn("secret", text)
        doc = json.loads(text)
        self.assertEqual(doc["schema"], "khr-ops-status/1")
        self.assertEqual(doc["intake"]["state"], "running")
        self.assertTrue(doc["report"]["running"])
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_stop_ends_both_children(self):
        cfg = self.cfg(reportFirstDelaySeconds=0)
        h = Harness(cfg)
        h.run_for(2)
        intake, report = h.of("intake")[0], h.of("report")[0]
        h.sup.stop()
        self.assertEqual({pid for pid, _ in h.kills}, {intake.pid, report.pid})
        self.assertEqual(h.sup.status()["intake"]["state"], "stopped")


if __name__ == "__main__":
    unittest.main()
