"""shadow.py collect and run refuse to start without the gateway environment."""

from __future__ import annotations

import os
import unittest
from unittest import mock

import helpers
from helpers import World


class ShadowGatewayGuardTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.ca = self.w.root / "ca.pem"
        self.ca.write_text("-----BEGIN CERTIFICATE-----\n")

    def tearDown(self):
        self.w.close()

    def run_shadow(self, environ, *args):
        fake = helpers.FakeGitLab(self.w.routes)
        with mock.patch.dict(os.environ, environ, clear=True):
            code, _, err = self.w.run(*args, transport=fake, directGitLab=False)
        return code, err, fake

    def test_collect_and_run_refuse_without_the_gateway_env(self):
        for cmd in ("collect", "run"):
            with self.subTest(cmd):
                code, err, fake = self.run_shadow({"PATH": "/usr/bin"}, cmd)
                self.assertEqual(code, 2)
                self.assertIn("HTTPS_PROXY is not set", err)
                self.assertIn("SSL_CERT_FILE is not set", err)
                self.assertEqual(fake.requests, [])
                # Nothing started: no state database, no report.
                self.assertFalse((self.w.state / "shadow.sqlite3").exists())
                self.assertFalse((self.w.reports / "shadow-report.json").exists())

    def test_run_with_the_gateway_env_starts(self):
        environ = {
            "PATH": os.environ.get("PATH", "/usr/bin"),
            "HTTPS_PROXY": "http://x:intake-secret@gateway:10255",
            "SSL_CERT_FILE": str(self.ca),
        }
        code, err, _ = self.run_shadow(environ, "run", "--no-judge")
        self.assertEqual(code, 0, err)
        self.assertTrue((self.w.state / "shadow.sqlite3").exists())
        self.assertTrue((self.w.reports / "shadow-report.json").exists())
        self.assertNotIn("intake-secret", err)

    def test_local_commands_need_no_gateway(self):
        _, err, _ = self.run_shadow({"PATH": "/usr/bin"}, "status")
        self.assertNotIn("HTTPS_PROXY", err)


if __name__ == "__main__":
    unittest.main()
