"""The gateway guard: no GitLab read starts without HTTPS_PROXY and the gateway CA."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import world  # noqa: F401  (sets sys.path)
from gitlab_read import (
    GatewayError,
    ReadOnlyError,
    gateway_problems,
    proxy_problem,
    require_gateway,
)
from intake import ConfigError, load_config, main, repo_root
from world import Env, set_todos, todo

REPO = repo_root()
GITLAB = "https://gitlab.example.test"
PROXY = "http://x:intake-secret@gateway:10255"


class GuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ca = Path(self.tmp.name) / "ca.pem"
        self.ca.write_text("-----BEGIN CERTIFICATE-----\n")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def env(self, **extra: str) -> dict[str, str]:
        return {"HTTPS_PROXY": PROXY, "SSL_CERT_FILE": str(self.ca), **extra}

    def test_a_complete_environment_passes(self) -> None:
        self.assertEqual(gateway_problems(self.env(), GITLAB), [])
        self.assertEqual(
            gateway_problems(self.env(), GITLAB, expect=("gateway", 10255)), []
        )
        lower = {"https_proxy": PROXY, "SSL_CERT_FILE": str(self.ca)}
        self.assertEqual(gateway_problems(lower, GITLAB), [])
        unrelated = self.env(NO_PROXY="localhost,127.0.0.1,.internal")
        self.assertEqual(gateway_problems(unrelated, GITLAB), [])

    def test_each_problem_is_named(self) -> None:
        cases = {
            "HTTPS_PROXY is not set": {"SSL_CERT_FILE": str(self.ca)},
            "HTTPS_PROXY and https_proxy differ": self.env(
                https_proxy="http://other:1"
            ),
            "HTTPS_PROXY is not a proxy URL with a host and a port": self.env(
                HTTPS_PROXY="gateway"
            ),
            "no_proxy sends gitlab.example.test around the proxy": self.env(
                no_proxy="*"
            ),
            "NO_PROXY sends gitlab.example.test around the proxy": self.env(
                NO_PROXY="localhost,.example.test"
            ),
            "SSL_CERT_FILE is not set": {"HTTPS_PROXY": PROXY},
            "SSL_CERT_FILE does not exist": self.env(
                SSL_CERT_FILE=str(self.ca) + ".missing"
            ),
        }
        for want, environ in cases.items():
            with self.subTest(want):
                self.assertIn(want, gateway_problems(environ, GITLAB))
        # An empty lower-case https_proxy turns urllib's proxy off.
        self.assertIn(
            "HTTPS_PROXY is not set", gateway_problems(self.env(https_proxy=""), GITLAB)
        )
        # A NO_PROXY entry with the port, as urllib matches it.
        self.assertIn(
            "NO_PROXY sends gitlab.example.test:8443 around the proxy",
            gateway_problems(
                self.env(NO_PROXY="gitlab.example.test:8443"), GITLAB + ":8443"
            ),
        )
        self.ca.write_text("")
        self.assertIn(
            "SSL_CERT_FILE is not a non-empty file",
            gateway_problems(self.env(), GITLAB),
        )
        self.assertIn(
            "SSL_CERT_FILE is not a non-empty file",
            gateway_problems(self.env(SSL_CERT_FILE=self.tmp.name), GITLAB),
        )

    def test_expected_gateway_host_and_port(self) -> None:
        self.assertEqual(
            proxy_problem(PROXY, "P", ("gateway", 10256)),
            "P points at gateway:10255, not the khr gateway at gateway:10256",
        )
        self.assertIn(
            "not the khr gateway",
            proxy_problem("http://x:y@127.0.0.1:10255", "P", ("gateway", 10255)),
        )
        self.assertIsNone(proxy_problem(PROXY, "P", ("GATEWAY", 10255)))

    def test_messages_never_quote_the_credential(self) -> None:
        environ = self.env(https_proxy="http://x:other-secret@gateway:1")
        with self.assertRaises(GatewayError) as caught:
            require_gateway(environ, GITLAB, expect=("gateway", 10255))
        text = str(caught.exception)
        self.assertNotIn("secret", text)
        self.assertIn("HTTPS_PROXY and https_proxy differ", text)
        self.assertIn("Load the khr gateway environment", text)
        self.assertIsInstance(caught.exception, ReadOnlyError)

    def test_direct_gitlab_skips_the_guard(self) -> None:
        require_gateway({}, GITLAB, direct=True)
        with self.assertRaises(GatewayError):
            require_gateway({}, GITLAB, direct=False)


class IntakeGuardTests(unittest.TestCase):
    """intake.py poll, as run by hand: the config does not set directGitLab."""

    def setUp(self) -> None:
        self.env = Env()
        self.env.config_doc.pop("directGitLab")
        self.ca = self.env.dir / "ca.pem"
        self.ca.write_text("-----BEGIN CERTIFICATE-----\n")
        set_todos(self.env.routes, [todo(1, 11)])

    def tearDown(self) -> None:
        self.env.cleanup()

    def run_cli(self, environ: dict[str, str], *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, environ, clear=True):
            code = main(
                ["--config", str(self.env.write_config()), *argv],
                out=out,
                err=err,
                root=REPO,
                transport=self.env.fake,
            )
        return code, out.getvalue(), err.getvalue()

    def test_poll_without_the_gateway_env_refuses_and_reads_nothing(self) -> None:
        for argv in (("poll", "--dry-run"), ("poll", "--once"), ("poll",)):
            with self.subTest(argv):
                code, _, err = self.run_cli({"PATH": "/usr/bin"}, *argv)
                self.assertEqual(code, 2)
                self.assertIn("HTTPS_PROXY is not set", err)
                self.assertIn("SSL_CERT_FILE is not set", err)
                self.assertEqual(self.env.fake.requests, [])
                self.assertFalse(self.env.state_dir.exists())

    def test_poll_with_the_gateway_env_runs(self) -> None:
        environ = {"HTTPS_PROXY": PROXY, "SSL_CERT_FILE": str(self.ca)}
        code, out, err = self.run_cli(environ, "poll", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("1 would be injected", out)
        self.assertNotIn("intake-secret", err + out)

    def test_status_needs_no_gateway(self) -> None:
        code, _, err = self.run_cli({}, "status")
        self.assertNotIn("HTTPS_PROXY", err)
        self.assertNotEqual(code, 2, err)

    def test_direct_gitlab_must_be_a_boolean(self) -> None:
        self.env.config_doc["directGitLab"] = "yes"
        with self.assertRaises(ConfigError):
            load_config(self.env.write_config(), REPO)
        self.env.config_doc["directGitLab"] = True
        self.assertTrue(load_config(self.env.write_config(), REPO).direct_gitlab)
        self.env.config_doc.pop("directGitLab")
        self.assertFalse(load_config(self.env.write_config(), REPO).direct_gitlab)


if __name__ == "__main__":
    unittest.main()
