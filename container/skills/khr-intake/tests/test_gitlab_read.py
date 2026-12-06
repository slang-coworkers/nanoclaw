from __future__ import annotations

import http.server
import threading
import unittest
from unittest import mock

import world
from fake_gitlab import FakeGitLab
from gitlab_read import (
    BudgetExceeded,
    GitLabError,
    ReadOnlyError,
    ReadOnlyGitLab,
    urllib_transport,
)


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(429)
        self.send_header("Retry-After", "42")
        self.end_headers()
        self.wfile.write(b'{"secret": "body"}')

    def log_message(self, *args) -> None:
        pass


class ReadOnlyClientTests(unittest.TestCase):
    def test_has_no_write_method(self) -> None:
        public = {n for n in dir(ReadOnlyGitLab) if not n.startswith("_")}
        self.assertEqual(public, {"get", "page", "paged", "set_budget"})

    def test_refuses_other_paths_and_hosts(self) -> None:
        gl = ReadOnlyGitLab(world.URL, transport=FakeGitLab({}))
        for path in ("/api/v3/x", "/api/v4/../x", "/oauth/token", "/api/v4/x?y=1"):
            with self.assertRaises(ReadOnlyError):
                gl.get(path)
        for bad in (
            "http://gl.example",
            "https://gl.example/sub",
            "https://u@gl.example",
        ):
            with self.assertRaises(ReadOnlyError):
                ReadOnlyGitLab(bad)

    def test_budget(self) -> None:
        fake = FakeGitLab({"/api/v4/user": {"id": 1}})
        gl = ReadOnlyGitLab(world.URL, transport=fake)
        gl.set_budget(2)
        gl.get("/api/v4/user")
        gl.get("/api/v4/user")
        with self.assertRaises(BudgetExceeded):
            gl.get("/api/v4/user")
        self.assertEqual(len(fake.requests), 2)

    def test_page_cap(self) -> None:
        fake = FakeGitLab({"/api/v4/x": list(range(10))}, page_size=2)
        gl = ReadOnlyGitLab(world.URL, transport=fake)
        self.assertEqual(list(gl.paged("/api/v4/x", max_pages=5)), list(range(10)))
        with self.assertRaises(GitLabError):
            list(gl.paged("/api/v4/x", max_pages=3))

    def test_urllib_transport_reports_status_and_retry_after_without_body(self) -> None:
        server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = {
                k: ""
                for k in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy")
            }
            with mock.patch.dict("os.environ", {**env, "NO_PROXY": "*"}):
                fetch = urllib_transport(5)
                with self.assertRaises(GitLabError) as cm:
                    fetch(f"http://127.0.0.1:{server.server_port}/api/v4/todos")
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual((cm.exception.status, cm.exception.retry_after), (429, 42))
        self.assertNotIn("secret", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
