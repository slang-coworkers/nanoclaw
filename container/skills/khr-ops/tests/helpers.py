"""A fake install for the khr-ops tests: invented paths, no docker, no network."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import opsconfig

GROUPS = ("khrbotnv", "khr-publisher", "orchestrator", "unrelated")


class Install:
    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        # Resolved: on macOS the temp dir is behind a symlink.
        self.root = Path(os.path.realpath(self.tmp.name))
        self.checkout = self.root / "install"
        for skill in ("khr-intake", "khr-shadow", "khr-supervise", "khr-ops"):
            (self.checkout / "container" / "skills" / skill / "scripts").mkdir(
                parents=True
            )
        (self.checkout / "container/skills/khr-ops/codex-requirements.toml").write_text(
            "# empty\n"
        )
        for g in GROUPS:
            (self.checkout / "groups" / g).mkdir(parents=True)
        (self.checkout / "groups/khrbotnv/jobs").mkdir()
        (self.checkout / "groups/khrbotnv/khr-cache").mkdir()
        self.data = self.checkout / "data"
        self.data.mkdir()
        (self.data / "ca.pem").write_text("ca\n")
        # The launcher mounts the socket's directory, never the socket file.
        self.sock = self.data / "cli.sock"
        self.sock.write_text("")
        self.conf = self.root / "conf"
        self.conf.mkdir()
        for d in (
            "state/intake",
            "state/shadow",
            "state/prod-intake",
            "reports/shadow",
            "reports/supervise",
            "reports/prod",
            "ops",
        ):
            (self.root / d).mkdir(parents=True)
        self.env_file = self.conf / "ops.env"
        self.write_env(
            "KHR_INTAKE_PROXY=http://intake-token@gateway:10255\n"
            "KHR_SHADOW_JUDGE_PROXY=http://judge-token@gateway:10255\n"
            "OPENAI_API_KEY=placeholder\n"
        )
        self.write_configs()

    def write_env(self, text: str, mode: int = 0o600) -> None:
        self.env_file.write_text(text)
        os.chmod(self.env_file, mode)

    def p(self, rel: str) -> str:
        return str(self.root / rel)

    def write_configs(self, **ops_extra) -> None:
        co = str(self.checkout)
        g = f"{co}/groups"
        self.intake = {
            "gitlabUrl": "https://gitlab.example.test",
            "stateDir": self.p("state/intake"),
            "groupDir": f"{g}/khrbotnv",
            "jobsDir": f"{g}/khrbotnv/jobs",
            "replyGroupDir": f"{g}/khr-publisher",
            "cliSocket": str(self.sock),
            "intervalSeconds": 60,
        }
        self.shadow = {
            "gitlabUrl": "https://gitlab.example.test",
            "jobsDir": f"{g}/khrbotnv/jobs",
            "repoCacheDir": f"{g}/khrbotnv/khr-cache",
            "intakeStateDir": self.p("state/intake"),
            "stateDir": self.p("state/shadow"),
            "reportDir": self.p("reports/shadow"),
            "judge": {"codex": "codex", "envPassthrough": ["OPENAI_API_KEY"]},
        }
        status = self.p("ops/run/status.json")
        self.report = {
            "installRoot": co,
            "intakeConfig": self.p("conf/intake.json"),
            "shadowConfig": self.p("conf/shadow.json"),
            "jobsDir": f"{g}/khrbotnv/jobs",
            "reportDir": self.p("reports/supervise"),
            "publishDir": f"{g}/orchestrator/khr-supervise",
            "serviceStatusFile": status,
            "shadowJudge": True,
        }
        self.prod_intake = dict(self.intake, stateDir=self.p("state/prod-intake"))
        self.prod_report = {
            "mode": "production",
            "installRoot": co,
            "intakeConfig": self.p("conf/prod-intake.json"),
            "jobsDir": f"{g}/khrbotnv/jobs",
            "reportDir": self.p("reports/prod"),
            "publishDir": f"{g}/orchestrator/khr-supervise",
            "serviceStatusFile": status,
        }
        self.ops = {
            "mode": "shadow",
            "image": "nanoclaw-agent-v2-test:latest",
            "network": "khr-gateway-net",
            "gateway": {"container": "khr-gateway", "host": "gateway", "port": 10255},
            "checkout": co,
            "envFile": str(self.env_file),
            "caFile": str(self.data / "ca.pem"),
            "opsDir": self.p("ops"),
            "envPassthrough": ["OPENAI_API_KEY"],
            "shadow": {
                "intakeConfig": self.p("conf/intake.json"),
                "shadowConfig": self.p("conf/shadow.json"),
                "reportConfig": self.p("conf/report.json"),
            },
            "production": {
                "intakeConfig": self.p("conf/prod-intake.json"),
                "reportConfig": self.p("conf/prod-report.json"),
            },
            **ops_extra,
        }
        self.save()

    def save(self) -> None:
        for name, doc in (
            ("intake.json", self.intake),
            ("shadow.json", self.shadow),
            ("report.json", self.report),
            ("prod-intake.json", self.prod_intake),
            ("prod-report.json", self.prod_report),
            ("ops.json", self.ops),
        ):
            (self.conf / name).write_text(json.dumps(doc))

    @property
    def ops_path(self) -> Path:
        return self.conf / "ops.json"

    def load(self) -> dict:
        self.save()
        return opsconfig.load(self.ops_path)

    def close(self) -> None:
        self.tmp.cleanup()
