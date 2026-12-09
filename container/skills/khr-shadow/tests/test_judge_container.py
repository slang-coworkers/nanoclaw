from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import helpers
import judge
from judge import (
    C_CA,
    C_LIMITS,
    C_TMPFS,
    CONTAINER_CODEX,
    DEADLINE_SCRIPT,
    DISABLED_FEATURES,
    PROBE_SCRIPT,
    RUN_SCRIPT,
    Container,
    build_request,
    check_capabilities,
    codex_command,
    mode_problem,
    run_judge,
)

# Set by the shell or the child Python itself, not passed.
_CHILD_ADDED = {"PWD", "SHLVL", "_", "OLDPWD", "LC_CTYPE", "__CF_USER_TEXT_ENCODING"}
PROXY_ENV = "KHR_SHADOW_JUDGE_CONTAINER_PROXY"
IN_NETWORK = "http://judge-gateway.invalid:10255"
NETWORK = "khr-gateway-net"
IMAGE = "agent-image.invalid/agent:test"


class ContainerJudge(unittest.TestCase):
    """The judge in the agent image: one CA mount, one network, no inherited proxy."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ca = self.root / "gateway-ca.pem"
        self.ca.write_text("invented CA\n")
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.root),
            "DOCKER_HOST": "unix:///invalid/docker.sock",
            "HTTPS_PROXY": "http://intake.invalid:1",  # khr-intake's
            "http_proxy": "http://intake.invalid:1",
            "ALL_PROXY": "http://intake.invalid:1",
            "NO_PROXY": "*",
            judge.JUDGE_PROXY_VAR: helpers.TEST_JUDGE_PROXY,  # the host-port URL
            PROXY_ENV: IN_NETWORK,
            "SSL_CERT_FILE": "/host/ca.pem",
            "GITLAB_TOKEN": "must-not-pass",
            "EXTRA_OK": "yes",
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def spec(self, mode: str) -> tuple[Container, Path]:
        docker, record = helpers.fake_docker(self.root, mode)
        raw = {
            "image": IMAGE,
            "network": NETWORK,
            "proxyEnv": PROXY_ENV,
            "caFile": str(self.ca),
        }
        spec = Container.from_config(raw)
        return Container(
            spec.image, spec.network, spec.proxy_env, spec.ca_file, str(docker)
        ), record

    def runs(self, record: Path) -> list[dict]:
        files = sorted(record.glob("run-*.json"), key=lambda p: int(p.stem[4:]))
        return [json.loads(p.read_text()) for p in files]

    def judge(self, mode: str, timeout: float = 20, **kw):
        spec, record = self.spec(mode)
        request = build_request({"resultA": {"reply": "SECRETDATASENTINEL"}})
        with mock.patch.dict(os.environ, self.env, clear=True):
            v = run_judge(
                codex_command(CONTAINER_CODEX),
                request,
                timeout,
                ['model="m1"'],
                ["EXTRA_OK", "HTTPS_PROXY", "NO_PROXY", judge.JUDGE_PROXY_VAR, "HOME"],
                container=spec,
                **kw,
            )
        return v, record, request

    def test_exact_argv_env_file_and_stdin(self) -> None:
        v, record, request = self.judge("same")
        self.assertEqual((v.verdict, v.error), ("same", None))
        (got,) = self.runs(record)
        argv = got["argv"]
        name = argv[argv.index("--name") + 1]
        self.assertRegex(name, r"^khr-shadow-judge-[0-9a-f]{16}$")
        env_file = argv[argv.index("--env-file") + 1]
        inner_at = argv.index("khr-shadow-judge") + 1
        deadline = argv[argv.index("khr-shadow-deadline") + 1]
        self.assertLess(abs(int(deadline) - time.time() - 20), 5)
        expected_head = [
            "run", "--rm", "-i", "--pull", "never", "--name", name,
            "--read-only", "--tmpfs", C_TMPFS,
            "--mount", f"type=bind,source={self.ca},target={C_CA},readonly",
            "--network", NETWORK,
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", *C_LIMITS,
            "--env-file", env_file, "--workdir", "/", "--entrypoint", "/bin/sh",
            IMAGE, "-c", DEADLINE_SCRIPT, "khr-shadow-deadline", deadline,
            RUN_SCRIPT, "khr-shadow-judge",
        ]  # fmt: skip
        self.assertEqual(argv[:inner_at], expected_head)
        # The same fixed codex exec, with the tmpfs paths and the override.
        expected_inner = [
            "codex", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
            "--skip-git-repo-check", "-s", "read-only",
            "-c", 'approval_policy="never"', "-c", 'sandbox_mode="read-only"',
            "-c", "mcp_servers={}", "-c", "project_doc_max_bytes=0",
            "-c", 'history.persistence="none"', "-c", 'shell_environment_policy.inherit="none"',
            "-c", 'web_search="disabled"', "-c", 'log_dir="/judge/log"',
            "-c", 'sqlite_home="/judge/sqlite"',
            "-c", "developer_instructions=" + json.dumps(request[0]),
            *[x for f in DISABLED_FEATURES for x in ("--disable", f)],
            "--output-schema", "/judge/schema.json", "-o", "/judge/out.json",
            "-c", 'model="m1"', "-",
        ]  # fmt: skip
        self.assertEqual(argv[inner_at:], expected_inner)
        # No other mount, no host path but the CA, no -e, no privileges.
        for flag in ("-v", "--volume", "--volumes-from", "-e", "--env", "--privileged"):
            self.assertNotIn(flag, argv)
        self.assertEqual(argv.count("--mount"), 1)
        self.assertEqual(argv.count("--network"), 1)
        self.assertNotIn("--net", argv)
        # The container's whole environment: the in-network proxy only, the CA,
        # the tmpfs; envPassthrough cannot bring back an inherited proxy or HOME.
        lines = got["envFile"].splitlines()
        self.assertEqual(
            dict(line.split("=", 1) for line in lines),
            {
                "EXTRA_OK": "yes",
                "HTTPS_PROXY": IN_NETWORK,
                "https_proxy": IN_NETWORK,
                "HTTP_PROXY": IN_NETWORK,
                "http_proxy": IN_NETWORK,
                "SSL_CERT_FILE": C_CA,
                "CODEX_CA_CERTIFICATE": C_CA,
                "HOME": "/judge/home",
                "CODEX_HOME": "/judge/home",
                "TMPDIR": "/judge/tmp",
                "CODEX_SQLITE_HOME": "/judge/sqlite",
            },
        )
        # The docker CLI itself sees no proxy and no secret.
        cli_env = {k: x for k, x in got["env"].items() if k not in _CHILD_ADDED}
        self.assertEqual(
            cli_env,
            {
                "PATH": self.env["PATH"],
                "HOME": self.env["HOME"],
                "DOCKER_HOST": self.env["DOCKER_HOST"],
                "DOCKER_CERT_PATH": str((Path(self.env["HOME"]) / ".docker").resolve()),
                "DOCKER_CONFIG": str(Path(env_file).parent / "docker-config"),
            },
        )
        # The proxy URL is never in argv; the data is stdin, not argv.
        self.assertNotIn(IN_NETWORK, json.dumps(argv))
        self.assertNotIn("SECRETDATASENTINEL", json.dumps(argv))
        self.assertEqual(got["stdin"], request[1])
        # The private env file is gone afterwards.
        self.assertFalse(Path(env_file).exists())

    def test_operator_docker_config_is_not_used(self) -> None:
        # Its proxies would reach every container; its auths are credentials.
        docker_dir = self.root / ".docker"
        (docker_dir / "contexts").mkdir(parents=True)
        (docker_dir / "config.json").write_text(
            json.dumps(
                {
                    "currentContext": "khr",
                    "proxies": {"default": {"httpsProxy": "http://corp.invalid:3"}},
                    "auths": {"registry.invalid": {"auth": "must-not-pass"}},
                }
            )
        )
        spec, record = self.spec("same")
        seen = {}
        real = judge._docker_cli_env

        def spy(tmp):
            env = real(tmp)
            seen["config"] = json.loads(
                (Path(env["DOCKER_CONFIG"]) / "config.json").read_text()
            )
            seen["contexts"] = os.path.realpath(Path(env["DOCKER_CONFIG"]) / "contexts")
            return env

        with (
            mock.patch.dict(os.environ, self.env, clear=True),
            mock.patch.object(judge, "_docker_cli_env", side_effect=spy),
        ):
            v = run_judge(
                codex_command(CONTAINER_CODEX), build_request({}), 20, container=spec
            )
        self.assertEqual(v.verdict, "same")
        self.assertEqual(seen["config"], {"currentContext": "khr"})
        self.assertEqual(seen["contexts"], os.path.realpath(docker_dir / "contexts"))
        (got,) = self.runs(record)
        self.assertNotIn("corp.invalid", json.dumps(got))

    def test_timeout_kills_the_container_by_name(self) -> None:
        start = time.monotonic()
        v, record, _ = self.judge("sleep", timeout=1)
        self.assertEqual((v.verdict, v.error), (None, "timeout"))
        self.assertLess(time.monotonic() - start, 15)
        (got,) = self.runs(record)
        name = got["argv"][got["argv"].index("--name") + 1]
        self.assertEqual((record / "kills").read_text().split(), [name])

    def test_failures_are_undecided(self) -> None:
        for mode, error in (
            ("exit1", "exit-1"),
            ("noout", "no-output"),
            ("badjson", "invalid-json"),
        ):
            v, _, _ = self.judge(mode)
            self.assertEqual((v.verdict, v.error), (None, error), mode)
        self.assertEqual(self.judge("different")[0].verdict, "different")

    def test_missing_docker_is_not_started(self) -> None:
        spec, _ = self.spec("same")
        spec = Container(IMAGE, NETWORK, PROXY_ENV, str(self.ca), "/nonexistent/docker")
        with mock.patch.dict(os.environ, self.env, clear=True):
            v = run_judge(
                codex_command(CONTAINER_CODEX), build_request({}), 5, container=spec
            )
        self.assertEqual(v.error, "not-started")

    def test_gate_runs_the_same_probes_in_the_container(self) -> None:
        spec, record = self.spec("same")
        with mock.patch.dict(os.environ, self.env, clear=True):
            g = check_capabilities("", ['model="m1"'], [], timeout=20, container=spec)
        self.assertTrue(g.ok, g.reason)
        listing, shown = self.runs(record)
        for got, probe in (
            (listing, ["features", "list"]),
            (shown, ["debug", "prompt-input"]),
        ):
            argv = got["argv"]
            self.assertNotIn("-i", argv)  # stdin is /dev/null, as on the host
            self.assertEqual(argv[argv.index("khr-shadow-deadline") + 2], PROBE_SCRIPT)
            self.assertEqual(argv[argv.index("--network") + 1], NETWORK)
            inner = argv[argv.index("khr-shadow-judge") + 1 :]
            self.assertEqual(inner[:3], [CONTAINER_CODEX, *probe])
            self.assertIn('log_dir="/judge/log"', inner)
            self.assertIn('model="m1"', inner)
            self.assertIsNone(got["stdin"])
        for mode in ("leakyfeature", "leakytools", "nodev"):
            spec, _ = self.spec(mode)
            with mock.patch.dict(os.environ, self.env, clear=True):
                self.assertFalse(
                    check_capabilities("", timeout=20, container=spec).ok, mode
                )

    def test_unset_proxy_or_missing_ca_runs_nothing(self) -> None:
        spec, record = self.spec("same")
        env = {k: x for k, x in self.env.items() if k != PROXY_ENV}
        with mock.patch.dict(os.environ, env, clear=True):
            g = check_capabilities("", timeout=20, container=spec)
            v = run_judge(
                codex_command(CONTAINER_CODEX), build_request({}), 5, container=spec
            )
        self.assertEqual(g.reason, f"{PROXY_ENV} is not set")
        self.assertEqual(v.error, "no-judge-proxy")
        self.ca.unlink()
        with mock.patch.dict(os.environ, self.env, clear=True):
            g = check_capabilities("", timeout=20, container=spec)
            v = run_judge(
                codex_command(CONTAINER_CODEX), build_request({}), 5, container=spec
            )
        self.assertFalse(g.ok)
        self.assertEqual(v.error, "no-ca-file")
        self.assertEqual(self.runs(record), [])

    def test_a_value_with_a_line_break_is_refused(self) -> None:
        spec, record = self.spec("same")
        env = {**self.env, "EXTRA_OK": "yes\nHTTPS_PROXY=http://other.invalid:3"}
        with mock.patch.dict(os.environ, env, clear=True):
            v = run_judge(
                codex_command(CONTAINER_CODEX), build_request({}), 5, None,
                ["EXTRA_OK"], container=spec,
            )  # fmt: skip
        self.assertEqual(v.error, "bad-env")
        self.assertEqual(self.runs(record), [])


class Wrapper(unittest.TestCase):
    """The fixed in-container shell wrappers, run by sh with /judge moved to a temp dir."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "judge"
        self.root.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def sh(self, script: str, inner: list[str], data: str = ""):
        return subprocess.run(
            ["/bin/sh", "-c", script.replace("/judge", str(self.root)), "x", *inner],
            input=data.encode(),
            capture_output=True,
            check=False,
        )

    def test_run_script_prints_only_the_verdict_file(self) -> None:
        out = str(self.root / "out.json")
        done = self.sh(
            RUN_SCRIPT, [sys.executable, str(helpers.FAKE_JUDGE), "same", out], "d"
        )
        self.assertEqual(done.returncode, 0)
        self.assertEqual(json.loads(done.stdout)["verdict"], "same")
        self.assertEqual(
            json.loads((self.root / "schema.json").read_text()), judge.SCHEMA
        )
        for d in ("work", "log", "sqlite", "home", "tmp"):
            self.assertTrue((self.root / d).is_dir(), d)

    def test_run_script_failures(self) -> None:
        out = str(self.root / "out.json")
        base = [sys.executable, str(helpers.FAKE_JUDGE)]
        done = self.sh(RUN_SCRIPT, [*base, "exit1", out], "d")
        self.assertEqual((done.returncode, done.stdout), (1, b""))
        done = self.sh(RUN_SCRIPT, [*base, "noout", out], "d")
        self.assertEqual((done.returncode, done.stdout), (0, b""))

    def test_deadline_script(self) -> None:
        inner = [RUN_SCRIPT, "x", "/bin/echo", "never"]
        past = subprocess.run(
            ["/bin/sh", "-c", DEADLINE_SCRIPT, "d", str(int(time.time()) - 1), *inner],
            capture_output=True,
            check=False,
        )
        self.assertEqual((past.returncode, past.stdout), (124, b""))
        if shutil.which("timeout") is None:
            self.skipTest("no timeout(1) here; the agent image has coreutils")
        start = time.monotonic()
        done = subprocess.run(
            ["/bin/sh", "-c", DEADLINE_SCRIPT, "d", str(int(time.time()) + 2),
             "echo begun; exec sleep 30", "x"],
            capture_output=True,
            check=False,
        )  # fmt: skip
        # timeout(1) kills its own process group with SIGKILL, itself included.
        self.assertIn(done.returncode, (-signal.SIGKILL, 128 + signal.SIGKILL))
        self.assertEqual(done.stdout, b"begun\n")
        self.assertLess(time.monotonic() - start, 10)

    def test_probe_script_passes_stdout_and_status(self) -> None:
        done = self.sh(
            PROBE_SCRIPT, ["/bin/sh", "-c", "echo probe; echo err >&2; exit 3"]
        )
        self.assertEqual(
            (done.returncode, done.stdout, done.stderr), (3, b"probe\n", b"")
        )


GOOD = {
    "image": IMAGE,
    "network": NETWORK,
    "proxyEnv": PROXY_ENV,
    "caFile": "/etc/gateway/ca.pem",
}


class ContainerConfig(unittest.TestCase):
    def test_good(self) -> None:
        spec = Container.from_config(dict(GOOD))
        self.assertEqual(
            (spec.image, spec.network, spec.proxy_env, spec.ca_file, spec.docker),
            (IMAGE, NETWORK, PROXY_ENV, "/etc/gateway/ca.pem", "docker"),
        )

    def test_refused(self) -> None:
        for bad in (
            {"network": "host"},
            {"network": "none"},
            {"network": "container:other"},
            {"network": ""},
            {"image": "--privileged"},
            {"image": ""},
            {"proxyEnv": "HTTPS_PROXY"},
            {"proxyEnv": judge.JUDGE_PROXY_VAR},
            {"proxyEnv": "not a name"},
            {"caFile": "relative/ca.pem"},
            {"caFile": "/etc/ca.pem,readonly=false"},
            {"caFile": 7},
        ):
            with self.assertRaises(ValueError, msg=bad):
                Container.from_config({**GOOD, **bad})
        with self.assertRaises(ValueError):
            Container.from_config({**GOOD, "docker": "/tmp/docker"})
        with self.assertRaises(ValueError):
            Container.from_config({k: v for k, v in GOOD.items() if k != "caFile"})

    def test_exactly_one_mode(self) -> None:
        spec = Container.from_config(dict(GOOD))
        self.assertIsNone(mode_problem("codex", None))
        self.assertIsNone(mode_problem(None, spec))
        self.assertIn("both", mode_problem("codex", spec))
        self.assertIn("neither", mode_problem(None, None))


if __name__ == "__main__":
    unittest.main()
