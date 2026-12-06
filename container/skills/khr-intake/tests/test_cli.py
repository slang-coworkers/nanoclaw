from __future__ import annotations

import io
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path

import world  # noqa: F401  (sets sys.path)
from intake import (
    ConfigError,
    SendNotStarted,
    load_config,
    main,
    repo_root,
    socket_sender,
)
from world import Env, set_todos, todo

REPO = repo_root()


class ConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.cleanup()

    def load(self, root=REPO):
        return load_config(self.env.write_config(), root)

    def test_repo_root_found(self) -> None:
        self.assertIsNotNone(REPO)

    def test_refuses_paths_inside_the_checkout(self) -> None:
        self.env.config_doc["stateDir"] = str(REPO / "khr-state")
        with self.assertRaises(ConfigError):
            self.load()
        self.env.config_doc["stateDir"] = str(self.env.dir / "state")
        for group in (REPO / "container", REPO / "groups"):
            self.env.config_doc["groupDir"] = str(group)
            self.env.config_doc["jobsDir"] = str(group / "jobs")
            with self.assertRaises(ConfigError, msg=str(group)):
                self.load()
        # The install's own (gitignored) group folder is where agents read jobs.
        self.env.config_doc["groupDir"] = str(REPO / "groups" / "khr")
        self.env.config_doc["jobsDir"] = str(REPO / "groups" / "khr" / "jobs")
        self.assertEqual(self.load().jobs_parts, ("jobs",))

    def test_jobs_dir_must_be_under_the_anchor(self) -> None:
        group = self.env.dir / "group"
        for jobs in (
            self.env.dir / "jobs",
            group,
            group / ".." / "jobs",
            group / "incoming" / "jobs",  # the workflow reads <group>/jobs only
            group / "jobs" / "more",
        ):
            self.env.config_doc["jobsDir"] = str(jobs)
            with self.assertRaises(ConfigError, msg=str(jobs)):
                self.load()
        self.env.config_doc["jobsDir"] = str(group / "jobs")
        self.env.config_doc.pop("groupDir")
        with self.assertRaises(ConfigError):
            self.load()

    def test_refuses_config_file_inside_the_checkout(self) -> None:
        with tempfile.NamedTemporaryFile(
            "w", dir=REPO, suffix=".json", delete=True
        ) as fh:
            fh.write(json.dumps(self.env.config_doc))
            fh.flush()
            with self.assertRaises(ConfigError):
                load_config(Path(fh.name), REPO)

    def test_validation(self) -> None:
        for key, value in (
            ("activationAfter", "2026-11-20T00:00:00"),
            ("projects", []),
            ("projects", ["grp/proj"]),
            ("account", {"username": "@bot", "userId": 1}),
            ("gitlabUrl", "http://gl.example"),
            ("intervalSeconds", 1),
            ("allowAuthorIds", ["alice"]),
            ("surprise", 1),
        ):
            doc = dict(self.env.config_doc)
            self.env.config_doc[key] = value
            with self.assertRaises(ConfigError, msg=key):
                self.load(None)
            self.env.config_doc = doc
        self.env.config_doc.pop("allowAuthorIds")
        with self.assertRaises(ConfigError):
            self.load(None)
        self.env.config_doc["allowAnyAuthor"] = True
        self.assertIsNone(self.load(None).allow_author_ids)
        self.assertEqual(self.load(None).interval, 15)


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.cleanup()

    def run_cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        code = main(
            ["--config", str(self.env.write_config()), *argv],
            out=out,
            err=self.env.log_out,
            root=REPO,
            transport=self.env.fake,
        )
        return code, out.getvalue()

    def test_dry_run_command(self) -> None:
        set_todos(self.env.routes, [todo(1, 11)])
        code, out = self.run_cli("poll", "--dry-run")
        self.assertEqual(code, 0, self.env.log_out.getvalue())
        self.assertIn("1 would be injected", out)
        self.assertFalse(self.env.state_dir.exists())

    def test_poll_once_over_a_real_socket_then_status(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            sock_path = Path(tmp) / "cli.sock"
            self.env.config_doc["cliSocket"] = str(sock_path)
            lines: list[dict] = []
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(sock_path))
            server.listen(4)

            def serve() -> None:
                for _ in range(2):
                    conn, _ = server.accept()
                    with conn:
                        data = b""
                        while chunk := conn.recv(4096):
                            data += chunk
                        for x in data.decode().splitlines():
                            line = json.loads(x)
                            lines.append(line)
                            # The host routes the line into the session inbound.db.
                            self.env.host.accept(line["text"], line["to"])

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            set_todos(self.env.routes, [todo(1, 11), todo(2, 24)])
            code, _ = self.run_cli("poll", "--once")
            thread.join(5)
            server.close()
        self.assertEqual(code, 0, self.env.log_out.getvalue())
        self.assertEqual([x["to"]["threadId"] for x in lines], ["khr:p7:issue:5"] * 2)
        self.assertTrue(lines[0]["text"].startswith("/khr-implement job=p7-i5-n11"))
        code, out = self.run_cli("status")
        status = json.loads(out)
        # Injected n11 and n24; the gate fixtures between them on the thread
        # were found through the snapshot and rejected.
        self.assertEqual(status["counts"]["injected"], 2)
        self.assertIsNotNone(status["lastPoll"]["7"]["lastOk"])
        # Logs never carry note bodies.
        self.assertNotIn("add the new enum", self.env.log_out.getvalue())

    def test_missing_socket_sends_nothing(self) -> None:
        send = socket_sender(self.env.dir / "absent.sock")
        with self.assertRaises(SendNotStarted):
            send("x", {})

    def test_dismiss(self) -> None:
        it = self.env.intake()
        it.check_state()
        it.store.record(7, 11, "Issue", 5, "needs-operator", job_id="p7-i5-n11")
        it.store.close()
        code, _ = self.run_cli("dismiss", "--project-id", "7", "--note-id", "11")
        self.assertEqual(code, 0)
        code, out = self.run_cli("status")
        self.assertEqual(json.loads(out)["counts"], {"dismissed": 1})
        self.assertEqual(
            self.run_cli("dismiss", "--project-id", "7", "--note-id", "11")[0], 1
        )

    def test_config_refusal_exit_code(self) -> None:
        self.env.config_doc["stateDir"] = str(REPO / "khr-state")
        code, _ = self.run_cli("status")
        self.assertEqual(code, 2)
        self.assertIn("refused", self.env.log_out.getvalue())
        self.assertFalse((REPO / "khr-state").exists())


if __name__ == "__main__":
    unittest.main()
