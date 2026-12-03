from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "khr-job-prep" / "scripts"))

import package_job
import publish
from publish import PublishError

IDENT = ("khrbotnv", "bot@example.invalid")
HUMAN = ("Human", "human@example.invalid")


def sh(cwd: Path, *args: str, who=HUMAN) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": who[0],
        "GIT_AUTHOR_EMAIL": who[1],
        "GIT_COMMITTER_NAME": who[0],
        "GIT_COMMITTER_EMAIL": who[1],
    }
    return subprocess.run(
        args, cwd=cwd, check=True, capture_output=True, text=True, env=env
    ).stdout.strip()


def commit(repo: Path, path: str, text: str, who=IDENT) -> str:
    (repo / path).write_text(text)
    sh(repo, "git", "add", "-A", who=who)
    sh(repo, "git", "commit", "-q", "-m", f"edit {path}", who=who)
    return sh(repo, "git", "rev-parse", "HEAD")


class FakeGitLab:
    def __init__(self, visibility: str = "private") -> None:
        self.visibility = visibility
        self.calls: list[tuple[str, str, dict | None]] = []
        self.mrs: list[dict] = []

    def __call__(self, method: str, path: str, body: dict | None) -> object:
        self.calls.append((method, path, body))
        if method == "GET" and path == "/projects/7":
            return {"id": 7, "visibility": self.visibility}
        if method == "GET" and path == "/projects/grp%2Fdocs":
            return {
                "id": 11,
                "visibility": self.visibility,
                "path_with_namespace": "grp/docs",
            }
        if method == "GET" and path == "/user":
            return {"id": 99}
        if method == "GET" and "/merge_requests?" in path:
            return [m for m in self.mrs if m["state"] == "opened"]
        if method == "POST" and path.endswith("/merge_requests"):
            mr = {
                "iid": 3,
                "web_url": "https://gl.invalid/grp/docs/-/merge_requests/3",
                "draft": True,
                "state": "opened",
                "author": {"id": 99},
            }
            self.mrs.append(mr)
            return mr
        if method == "POST" and path.endswith("/notes"):
            return {"id": 1}
        raise AssertionError(f"unexpected call {method} {path}")

    def writes(self) -> list[tuple[str, str]]:
        return [(m, p) for m, p, _ in self.calls if m != "GET"]


class Fixture:
    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.root = root
        src = root / "src"
        src.mkdir()
        sh(src, "git", "init", "-q", "-b", "main")
        self.base = commit(src, "spec.adoc", "v1\n", HUMAN)
        self.remote = root / "remote.git"
        sh(root, "git", "clone", "-q", "--bare", str(src), str(self.remote))
        self.wt = root / "wt"
        sh(root, "git", "clone", "-q", str(self.remote), str(self.wt))
        self.topic = "khr/job-1/docs"
        sh(self.wt, "git", "checkout", "-q", "-b", self.topic)
        self.c1 = commit(self.wt, "spec.adoc", "v2\n")
        self.c2 = commit(self.wt, "spec.adoc", "v3\n")
        self.manifest = {
            "schema": 1,
            "gitlabUrl": "https://gl.invalid",
            "identity": {"name": IDENT[0], "email": IDENT[1]},
            "publishRoot": str(root / "publish"),
            "repositories": [
                {
                    "name": "docs",
                    "projectPath": "grp/docs",
                    "cloneUrl": f"file://{self.remote}",
                    "targetBranch": "main",
                }
            ],
            "jobRepositories": {"7": ["docs"]},
        }
        (root / "manifest.json").write_text(json.dumps(self.manifest))

    def package(self, head: str | None = None, **over) -> tuple[Path, str]:
        head = head or self.c2
        job = self.root / "jobs" / "job-1"
        result = job / "result"
        result.mkdir(parents=True, exist_ok=True)
        log = sh(self.wt, "git", "log", "--format=%H", f"{self.base}..{head}").split()
        outcome = {
            "job": "job-1",
            "status": "complete",
            "changeSet": "p7:issue:5",
            "draftTitle": "Draft: Add the enum",
            "incidents": [],
            "repositories": [
                {
                    "name": "docs",
                    "projectPath": "grp/docs",
                    "path": str(self.wt),
                    "targetBranch": "main",
                    "base": self.base,
                    "head": head,
                    "topicBranch": self.topic,
                    "changed": True,
                    "commits": [{"sha": s, "subject": "x"} for s in log],
                    "problems": [],
                }
            ],
            **over,
        }
        (job / "outcome.json").write_text(json.dumps(outcome))
        (job / "request.json").write_text(
            json.dumps({"project_id": 7, "kind": "issue", "iid": 5, "command": "x"})
        )
        (result / "note.md").write_text("**Job status:** complete\n\nAdd the enum\n")
        sh(
            self.wt,
            "git",
            "bundle",
            "create",
            str(result / "docs.bundle"),
            self.topic,
            f"^{self.base}",
        )
        return package_job.package(job)

    def args(self, pkg: Path, sha: str, execute: bool = False) -> argparse.Namespace:
        return argparse.Namespace(
            package=str(pkg),
            sha256=sha,
            manifest=str(self.root / "manifest.json"),
            work=None,
            execute=execute,
        )

    def remote_topic(self) -> str:
        return subprocess.run(
            [
                "git",
                "-C",
                str(self.remote),
                "rev-parse",
                "--verify",
                "-q",
                f"refs/heads/{self.topic}",
            ],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()


def retar(
    pkg: Path, extra: dict[str, bytes] | None = None, drop: str | None = None
) -> str:
    with tarfile.open(pkg) as tar:
        members = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
    if drop:
        members.pop(drop)
    members.update(extra or {})
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    pkg.write_bytes(buf.getvalue())
    return hashlib.sha256(buf.getvalue()).hexdigest()


class PackageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.f = Fixture()

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def test_package_is_deterministic_and_minimal(self) -> None:
        pkg, sha = self.f.package()
        first = pkg.read_bytes()
        _, sha2 = self.f.package()
        self.assertEqual(sha, sha2)
        self.assertEqual(hashlib.sha256(first).hexdigest(), sha)
        with tarfile.open(pkg) as tar:
            self.assertEqual(
                tar.getnames(),
                ["docs.bundle", "note.md", "outcome.json", "request.json"],
            )
            req = json.loads(tar.extractfile("request.json").read())
        self.assertEqual(req, {"iid": 5, "kind": "issue", "project_id": 7})

    def test_only_complete_outcomes_are_packaged(self) -> None:
        self.f.package()
        job = self.f.root / "jobs" / "job-1"
        out = json.loads((job / "outcome.json").read_text())
        out["status"] = "complete-with-incidents"
        (job / "outcome.json").write_text(json.dumps(out))
        with self.assertRaises(LookupError):
            package_job.package(job)


class VerifyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.f = Fixture()
        self.api = FakeGitLab()

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def run_(self, pkg: Path, sha: str, execute: bool = False) -> dict:
        return publish.run(self.f.args(pkg, sha, execute), self.api)

    def refused(self, pkg: Path, sha: str, needle: str) -> None:
        with self.assertRaises(PublishError) as ctx:
            self.run_(pkg, sha)
        self.assertIn(needle, str(ctx.exception))

    def test_verify_and_plan_write_nothing(self) -> None:
        pkg, sha = self.f.package()
        result = self.run_(pkg, sha)
        self.assertEqual(result["status"], "verified")
        self.assertFalse(result["published"])
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.f.remote_topic(), "")
        work = Path(self.f.manifest["publishRoot"]) / "jobs" / sha[:16]
        p = json.loads((work / "plan.json").read_text())
        self.assertEqual(p["pushes"][0]["head"], self.f.c2)
        self.assertIsNone(p["pushes"][0]["remoteTopic"])
        self.assertEqual(p["mergeRequests"][0]["title"], "Draft: Add the enum")
        self.assertEqual(p["note"]["kind"], "issue")

    def test_execute_needs_the_operator_switch(self) -> None:
        pkg, sha = self.f.package()
        with mock.patch.dict(os.environ, {"KHR_PUBLISH_ENABLED": ""}):
            result = self.run_(pkg, sha, execute=True)
            self.assertEqual(result["status"], "verified")
            self.assertFalse(result["published"])
            self.assertIn("not enabled", result["reason"])
            # execute() itself is fail-closed too.
            with self.assertRaises(PublishError):
                publish.execute({"packageSha256": sha}, self.f.root, self.api)
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.f.remote_topic(), "")

    def test_execute_pushes_creates_draft_and_notes_once(self) -> None:
        pkg, sha = self.f.package()
        with mock.patch.dict(os.environ, {"KHR_PUBLISH_ENABLED": "1"}):
            result = self.run_(pkg, sha, execute=True)
            self.assertEqual(self.f.remote_topic(), self.f.c2)
            self.assertEqual(result["mergeRequests"][0]["iid"], 3)
            writes = self.api.writes()
            self.assertEqual(
                writes,
                [
                    ("POST", "/projects/11/merge_requests"),
                    ("POST", "/projects/7/issues/5/notes"),
                ],
            )
            note = next(b for _, p, b in self.api.calls if p.endswith("/notes"))["body"]
            self.assertIn("merge_requests/3", note)
            # A rerun of the same package repeats no write.
            self.run_(pkg, sha, execute=True)
            self.assertEqual(self.api.writes(), writes)
            # A follow-up fast-forward reuses the Draft MR and posts a new note.
            c3 = commit(self.f.wt, "spec.adoc", "v4\n")
            pkg2, sha2 = self.f.package(head=c3)
            self.run_(pkg2, sha2, execute=True)
        self.assertEqual(self.f.remote_topic(), c3)
        self.assertEqual(
            len([w for w in self.api.writes() if w[1].endswith("/merge_requests")]), 1
        )
        self.assertEqual(
            len([w for w in self.api.writes() if w[1].endswith("/notes")]), 2
        )

    def test_sha_mismatch(self) -> None:
        pkg, _ = self.f.package()
        self.refused(pkg, "0" * 64, "SHA-256")

    def test_unknown_member(self) -> None:
        pkg, _ = self.f.package()
        sha = retar(pkg, {"../evil": b"x"})
        self.refused(pkg, sha, "unexpected package member")

    def test_symlink_member(self) -> None:
        pkg, _ = self.f.package()
        with tarfile.open(pkg) as tar:
            members = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for name, data in members.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            link = tarfile.TarInfo("x.bundle")
            link.type = tarfile.SYMTYPE
            link.linkname = "/etc/passwd"
            tar.addfile(link)
        pkg.write_bytes(buf.getvalue())
        self.refused(
            pkg, hashlib.sha256(buf.getvalue()).hexdigest(), "not a regular file"
        )

    def test_status_must_be_complete(self) -> None:
        pkg, _ = self.f.package()
        outcome = json.loads((self.f.root / "jobs/job-1/outcome.json").read_text())
        outcome["status"] = "rejected"
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "not publishable")

    def test_public_project_refused(self) -> None:
        self.api.visibility = "internal"
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not a private project")

    def test_repository_outside_job_scope(self) -> None:
        self.f.manifest["jobRepositories"] = {"7": ["other"]}
        (self.f.root / "manifest.json").write_text(json.dumps(self.f.manifest))
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not in the manifest")

    def test_wrong_topic_branch(self) -> None:
        pkg, _ = self.f.package()
        outcome = json.loads((self.f.root / "jobs/job-1/outcome.json").read_text())
        outcome["repositories"][0]["topicBranch"] = "main"
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "topic or target branch")

    def test_head_mismatch(self) -> None:
        pkg, _ = self.f.package()
        outcome = json.loads((self.f.root / "jobs/job-1/outcome.json").read_text())
        outcome["repositories"][0]["head"] = self.f.c1
        outcome["repositories"][0]["commits"] = outcome["repositories"][0]["commits"][
            1:
        ]
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "bundle must name exactly")

    def test_commit_list_mismatch(self) -> None:
        pkg, _ = self.f.package()
        outcome = json.loads((self.f.root / "jobs/job-1/outcome.json").read_text())
        outcome["repositories"][0]["commits"] = outcome["repositories"][0]["commits"][
            :1
        ]
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "commits differ")

    def test_foreign_identity(self) -> None:
        commit(self.f.wt, "spec.adoc", "evil\n", HUMAN)
        head = sh(self.f.wt, "git", "rev-parse", "HEAD")
        pkg, sha = self.f.package(head=head)
        self.refused(pkg, sha, "not by the configured identity")

    def test_base_not_on_remote(self) -> None:
        # A fabricated base: the bot's own commit, never pushed.
        pkg, _ = self.f.package()
        outcome = json.loads((self.f.root / "jobs/job-1/outcome.json").read_text())
        outcome["repositories"][0]["base"] = self.f.c1
        outcome["repositories"][0]["commits"] = outcome["repositories"][0]["commits"][
            :1
        ]
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "is not on the remote target or topic")

    def test_non_fast_forward_refused(self) -> None:
        other = self.f.root / "other"
        sh(self.f.root, "git", "clone", "-q", str(self.f.remote), str(other))
        sh(other, "git", "checkout", "-q", "-b", self.f.topic)
        commit(other, "spec.adoc", "someone else\n")
        sh(other, "git", "push", "-q", "origin", self.f.topic)
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not a fast-forward")

    def test_mr_note_needs_owned_mr(self) -> None:
        pkg, _ = self.f.package()
        req = {"project_id": 7, "kind": "mr", "iid": 42}
        sha = retar(pkg, {"request.json": json.dumps(req).encode()})
        self.refused(pkg, sha, "not created by this publisher")

    def test_cli_reports_refusal(self) -> None:
        pkg, _ = self.f.package()
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            rc = publish.main(
                [
                    "run",
                    "--package",
                    str(pkg),
                    "--sha256",
                    "0" * 64,
                    "--manifest",
                    str(self.f.root / "manifest.json"),
                ]
            )
        self.assertEqual(rc, 2)
        self.assertIn('"status": "refused"', out.getvalue())


if __name__ == "__main__":
    unittest.main()
