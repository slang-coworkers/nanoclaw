"""The docker argv the launcher builds: exact mounts, one network, no secrets."""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))

import khr_ops
import opsconfig
from helpers import Install
from opsconfig import OpsConfigError

UID, GID = os.getuid(), os.getgid()


def mounts_of(argv: list[str]) -> dict[str, tuple[str, bool]]:
    out = {}
    for i, a in enumerate(argv):
        if a == "--mount":
            parts = dict(
                p.split("=", 1) if "=" in p else (p, "") for p in argv[i + 1].split(",")
            )
            assert parts["type"] == "bind", argv[i + 1]
            out[parts["target"]] = (parts["source"], "readonly" not in parts)
    return out


def values(argv: list[str], flag: str) -> list[str]:
    return [argv[i + 1] for i, a in enumerate(argv) if a == flag]


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.i = Install()

    def tearDown(self):
        self.i.close()

    def argv(self, command=("run",), name="khr-ops"):
        cfg = self.i.load()
        mounts = khr_ops.check_all(cfg, UID, None)
        return khr_ops.docker_argv(cfg, mounts, UID, GID, list(command), name)

    def test_shadow_mode_argv_is_exactly_this(self):
        argv = self.argv()
        r, co = self.i.root, self.i.checkout
        g = co / "groups"
        skills = co / "container" / "skills"
        expected = {
            # target: (source, read-write)
            str(r / "conf/intake.json"): (str(r / "conf/intake.json"), False),
            str(r / "conf/shadow.json"): (str(r / "conf/shadow.json"), False),
            str(r / "conf/report.json"): (str(r / "conf/report.json"), False),
            str(r / "conf/ops.json"): (str(r / "conf/ops.json"), False),
            str(r / "state/intake"): (str(r / "state/intake"), True),
            str(r / "state/shadow"): (str(r / "state/shadow"), True),
            str(r / "reports/shadow"): (str(r / "reports/shadow"), True),
            str(r / "reports/supervise"): (str(r / "reports/supervise"), True),
            str(r / "ops/run"): (str(r / "ops/run"), True),
            # CLI socket, confirmation reads and the CA: data/, read only.
            str(co / "data"): (str(co / "data"), False),
            str(g): (str(r / "ops/groups"), False),
            str(g / "khrbotnv"): (str(g / "khrbotnv"), True),
            str(g / "khr-publisher"): (str(g / "khr-publisher"), True),
            str(g / "orchestrator"): (str(g / "orchestrator"), True),
            str(skills / "khr-intake"): (str(skills / "khr-intake"), False),
            str(skills / "khr-shadow"): (str(skills / "khr-shadow"), False),
            str(skills / "khr-supervise"): (str(skills / "khr-supervise"), False),
            str(skills / "khr-ops"): (str(skills / "khr-ops"), False),
            "/etc/codex/requirements.toml": (
                str(skills / "khr-ops/codex-requirements.toml"),
                False,
            ),
        }
        self.assertEqual(mounts_of(argv), expected)
        # The unrelated group, the prod state and the docker socket: never.
        text = " ".join(argv)
        for absent in ("unrelated", "prod-intake", "reports/prod", "docker.sock"):
            self.assertNotIn(absent, text)
        self.assertNotIn("-v", argv)
        self.assertNotIn("--privileged", argv)
        self.assertEqual(values(argv, "--network"), ["khr-gateway-net"])
        self.assertEqual(values(argv, "--user"), [f"{UID}:{GID}"])
        self.assertEqual(values(argv, "--cap-drop"), ["ALL"])
        self.assertEqual(values(argv, "--security-opt"), ["no-new-privileges"])
        self.assertEqual(values(argv, "--pull"), ["never"])
        self.assertEqual(values(argv, "--env-file"), [str(self.i.env_file)])
        for flag in ("--read-only", "--init", "--rm"):
            self.assertIn(flag, argv)
        self.assertEqual(values(argv, "--pids-limit"), ["256"])
        self.assertEqual(values(argv, "--memory"), ["2g"])
        self.assertTrue(values(argv, "--tmpfs")[0].startswith("/tmp:"))
        # No proxy and no secret on argv: the proxies come from the env file.
        self.assertFalse([e for e in values(argv, "-e") if "PROXY" in e.upper()])
        self.assertNotIn("token", text)
        self.assertEqual(argv[-3:], ["--config", str(r / "conf/ops.json"), "run"])
        self.assertEqual((r / "ops/groups").stat().st_mode & 0o777, 0o700)
        self.assertEqual(
            sorted(p.name for p in (r / "ops/groups").iterdir()),
            ["khr-publisher", "khrbotnv", "orchestrator"],
        )

    def test_production_mode_mounts_no_shadow_state(self):
        self.i.ops["mode"] = "production"
        argv = self.argv()
        mounts = mounts_of(argv)
        r, skills = self.i.root, self.i.checkout / "container" / "skills"
        self.assertIn(str(r / "state/prod-intake"), mounts)
        self.assertIn(str(r / "reports/prod"), mounts)
        for shadow_only in (
            r / "state/intake",
            r / "state/shadow",
            r / "reports/shadow",
            r / "reports/supervise",
            r / "conf/shadow.json",
            skills / "khr-shadow",
        ):
            self.assertNotIn(str(shadow_only), mounts)
        self.assertNotIn("/etc/codex/requirements.toml", mounts)
        self.assertNotIn("shadow.json", " ".join(argv))

    def test_production_refuses_the_shadow_state(self):
        self.i.ops["mode"] = "production"
        self.i.prod_intake["stateDir"] = self.i.p("state/intake")
        with self.assertRaisesRegex(OpsConfigError, "shadow intake state"):
            self.argv()
        self.i.prod_intake["stateDir"] = self.i.p("state/prod-intake")
        self.i.prod_report["reportDir"] = self.i.p("reports/supervise")
        with self.assertRaisesRegex(OpsConfigError, "only its own state"):
            self.argv()

    def test_shadow_refuses_the_production_state(self):
        self.i.intake["stateDir"] = self.i.p("state/prod-intake")
        self.i.shadow["intakeStateDir"] = self.i.p("state/prod-intake")
        with self.assertRaisesRegex(OpsConfigError, "production intake state"):
            self.argv()

    def test_production_never_names_khr_shadow(self):
        self.i.ops["mode"] = "production"
        self.i.ops["production"]["shadowConfig"] = self.i.p("conf/shadow.json")
        with self.assertRaisesRegex(OpsConfigError, "unknown keys"):
            self.i.load()
        del self.i.ops["production"]["shadowConfig"]
        self.i.prod_report["shadowConfig"] = self.i.p("conf/shadow.json")
        with self.assertRaisesRegex(OpsConfigError, "never names khr-shadow"):
            self.argv()
        del self.i.prod_report["shadowConfig"]
        del self.i.ops["shadow"]
        with self.assertRaisesRegex(OpsConfigError, "needs the shadow block"):
            self.i.load()

    def test_refusals(self):
        cases = [
            (lambda: self.i.ops.update(network="host"), "network"),
            (lambda: self.i.ops.update(network="none"), "network"),
            (lambda: self.i.intake.update(stateDir="~/state"), "no ~"),
            (
                lambda: self.i.intake.update(stateDir=str(self.i.checkout / "state")),
                "inside the checkout",
            ),
            (lambda: self.i.report.update(gatewayAuditCommand=["x"]), "gateway log"),
            (
                lambda: self.i.shadow.update(judge={"codex": "/usr/bin/codex"}),
                "bare name",
            ),
            (
                lambda: self.i.report.update(serviceStatusFile=self.i.p("x.json")),
                "serviceStatusFile",
            ),
            (
                lambda: self.i.ops.update(envPassthrough=["HTTPS_PROXY"]),
                "envPassthrough",
            ),
            (
                lambda: self.i.ops.update(envPassthrough=["LD_PRELOAD"]),
                "envPassthrough",
            ),
        ]
        for change, message in cases:
            with self.subTest(message=message):
                self.i.write_configs()
                change()
                with self.assertRaisesRegex(OpsConfigError, message):
                    self.argv()
        self.i.write_configs()
        self.argv()  # the fixture itself is valid

    def test_env_file_rules(self):
        self.i.write_env("KHR_INTAKE_PROXY=http://t@g:1\n", 0o644)
        with self.assertRaisesRegex(OpsConfigError, "0600"):
            self.argv()
        self.i.write_env("KHR_INTAKE_PROXY=http://t@g:1\nHTTPS_PROXY=http://x@y:2\n")
        with self.assertRaises(OpsConfigError) as ctx:
            self.argv()
        self.assertNotIn("x@y", str(ctx.exception))
        self.i.write_env("KHR_SHADOW_JUDGE_PROXY=http://t@g:1\n")
        with self.assertRaisesRegex(OpsConfigError, "KHR_INTAKE_PROXY"):
            self.argv()

    def test_symlinked_group_folder_is_refused(self):
        g = self.i.checkout / "groups"
        os.rename(g / "khr-publisher", self.i.root / "elsewhere")
        (g / "khr-publisher").symlink_to(self.i.root / "elsewhere")
        with self.assertRaisesRegex(OpsConfigError, "symlink"):
            self.argv()

    def test_rw_inside_a_read_only_mount_is_refused(self):
        # The report dir inside data/ (mounted read only) cannot be written.
        self.i.report["reportDir"] = str(self.i.data / "reports")
        (self.i.data / "reports").mkdir()
        with self.assertRaisesRegex(OpsConfigError, "inside the checkout|read-only"):
            self.argv()

    def test_one_off_intake_command(self):
        argv = self.argv(["intake", "--", "poll", "--dry-run"], "khr-ops-intake-1")
        self.assertEqual(values(argv, "--name"), ["khr-ops-intake-1"])
        self.assertEqual(argv[-4:], ["intake", "--", "poll", "--dry-run"])
        self.assertEqual(values(argv, "--network"), ["khr-gateway-net"])

    def test_docker_cli_env_is_scrubbed(self):
        cfg = self.i.load()
        original = self.i.root / "dot-docker"
        (original / "contexts").mkdir(parents=True)
        (original / "config.json").write_text(
            json.dumps(
                {
                    "currentContext": "remote",
                    "proxies": {"default": {"httpsProxy": "http://leak:1"}},
                    "auths": {"registry": {"auth": "secret"}},
                }
            )
        )
        env = khr_ops.docker_env(
            cfg,
            {
                "PATH": "/usr/bin",
                "HOME": str(self.i.root),
                "DOCKER_CONFIG": str(original),
                "HTTPS_PROXY": "http://leak:2",
                "https_proxy": "http://leak:3",
                "NO_PROXY": "*",
                "AWS_SECRET_ACCESS_KEY": "x",
            },
        )
        self.assertEqual(set(env), {"PATH", "HOME", "DOCKER_CONFIG"})
        private = Path(env["DOCKER_CONFIG"])
        self.assertEqual(
            json.loads((private / "config.json").read_text()),
            {"currentContext": "remote"},
        )
        self.assertEqual(os.readlink(private / "contexts"), str(original / "contexts"))
        self.assertEqual((private / "config.json").stat().st_mode & 0o777, 0o600)

    def test_preflight_refuses_a_proxy_that_is_not_the_khr_gateway(self):
        judge = "KHR_SHADOW_JUDGE_PROXY=http://judge-token@gateway:10255\n"
        intake = "KHR_INTAKE_PROXY=http://intake-token@gateway:10255\n"
        cases = {
            "intake: HTTPS_PROXY points at gateway:10256, not the khr gateway at "
            "gateway:10255": "KHR_INTAKE_PROXY=http://intake-token@gateway:10256\n"
            + judge,
            "intake: HTTPS_PROXY points at 127.0.0.1:10255": (
                "KHR_INTAKE_PROXY=http://intake-token@127.0.0.1:10255\n" + judge
            ),
            "judge: KHR_SHADOW_JUDGE_PROXY points at other:10255": intake
            + "KHR_SHADOW_JUDGE_PROXY=http://judge-token@other:10255\n",
            "judge: KHR_SHADOW_JUDGE_PROXY is not set": intake,
        }
        for want, text in cases.items():
            with self.subTest(want):
                self.i.write_env(text)
                with self.assertRaises(OpsConfigError) as ctx:
                    self.argv()
                self.assertIn(want, str(ctx.exception))
                self.assertNotIn("token", str(ctx.exception))

    def test_a_judge_override_that_could_give_it_a_tool_is_refused(self):
        self.i.shadow["judge"]["configOverrides"] = ["features.shell_tool=true"]
        with self.assertRaises(opsconfig.GatewayRefusal) as ctx:
            self.argv()
        self.assertIn("configOverrides may set only", str(ctx.exception))

    def test_production_needs_no_judge_proxy(self):
        self.i.ops["mode"] = "production"
        self.i.write_env("KHR_INTAKE_PROXY=http://intake-token@gateway:10255\n")
        self.argv()

    def test_preflight_refuses_an_empty_ca_and_direct_gitlab(self):
        (self.i.data / "ca.pem").write_text("")
        with self.assertRaisesRegex(OpsConfigError, "SSL_CERT_FILE is not a non-empty"):
            self.argv()
        (self.i.data / "ca.pem").write_text("ca\n")
        for what, doc in (("intake", self.i.intake), ("khr-shadow", self.i.shadow)):
            with self.subTest(what):
                doc["directGitLab"] = True
                with self.assertRaisesRegex(
                    OpsConfigError, f"the {what} config sets directGitLab"
                ):
                    self.argv()
                del doc["directGitLab"]

    def fake_docker(self, internal="true", networks=None, rc=0):
        on = {
            "Aliases": ["gateway"],
            "DNSNames": ["khr-gateway", "gateway"],
            "IPAddress": "172.20.0.2",
        }
        networks = {"khr-gateway-net": on} if networks is None else networks
        asked = []

        def query(argv):
            asked.append(argv)
            if argv[0] == "network":
                return rc, internal + "\n"
            return 0, json.dumps(networks)

        return query, asked

    def test_the_network_must_be_internal_with_the_gateway_on_it(self):
        cfg = self.i.load()
        query, asked = self.fake_docker()
        khr_ops.check_network(cfg, query)
        self.assertEqual(
            asked,
            [
                [
                    "network",
                    "inspect",
                    "khr-gateway-net",
                    "--format",
                    "{{json .Internal}}",
                ],
                [
                    "container",
                    "inspect",
                    "khr-gateway",
                    "--format",
                    "{{json .NetworkSettings.Networks}}",
                ],
            ],
        )
        for host in ("172.20.0.2", "khr-gateway"):
            self.i.ops["gateway"] = {
                "container": "khr-gateway",
                "host": host,
                "port": 1,
            }
            khr_ops.check_network(self.i.load(), self.fake_docker()[0])
        self.i.ops["gateway"] = {
            "container": "khr-gateway",
            "host": "gateway",
            "port": 1,
        }
        cfg = self.i.load()
        refusals = {
            "is not internal": self.fake_docker(internal="false"),
            "cannot be inspected": self.fake_docker(rc=1),
            "is not on khr-gateway-net": self.fake_docker(
                networks={"bridge": {"Aliases": ["gateway"]}}
            ),
        }
        for want, (query, _) in refusals.items():
            with self.subTest(want), self.assertRaisesRegex(OpsConfigError, want):
                khr_ops.check_network(cfg, query)
        self.i.ops["gateway"] = {"container": "khr-gateway", "host": "other", "port": 1}
        with self.assertRaisesRegex(OpsConfigError, "not the name, an alias"):
            khr_ops.check_network(self.i.load(), self.fake_docker()[0])

    def check_command(self, query) -> tuple[int, str, str]:
        env = {"PATH": "/usr/bin", "HOME": str(self.i.root / "home")}
        self.i.save()
        argv = ["--config", str(self.i.ops_path), "check"]
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, env, clear=True),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = khr_ops.main(argv, query=query)
        return code, out.getvalue(), err.getvalue()

    def test_check_command_runs_every_check(self):
        code, out, err = self.check_command(self.fake_docker()[0])
        self.assertEqual(code, 0, err)
        self.assertIn("khr-gateway-net", out)
        self.assertNotIn("token", out)
        code, out, err = self.check_command(self.fake_docker(internal="false")[0])
        self.assertEqual(code, 3)  # a gateway refusal: the unit does not restart
        self.assertIn("is not internal", err)
        self.assertEqual(out, "")
        code, out, err = self.check_command(self.fake_docker(rc=1)[0])
        self.assertEqual(code, 2)  # docker may not be up yet: the unit retries
        self.assertIn("cannot be inspected", err)
        self.i.write_env("KHR_INTAKE_PROXY=http://intake-token@gateway:1\n")
        code, out, err = self.check_command(self.fake_docker()[0])
        self.assertEqual(code, 3)
        self.assertIn("not the khr gateway", err)
        self.assertNotIn("token", err)

    def test_ops_config_rules(self):
        self.i.ops["mode"] = "staging"
        with self.assertRaisesRegex(OpsConfigError, "mode"):
            self.i.load()
        self.i.ops["mode"] = "shadow"
        self.i.ops["reportTimeoutSeconds"] = 7200
        with self.assertRaisesRegex(OpsConfigError, "reportTimeoutSeconds"):
            self.i.load()
        del self.i.ops["reportTimeoutSeconds"]
        self.i.ops["extra"] = 1
        with self.assertRaisesRegex(OpsConfigError, "unknown"):
            self.i.load()
        del self.i.ops["extra"]
        for bad in (
            {"container": "khr-gateway", "host": "gateway", "port": "10255"},
            {"container": "khr-gateway", "host": "gate/way", "port": 10255},
            {"container": "khr-gateway", "host": "gateway"},
        ):
            self.i.ops["gateway"] = bad
            with self.assertRaisesRegex(OpsConfigError, "gateway must be"):
                self.i.load()
        del self.i.ops["gateway"]
        with self.assertRaisesRegex(OpsConfigError, "missing ops config keys"):
            self.i.load()
        self.i.ops["gateway"] = {"container": "khr-gateway", "host": "GW", "port": 1}
        cfg = self.i.load()
        self.assertEqual(opsconfig.expect(cfg), ("gw", 1))
        self.assertEqual(
            opsconfig.status_file(cfg), self.i.root / "ops/run/status.json"
        )


if __name__ == "__main__":
    unittest.main()
