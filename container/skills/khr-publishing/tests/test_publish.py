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

import finish_job
import khrjob
import package_job
import publish
from khrjob import JobError
from publish import PublishError

IDENT = ("khrbotnv", "bot@example.invalid")
HUMAN = ("Human", "human@example.invalid")
ME = 99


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


def commit(repo: Path, path: str, text: str, who=IDENT, msg: str = "") -> str:
    (repo / path).write_text(text)
    sh(repo, "git", "add", "-A", who=who)
    sh(repo, "git", "commit", "-q", "-m", msg or f"edit {path}", who=who)
    return sh(repo, "git", "rev-parse", "HEAD")


#: The source bot's first line for the fixture's request (p7, issue 5, note 40).
HEADER = "khrbot job `p7-i5-note-40` completed."
#: The source bot's terminal marker for that request, as either bot posts it.
DONE = "<!-- khrbot:complete:khrbot-production:p7:issue-note:40 -->"


class FakeGitLab:
    def __init__(self, visibility: str = "private") -> None:
        self.visibility = visibility
        self.calls: list[tuple[str, str, dict | None]] = []
        self.mrs: list[dict] = []
        self.notes: list[dict] = []
        self.missing_notes: set[int] = set()

    def __call__(self, method: str, path: str, body: dict | None) -> object:
        self.calls.append((method, path, body))
        bare = path.split("?")[0]
        if method == "GET" and bare == "/projects/7":
            return {"id": 7, "visibility": self.visibility}
        if method == "GET" and bare == "/projects/7/issues/5":
            return {"iid": 5, "title": "Add the enum"}
        if method == "GET" and bare == "/projects/grp%2Fdocs":
            return {
                "id": 11,
                "visibility": self.visibility,
                "path_with_namespace": "grp/docs",
            }
        if method == "GET" and bare == "/user":
            return {"id": ME}
        if method == "GET" and bare == "/projects/11/merge_requests":
            return list(self.mrs) if "page=1" in path else []
        if method == "GET" and bare.endswith("/notes"):
            return list(self.notes) if "page=1" in path else []
        if method == "GET" and bare.rsplit("/", 2)[-2:-1] == ["notes"]:
            nid = int(bare.rsplit("/", 1)[1])  # the request's trigger note
            if nid not in self.missing_notes:
                return {"id": nid}
        if method == "POST" and bare == "/projects/11/merge_requests":
            mr = {
                "iid": 3 + len(self.mrs),
                "web_url": f"https://gl.invalid/grp/docs/-/merge_requests/{3 + len(self.mrs)}",
                "draft": True,
                "state": "opened",
                "author": {"id": ME},
                "source_project_id": 11,
                "source_branch": body["source_branch"],
                "target_branch": body["target_branch"],
            }
            self.mrs.append(mr)
            return mr
        if method == "POST" and bare.endswith("/notes"):
            self.notes.append({"body": body["body"], "author": {"id": ME}})
            return {"id": len(self.notes)}
        raise PublishError(f"GitLab {method} {bare} -> 404")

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
        self.request = {"project_id": 7, "kind": "issue", "iid": 5, "note_id": 40}
        self.topic = khrjob.topic_branch(self.request, khrjob.DEFAULT_DEPLOYMENT)
        sh(self.wt, "git", "checkout", "-q", "-b", self.topic)
        self.c1 = commit(self.wt, "spec.adoc", "v2\n")
        self.c2 = commit(self.wt, "spec.adoc", "v3\n")
        self.manifest = {
            "schema": 1,
            "gitlabUrl": "https://gl.invalid",
            "identity": {"name": IDENT[0], "email": IDENT[1]},
            "publishRoot": str(root / "publish"),
            "publishEnabled": True,
            "repositories": [
                {
                    "name": "docs",
                    "projectPath": "grp/docs",
                    "cloneUrl": f"file://{self.remote}",
                    "targetBranch": "newer-of-main-master",
                }
            ],
            "jobRepositories": {"7": ["docs"]},
        }
        self.write_manifest()
        self.note = HEADER + "\n\nAdd the enum\n"  # the request's job line

    def write_manifest(self) -> None:
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))

    def use_request(self, request: dict) -> None:
        """Package for ``request`` from now on: it has its own job branch name."""
        old = self.topic
        self.note = self.note.replace(
            khrjob.reply_header(self.request, "complete"),
            khrjob.reply_header(request, "complete"),
        )
        self.request = request
        self.topic = khrjob.topic_branch(request, khrjob.DEFAULT_DEPLOYMENT)
        sh(self.wt, "git", "branch", "-m", old, self.topic)

    def package(self, head: str | None = None, **over) -> tuple[Path, str]:
        head = head or sh(self.wt, "git", "rev-parse", "HEAD")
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
            json.dumps({**self.request, "command": "x"})
        )
        (result / "note.md").write_text(self.note)
        (result / "docs.bundle").unlink(missing_ok=True)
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

    def outcome(self) -> dict:
        return json.loads((self.root / "jobs/job-1/outcome.json").read_text())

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

    def log_path(self) -> Path:
        return Path(self.manifest["publishRoot"]) / "publish-log.jsonl"


def retar(pkg: Path, extra: dict[str, bytes] | None = None, order=None) -> str:
    with tarfile.open(pkg) as tar:
        members = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
    members.update(extra or {})
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name in order or members:
            info = tarfile.TarInfo(name)
            info.size = len(members[name])
            info.mtime = 12345
            tar.addfile(info, io.BytesIO(members[name]))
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
        self.assertEqual(req, {"iid": 5, "kind": "issue", "note_id": 40, "project_id": 7})

    def test_only_complete_outcomes_are_packaged(self) -> None:
        self.f.package()
        job = self.f.root / "jobs" / "job-1"
        out = json.loads((job / "outcome.json").read_text())
        out["status"] = "complete-with-incidents"
        (job / "outcome.json").write_text(json.dumps(out))
        with self.assertRaises(LookupError):
            package_job.package(job)


class PublishTest(unittest.TestCase):
    def setUp(self) -> None:
        self.f = Fixture()
        self.api = FakeGitLab()

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def run_(self, pkg: Path, sha: str, execute: bool = False) -> dict:
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=execute)
        return publish.run(args, self.api, str(self.f.root / "manifest.json"))

    def refused(self, pkg: Path, sha: str, needle: str, execute=False) -> None:
        with self.assertRaises(PublishError) as ctx:
            self.run_(pkg, sha, execute)
        self.assertIn(needle, str(ctx.exception))

    def plan_of(self, sha: str) -> dict:
        jobs = Path(self.f.manifest["publishRoot"]) / "jobs"
        return json.loads((jobs / sha[:16] / "plan.json").read_text())

    # --- dry run and the switches ---------------------------------------------

    def test_verify_and_plan_write_nothing(self) -> None:
        pkg, sha = self.f.package()
        result = self.run_(pkg, sha)
        self.assertEqual(result["status"], "verified")
        self.assertFalse(result["published"])
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.f.remote_topic(), "")
        p = self.plan_of(sha)
        self.assertEqual(p["pushes"][0]["head"], self.f.c2)
        self.assertIsNone(p["pushes"][0]["remoteTopic"])
        self.assertEqual(p["mergeRequests"][0]["title"], "Draft: khrbot: Add the enum")
        self.assertEqual(p["note"]["kind"], "issue")

    def test_execute_needs_the_manifest_switch(self) -> None:
        pkg, sha = self.f.package()
        for enabled in (False, None, "true", 1):
            self.f.manifest["publishEnabled"] = enabled
            self.f.write_manifest()
            result = self.run_(pkg, sha, execute=True)
            self.assertEqual(result["status"], "verified")
            self.assertIn("not enabled", result["reason"])
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.f.remote_topic(), "")

    def test_no_env_switch(self) -> None:
        source = (HERE.parent / "scripts" / "publish.py").read_text()
        self.assertNotIn("KHR_PUBLISH_ENABLED", source)

    # --- execution ---------------------------------------------------------------

    def test_execute_pushes_creates_draft_and_notes_once(self) -> None:
        pkg, sha = self.f.package()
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
        body = self.api.notes[0]["body"]
        self.assertIn("merge_requests/3", body)
        # The source bot's first line and trailing marker for this request.
        self.assertTrue(body.startswith(HEADER + "\n"))
        own, last = body.rstrip().rsplit("\n", 2)[1:]
        self.assertRegex(own, r"^<!-- khr-publish:[0-9a-f]{32} -->$")
        self.assertEqual(last, DONE)
        # The same package again repeats no write.
        self.assertTrue(self.run_(pkg, sha, execute=True)["repeat"])
        self.assertEqual(self.api.writes(), writes)
        # Another package for the same request: it is answered, nothing is written.
        c3 = commit(self.f.wt, "spec.adoc", "v4\n")
        pkg2, sha2 = self.f.package(head=c3)
        self.refused(pkg2, sha2, "already has a complete reply", execute=True)
        self.assertEqual(self.f.remote_topic(), self.f.c2)
        self.assertEqual(self.api.writes(), writes)

    def test_source_bots_reply_counts_as_the_answer(self) -> None:
        # The source bot answered the request before the cutover (same account,
        # same marker, any terminal kind): no second terminal reply, no write.
        for kind in ("complete", "failed", "rejected"):
            with self.subTest(kind=kind):
                self.api.notes = [
                    {
                        "body": f"khrbot job `p7-i5-note-40` ...\n\n"
                        f"<!-- khrbot:{kind}:khrbot-production:p7:issue-note:40 -->",
                        "author": {"id": ME},
                    }
                ]
                pkg, sha = self.f.package()
                self.refused(pkg, sha, f"already has a {kind} reply", execute=True)
                self.assertEqual(self.api.writes(), [])
                self.assertEqual(self.f.remote_topic(), "")
        # Not an answer: an ack, a partial reply, another request's marker, a
        # marker that is not the note's last text, or a note by another account.
        self.api.notes = []
        for body, author in (
            ("<!-- khrbot:ack:khrbot-production:p7:issue-note:40 -->", ME),
            ("<!-- khrbot:partial:khrbot-production:p7:issue-note:40 -->", ME),
            ("<!-- khrbot:complete:khrbot-production:p7:issue-note:41 -->", ME),
            (DONE + "\nquoted", ME),
            (DONE, ME + 1),
        ):
            self.api.notes.append({"body": body, "author": {"id": author}})
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha, execute=True)["status"], "published")

    def test_repack_is_the_same_publication(self) -> None:
        pkg, sha = self.f.package()
        self.run_(pkg, sha, execute=True)
        writes = self.api.writes()
        sha2 = retar(
            pkg, order=["request.json", "outcome.json", "note.md", "docs.bundle"]
        )
        self.assertNotEqual(sha, sha2)
        self.assertTrue(self.run_(pkg, sha2, execute=True)["repeat"])
        self.assertEqual(self.api.writes(), writes)

    def test_lost_journal_tail_never_reposts_the_note(self) -> None:
        pkg, sha = self.f.package()
        self.run_(pkg, sha, execute=True)
        lines = self.f.log_path().read_text().splitlines()
        # Crash after the note POST: no "done" and no note intent (the note's own
        # publication key identifies it), and a torn final line.
        kept = [
            line
            for line in lines
            if '"kind": "done"' not in line and '"kind": "note-intent"' not in line
        ]
        self.f.log_path().write_text("\n".join(kept) + '\n{"kind": "do')
        self.run_(pkg, sha, execute=True)
        self.assertEqual(len(self.api.notes), 1)
        self.assertEqual(len(self.api.mrs), 1)

    def test_lost_push_record_keeps_the_topic_owned(self) -> None:
        pkg, sha = self.f.package()
        self.run_(pkg, sha, execute=True)
        lines = self.f.log_path().read_text().splitlines()
        kept = [line for line in lines if '"kind": "push"' not in line]
        self.f.log_path().write_text("\n".join(kept) + "\n")
        c3 = commit(self.f.wt, "spec.adoc", "v4\n")
        pkg2, sha2 = self.f.package(head=c3)
        # The topic is still this publisher's: the fast-forward verifies.
        self.assertEqual(self.run_(pkg2, sha2, execute=False)["status"], "verified")

    def test_closed_mr_is_never_replaced(self) -> None:
        pkg, sha = self.f.package()
        self.run_(pkg, sha, execute=True)
        self.api.mrs[0]["state"] = "closed"
        c3 = commit(self.f.wt, "spec.adoc", "v4\n")
        pkg2, sha2 = self.f.package(head=c3)
        self.refused(pkg2, sha2, "never replaced", execute=True)
        self.assertEqual(self.f.remote_topic(), self.f.c2)  # refused before the push

    def test_foreign_mr_on_the_branch_refused_before_push(self) -> None:
        self.api.mrs.append(
            {
                "iid": 1,
                "state": "opened",
                "draft": True,
                "author": {"id": 5},
                "target_branch": "main",
            }
        )
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "is not this publisher's", execute=True)
        self.assertEqual(self.f.remote_topic(), "")

    def test_push_is_leased_against_the_verified_tip(self) -> None:
        pkg, sha = self.f.package()
        root = Path(self.f.manifest["publishRoot"])
        root.mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            verified, note = publish.verify(
                pkg, sha, self.f.manifest, Path(tmp), root, self.api
            )
            p = publish.plan(verified, note, Path(tmp))
            # Someone creates the topic at an ancestor after verification.
            sh(
                self.f.wt,
                "git",
                "push",
                "-q",
                "origin",
                f"{self.f.c1}:refs/heads/{self.f.topic}",
            )
            with self.assertRaises(PublishError) as ctx:
                publish.execute(p, root, self.api)
        self.assertIn("stale info", str(ctx.exception))
        self.assertEqual(self.f.remote_topic(), self.f.c1)

    def test_quick_actions_are_escaped(self) -> None:
        body = publish.safe_note("Done.\n/close\n  /label ~x\r\n /ready\nsee /tmp/x\n")
        for line in body.split("\n"):
            self.assertFalse(line.lstrip(" \u00a0").startswith("/"), line)
        self.assertIn("\\/close", body)
        self.assertIn("see /tmp/x", body)

    def test_quick_action_lines_are_refused_before_any_write(self) -> None:
        self.f.note = HEADER + "\n\nDone.\n/close\n"
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "disallowed markup", execute=True)
        self.assertEqual(self.api.calls, [])

    def test_package_text_cannot_forge_a_marker(self) -> None:
        body = publish.safe_note("Done.\n" + DONE + "\n")
        self.assertNotIn("<!--", body)
        for marker in ("<!-- khr-publish:deadbeef -->", DONE):
            with self.subTest(marker=marker):
                self.f.note = HEADER + "\n\nDone.\n" + marker + "\n"
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.notes, [])

    def test_first_line_must_be_this_requests_job_line(self) -> None:
        for first in (
            "khrbot job `p7-i5-note-41` completed.",
            "khrbot job `p7-i5-note-40` failed before completion:",
            "**Job status:** complete",
        ):
            with self.subTest(first=first):
                self.f.note = first + "\n\nAdd the enum.\n"
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "not the job line for this request")
        self.assertEqual(self.api.calls, [])

    def test_long_thread_refuses_before_any_write(self) -> None:
        self.api.notes = [{"body": "x", "author": {"id": 1}}] * 100
        real = self.api.__call__

        def full_pages(method, path, body):
            if method == "GET" and path.split("?")[0].endswith("/notes"):
                self.api.calls.append((method, path, body))
                return list(self.api.notes)
            return real(method, path, body)

        pkg, sha = self.f.package()
        with self.assertRaises(PublishError):
            args = argparse.Namespace(package=str(pkg), sha256=sha, execute=True)
            publish.run(args, full_pages, str(self.f.root / "manifest.json"))
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.f.remote_topic(), "")

    def test_extraction_leaves_no_bundle_copies(self) -> None:
        pkg, sha = self.f.package()
        for _ in range(3):
            self.run_(pkg, sha)
        root = Path(self.f.manifest["publishRoot"])
        self.assertEqual(list((root / "tmp").iterdir()), [])
        self.assertEqual(list(root.glob("jobs/**/*.bundle")), [])
        outcome = self.f.outcome()
        outcome["status"] = "rejected"
        sha2 = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        with self.assertRaises(PublishError):
            self.run_(pkg, sha2)
        self.assertEqual(list((root / "tmp").iterdir()), [])

    def test_newer_of_main_master_is_resolved(self) -> None:
        # master exists and descends from main: master wins, so main is refused.
        sh(self.f.wt, "git", "push", "-q", "origin", f"{self.f.c1}:refs/heads/master")
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not the newer of main and master")

    # --- refusals ------------------------------------------------------------------

    def test_sha_mismatch(self) -> None:
        pkg, _ = self.f.package()
        self.refused(pkg, "0" * 64, "SHA-256")

    def test_unknown_member(self) -> None:
        pkg, _ = self.f.package()
        sha = retar(pkg, {"../evil": b"x"})
        self.refused(pkg, sha, "unexpected package member")

    def test_too_many_members(self) -> None:
        pkg, _ = self.f.package()
        sha = retar(pkg, {f"x{i}.bundle": b"x" for i in range(40)})
        self.refused(pkg, sha, "too many members")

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
            pkg, hashlib.sha256(buf.getvalue()).hexdigest(), "not a plain file"
        )

    def test_status_must_be_complete(self) -> None:
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        outcome["status"] = "rejected"
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "not publishable")

    def test_public_project_refused(self) -> None:
        self.api.visibility = "internal"
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not a private project")

    def test_missing_note_target_refused(self) -> None:
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        outcome["changeSet"] = "p7:issue:6"
        sha = retar(
            pkg,
            {
                "outcome.json": json.dumps(outcome).encode(),
                "request.json": json.dumps(
                    {"project_id": 7, "kind": "issue", "iid": 6, "note_id": 40}
                ).encode(),
                "note.md": self.f.note.replace("p7-i5-note-40", "p7-i6-note-40").encode(),
            },
        )
        self.refused(pkg, sha, "404")

    def test_repository_outside_job_scope(self) -> None:
        self.f.manifest["jobRepositories"] = {"7": ["other"]}
        self.f.write_manifest()
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not in the manifest")

    def test_target_branch_follows_the_manifest(self) -> None:
        self.f.manifest["repositories"][0]["targetBranch"] = "release"
        self.f.write_manifest()
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "topic or target branch is not allowed")

    def test_clone_url_cannot_be_an_option(self) -> None:
        self.f.manifest["repositories"][0]["cloneUrl"] = "--upload-pack=touch /tmp/x"
        self.f.write_manifest()
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "file://")

    def test_wrong_topic_branch(self) -> None:
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        outcome["repositories"][0]["topicBranch"] = "main"
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "topic or target branch")

    def test_head_mismatch(self) -> None:
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        outcome["repositories"][0]["head"] = self.f.c1
        outcome["repositories"][0]["commits"] = outcome["repositories"][0]["commits"][
            1:
        ]
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "bundle must name exactly")

    def test_commit_list_mismatch(self) -> None:
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        outcome["repositories"][0]["commits"] = outcome["repositories"][0]["commits"][
            :1
        ]
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "commits differ")

    def test_foreign_identity(self) -> None:
        bad = commit(self.f.wt, "spec.adoc", "evil\n", HUMAN)
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "not by the configured identity")
        # The rejected bundle left nothing in the persistent cache.
        root = Path(self.f.manifest["publishRoot"])
        probe = subprocess.run(
            ["git", "-C", str(root / "cache" / "docs.git"), "cat-file", "-e", bad],
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(probe.returncode, 0)
        self.assertEqual(list((root / "tmp").iterdir()), [])

    def test_base_not_on_remote(self) -> None:
        # A fabricated base: the bot's own commit, never pushed.
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        outcome["repositories"][0]["base"] = self.f.c1
        outcome["repositories"][0]["commits"] = outcome["repositories"][0]["commits"][
            :1
        ]
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        self.refused(pkg, sha, "nor a head this publisher pushed")

    def test_unowned_remote_topic_refused(self) -> None:
        other = self.f.root / "other"
        sh(self.f.root, "git", "clone", "-q", str(self.f.remote), str(other))
        sh(other, "git", "checkout", "-q", "-b", self.f.topic)
        commit(other, "spec.adoc", "someone else\n")
        sh(other, "git", "push", "-q", "origin", self.f.topic)
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "was not pushed by this publisher")

    def test_missing_mr_note_target_refused(self) -> None:
        pkg, _ = self.f.package()
        req = {"project_id": 7, "kind": "mr", "iid": 42, "note_id": 40}
        req["discussion_id"] = "d1"
        note = self.f.note.replace("p7-i5-note-40", "p7-i42-mr-note-40")
        sha = retar(
            pkg, {"request.json": json.dumps(req).encode(), "note.md": note.encode()}
        )
        self.refused(pkg, sha, "404")

    def test_note_target_without_the_trigger_note_refused(self) -> None:
        self.api.missing_notes.add(40)
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "notes/40 -> 404")

    # --- writing (ASD-STE100) ---------------------------------------------------------

    def test_non_ste_note_is_refused_before_any_gitlab_call(self) -> None:
        self.f.note = (
            HEADER + "\n\n"
            "It is imperative that reviewers ensure the robust new VU is checked.\n"
        )
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "package text does not follow ASD-STE100", execute=True)
        with self.assertRaises(PublishError) as ctx:
            self.run_(pkg, sha, execute=True)
        msg = str(ctx.exception)
        self.assertIn("note.md line 3: unapproved word 'ensure': make sure", msg)
        self.assertIn("note.md line 3: unapproved word 'robust'", msg)
        self.assertEqual(self.api.calls, [])  # a local check: no network at all
        self.assertEqual(self.f.remote_topic(), "")
        self.assertEqual(self.api.notes, [])

    def test_long_sentence_in_note_is_refused(self) -> None:
        self.f.note = HEADER + "\n\n" + " ".join(["word"] * 26) + ".\n"
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "note.md line 3: sentence has 26 words, max 25")

    def test_non_ste_draft_title_is_refused(self) -> None:
        pkg, sha = self.f.package(draftTitle="Draft: Leverage the new VUID")
        self.refused(pkg, sha, "draftTitle line 1: unapproved word 'Leverage': use")
        self.assertEqual(self.api.calls, [])

    def test_missing_checker_refuses_the_package(self) -> None:
        pkg, sha = self.f.package()
        gone = (Path("/nonexistent/ste_check.py"),)
        # main() reports a JobError as {"status": "refused"}.
        with (
            mock.patch.object(khrjob, "STE_CHECKER_PATHS", gone),
            self.assertRaisesRegex(JobError, "STE writing checker .* is missing"),
        ):
            self.run_(pkg, sha, execute=True)
        self.assertEqual(self.api.calls, [])
        self.assertEqual(self.f.remote_topic(), "")

    # Codex round-1 and round-2 examples, in the packaged note.
    DISALLOWED = (
        "## We leverage the generator",
        "> We leverage the generator.",
        "> ```\n> code\n> ```\nWe leverage it.",
        "| Repo | Change |\n|---|---|\n| docs | We leverage it |",
        "<b>We leverage the generator.</b>",
        "<p>\nWe leverage the generator.\n</p>",
        "<!-- We leverage the generator. -->",
        "The macro will en<strong>sure</strong> it.",
        "The macro will **en**sure it.",
        "~~~\nWe leverage it.\n~~~",
        "The \\`ensure\\` macro.",
        "The &#96;ensure&#96; macro.",
        "    VkFlags robust;",
        "/label We leverage the generator.",
    )

    def test_markup_outside_the_template_is_refused(self) -> None:
        for text in self.DISALLOWED:
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.calls, [])
                self.assertEqual(self.api.notes, [])

    def test_lines_outside_the_template_grammar_are_refused(self) -> None:
        bad = {
            "no status line": "Add the enum.\n",
            "unknown label": HEADER + "\n\nAdd it.\n\n**Notes:**\n- x\n",
            "labels out of order": HEADER + "\n\n**Checks:**\n"
            "- `lint`: passed\n\n**Changes:**\n",
            "bad check item": HEADER + "\n\n**Checks:**\n- `lint`: great\n",
            "free text in a section": HEADER + "\n\n**Checks:**\nAll fine.\n",
            "dry-run header in a note": HEADER + " (dry run: nothing was published)\n",
        }
        for case, note in bad.items():
            with self.subTest(case=case):
                self.f.note = note
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "does not match the finish template")
        self.assertEqual(self.api.writes(), [])

    def test_the_posted_text_is_what_is_checked(self) -> None:
        real = publish.safe_note
        with mock.patch.object(
            publish, "safe_note", lambda t: real(t) + "\nWe leverage it.\n"
        ):
            pkg, sha = self.f.package()
            self.refused(pkg, sha, "unapproved word 'leverage'", execute=True)
        self.assertEqual(self.api.calls, [])

    def test_wrapped_sentence_in_note_is_refused(self) -> None:
        words = ["word"] * 30
        self.f.note = (
            HEADER + "\n\n"
            + " ".join(words[:10])
            + "\n"
            + " ".join(words[10:20])
            + "\n"
            + " ".join(words[20:])
            + ".\n"
        )
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "note.md lines 3-5: sentence has 30 words, max 25")

    def test_markup_in_the_title_is_refused(self) -> None:
        for title in (
            "<b>Leverage</b> the VUID",
            "<ensure> the VUID",
            "```ensure it",
            "Fix `vkFoo ```ensure``` vkBar`",
        ):
            with self.subTest(title=title):
                pkg, sha = self.f.package(draftTitle="Draft: " + title)
                self.refused(pkg, sha, "draftTitle line 1: disallowed markup")

    def test_double_backtick_code_is_exempt(self) -> None:
        self.f.note = (
            HEADER + "\n\nAdd the enum.\n\n"
            "The ``ensure ` prior to`` macro is unchanged.\n"
        )
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    def test_commit_subject_is_checked(self) -> None:
        c3 = commit(self.f.wt, "spec.adoc", "v4\n", msg="Leverage the new generator")
        pkg, sha = self.f.package(head=c3)
        self.refused(pkg, sha, f"docs: commit {c3[:12]} subject line 1")
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.f.remote_topic(), "")

    def test_commit_body_is_checked(self) -> None:
        c3 = commit(
            self.f.wt,
            "spec.adoc",
            "v4\n",
            msg="Add the enum\n\nThe generator will\nensure that the VUID is unique.",
        )
        pkg, sha = self.f.package(head=c3)
        self.refused(
            pkg,
            sha,
            f"docs: commit {c3[:12]} message lines 3-4: unapproved word 'ensure'",
        )
        self.assertEqual(self.api.writes(), [])

    def test_clean_commit_body_is_accepted(self) -> None:
        c3 = commit(
            self.f.wt,
            "spec.adoc",
            "v4\n",
            msg="Add the enum\n\nThe generator assigns the VUID.\n\n"
            "Signed-off-by: khrbotnv <bot@example.invalid>",
        )
        pkg, sha = self.f.package(head=c3)
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    def test_long_identifier_title_from_finish_is_accepted(self) -> None:
        """Regression: finish's title must pass the publisher's check unchanged."""
        ident = "`VK_EXT_an_extension_with_a_very_long_identifier_name`"
        summary = "Add " + ", ".join([ident] * 6) + " to the registry.\n"
        title = finish_job.draft_title(summary)
        self.assertLessEqual(len(title), 255)
        self.assertEqual(title.count("`") % 2, 0)  # no code span is cut open
        check = khrjob.load_ste_checker()
        self.assertEqual(
            khrjob.ste_title_findings(check, "t", title.removeprefix("Draft: ")), []
        )
        # The old cut, summary[:200], opened a code span and let prose words in.
        old = "Draft: " + summary.splitlines()[0][:200]
        self.assertEqual(old.count("`") % 2, 1)
        repos = [
            {
                "changed": True,
                "projectPath": "grp/docs",
                "topicBranch": self.f.topic,
                "commits": [{"sha": self.f.c1}, {"sha": self.f.c2}],
                "reportSummary": "The registry lists the extension.",
                "problems": [],
            }
        ]
        report = {"summary": summary, "assumptions": [], "blockedReason": None}
        self.f.note = finish_job.render_reply(
            self.f.request, report, repos, [], "complete", [], True
        )
        pkg, sha = self.f.package(draftTitle=title)
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")
        # The MR title is the issue title; the summary line is only checked.
        mr = self.plan_of(sha)["mergeRequests"][0]
        self.assertEqual(mr["title"], "Draft: khrbot: Add the enum")

    # Codex round-3 examples, in the packaged note.
    ROUND3 = (
        "- # We leverage the robust generator.",
        " \t- We leverage the generator.",
        "See https://example.invalid/\\`We leverage it.\\`",
        "The change will en{+sure+} it.",
        "The value is $`a+b`$ here.",
        "The value is $$a+b$$ here.",
        "See group/project#123+ for it.",
        "See https://gitlab.example/g/p/-/issues/123+ for it.",
    )

    def test_round3_markup_is_refused(self) -> None:
        for text in self.ROUND3:
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.calls, [])

    def test_check_results_with_underscores_publish(self) -> None:
        tests = [
            {"command": "vvl", "result": "infrastructure_error", "verified": False},
            {"command": "cts", "result": "not_run", "verified": True},
        ]
        repos = [
            {
                "changed": True,
                "projectPath": "grp/docs",
                "topicBranch": self.f.topic,
                "commits": [{"sha": self.f.c1}, {"sha": self.f.c2}],
                "reportSummary": "The registry lists the extension.",
                "problems": [],
            }
        ]
        report = {"summary": "Add the enum.", "assumptions": [], "blockedReason": None}
        self.f.note = finish_job.render_reply(
            self.f.request, report, repos, tests, "complete", [], True
        )
        self.assertIn("- `vvl`: infrastructure error (unverified)\n", self.f.note)
        self.assertIn("- `cts`: not run\n", self.f.note)
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")
        # The enum value itself is not part of the template.
        self.f.note = HEADER + "\n\n**Checks:**\n- `vvl`: not_run\n"
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "does not match the finish template")

    def test_title_backtick_runs_are_refused(self) -> None:
        pkg, sha = self.f.package(draftTitle="Draft: Add ``x `We leverage it`` ")
        self.refused(pkg, sha, "a run of two or more backticks")
        self.assertEqual(self.api.calls, [])

    def test_versions_count_as_one_word(self) -> None:
        self.f.note = (
            HEADER + "\n\n"
            "Use Vulkan 1.3.280 to run the validation tests on the target device "
            "with the default configuration and validation flags.\n"
        )
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    # Codex round-4 examples, in the packaged note.
    ROUND4 = (
        "The change will $en{su}re$ it.",
        "See #123++ for the issue.",
        "See GL-123+ for the issue.",
        "See %123 for the release.",
        "See https://gitlab.example/g/p/-/milestones/12 for it.",
        "This uses " + "`" * 81 + "the robust path" + "`" * 81 + ".",
    )

    def test_round4_markup_is_refused(self) -> None:
        for text in self.ROUND4:
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.calls, [])

    def test_normal_vulkan_note_is_verified(self) -> None:
        self.f.note = (
            HEADER + "\n\n"
            "Add `VUID-vkCmdDraw-None-02859` to `xml/vk.xml`. "
            "See group/project#123 and !45 for the review.\n\n"
            "The CTS runs on Vulkan 1.3.280 at 12.5% load. Ask @user for the log "
            "at https://ci.example.invalid/logs/42. The `C++` code is unchanged.\n\n"
            "**Assumptions:**\n- The extension number is reserved.\n"
            "- The value -1.0 is the minimum.\n"
            "- Ask @john_smith or read https://registry.khronos.org/vulkan/specs/.\n"
        )
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    def test_unicode_identity_trailer_is_accepted(self) -> None:
        c3 = commit(
            self.f.wt,
            "spec.adoc",
            "v4\n",
            msg="Add the enum\n\nThe generator assigns the VUID.\n\n"
            "Co-authored-by: Jos\u00e9 Silva <jose@example.com>",
        )
        pkg, sha = self.f.package(head=c3)
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    # Codex round-5 examples, in the packaged note.
    ROUND5 = (
        "See https://gitlab.example/g/p/-/issues/12+s.",
        "See https://gitlab.example/g/p/-/wikis/test for it.",
        (
            "Step\n: Run the focused CTS cases for the new extension on the CPU "
            "profile and then compare the results with the pinned baseline run."
        ),
    )

    def test_round5_markup_is_refused(self) -> None:
        for text in self.ROUND5:
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.calls, [])

    def test_decomposed_identity_trailer_is_accepted(self) -> None:
        c3 = commit(
            self.f.wt,
            "spec.adoc",
            "v4\n",
            msg="Add the enum\n\nThe generator assigns the VUID.\n\n"
            "Signed-off-by: Jose\u0301 Silva <jose@example.com>",
        )
        pkg, sha = self.f.package(head=c3)
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    # Codex round-6 examples, in the packaged note and in a commit.
    ROUND6 = (
        "See https://example.invalid/&ensure;.",
        "See xhttps://example.invalid/**robust**/.",
        "- Add the enum.\n  - Add the flag.",
    )

    def test_round6_markup_is_refused(self) -> None:
        for text in self.ROUND6:
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.calls, [])

    def test_commit_backticks_do_not_protect_references(self) -> None:
        c3 = commit(self.f.wt, "spec.adoc", "v4\n", msg="Add the enum\n\nSee `#123+`.")
        pkg, sha = self.f.package(head=c3)
        self.refused(pkg, sha, f"docs: commit {c3[:12]} line 3: a reference")
        self.assertEqual(self.api.writes(), [])

    def test_reference_at_line_start_is_verified(self) -> None:
        self.f.note = (
            HEADER + "\n\n#123 fixes the crash.\n\n"
            "Use the test log from KhronosGroup/Vulkan-Docs#123 to check the result "
            "on the target device with the default validation flags enabled.\n"
        )
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    # Codex round-7 examples, in the packaged note.
    ROUND7 = (
        "See https://example.invalid/`We leverage the robust generator`.",
        "See www.example.invalid/`We leverage it`.",
    )

    def test_round7_markup_is_refused(self) -> None:
        for text in self.ROUND7:
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "disallowed markup", execute=True)
                self.assertEqual(self.api.calls, [])

    def test_root_url_and_subgroup_mention_are_verified(self) -> None:
        self.f.note = (
            HEADER + "\n\nSee https://registry.khronos.org. "
            "Ask @khronos/vulkan_reviewers (https://registry.khronos.org) for review.\n"
        )
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    def test_round8_examples(self) -> None:
        for text in (
            "The @_robust_ path is used.",
            "The group/_robust_#123 path is used.",
        ):
            with self.subTest(text=text):
                self.api.calls.clear()
                self.f.note = (
                    HEADER + "\n\nAdd the enum.\n\n" + text + "\n"
                )
                pkg, sha = self.f.package()
                self.refused(pkg, sha, "the character '_'", execute=True)
                self.assertEqual(self.api.calls, [])
        self.f.note = (
            HEADER + "\n\nDone. G/P#1 is fixed. G/P#2 is fixed. "
            "G/P#3 is fixed. G/P#4 is fixed. G/P#5 is fixed. G/P#6 is fixed.\n"
        )
        pkg, sha = self.f.package()
        self.refused(pkg, sha, "paragraph has 7 sentences")
        self.f.note = (
            HEADER + "\n\nRun the focused CTS cases for the new "
            "extension on the CPU profile and then compare them. "
            "KhronosGroup/Vulkan-Docs#123 tracks the result.\n"
        )
        pkg, sha = self.f.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "verified")

    def test_posted_note_body_passes_the_checker(self) -> None:
        pkg, sha = self.f.package()
        self.run_(pkg, sha, execute=True)
        check = khrjob.load_ste_checker()
        self.assertEqual(check(self.api.notes[0]["body"]), [])

    def test_cli_has_no_manifest_override(self) -> None:
        with self.assertRaises(SystemExit):
            publish.main(
                ["run", "--package", "x", "--sha256", "0" * 64, "--manifest", "m"]
            )
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            rc = publish.main(["run", "--package", "x", "--sha256", "0" * 64])
        self.assertEqual(rc, 2)
        self.assertIn('"status": "refused"', out.getvalue())


# --- follow-ups that continue an existing MR of the change set ----------------------

EARLIER = {"project_id": 7, "kind": "issue", "iid": 5, "note_id": 30}
MR_URL = "https://gl.invalid/grp/docs/-/merge_requests/8"


class OwnedLab(FakeGitLab):
    """FakeGitLab plus the repository project by id, its MRs, protections and discussions."""

    def __init__(self) -> None:
        super().__init__()
        self.project = {
            "id": 11,
            "visibility": "private",
            "path_with_namespace": "grp/docs",
            "default_branch": "main",
        }
        self.owned: dict[int, dict] = {}
        self.protected: list[dict] = []

    def __call__(self, method: str, path: str, body: dict | None) -> object:
        bare = path.split("?")[0]
        if method == "GET" and bare == "/projects/11":
            return dict(self.project)
        if method == "GET" and bare == "/projects/11/protected_branches":
            return list(self.protected) if "page=1" in path else []
        if method == "GET" and bare.startswith("/projects/11/merge_requests/"):
            rest = bare.removeprefix("/projects/11/merge_requests/").split("/")
            mr = self.owned.get(int(rest[0]))
            if mr is not None and len(rest) == 1:
                return {**mr, "title": "Fix the enum"}
            if mr is not None and rest[1:] == ["discussions"]:
                return [{"id": "d1", "notes": [{"id": 40}]}] if "page=1" in path else []
            if mr is not None and rest[1:] == ["discussions", "d1"]:
                return {"id": "d1", "notes": list(self.notes)}
        return super().__call__(method, path, body)


class ContinueTest(unittest.TestCase):
    """A follow-up adds commits to the branch of an MR of its change set."""

    def setUp(self) -> None:
        self.f = Fixture()
        self.api = OwnedLab()
        self.root = Path(self.f.manifest["publishRoot"])
        self.root.mkdir(parents=True)
        # An earlier job of the same issue left MR !8 on its branch, at c1.
        self.branch = khrjob.topic_branch(EARLIER, khrjob.DEFAULT_DEPLOYMENT)
        sh(self.f.wt, "git", "push", "-q", "origin", f"{self.f.c1}:refs/heads/{self.branch}")
        self.api.owned[8] = {
            "iid": 8,
            "state": "opened",
            "draft": False,
            "author": {"id": ME},
            "source_project_id": 11,
            "target_project_id": 11,
            "source_branch": self.branch,
            "target_branch": "main",
            "sha": self.f.c1,
            "merge_when_pipeline_succeeds": False,
            "web_url": MR_URL,
        }

    def tearDown(self) -> None:
        self.f.tmp.cleanup()

    def record(self, thread: str = "p7:issue:5", iid: int = 8) -> None:
        publish.append_log(
            self.root,
            {
                "kind": "mr",
                "projectId": 11,
                "iid": iid,
                "sourceBranch": self.branch,
                "thread": thread,
            },
        )

    def handover(self, deployment: str = "khrbot-production") -> None:
        job = f"{deployment}:p7:issue-note:30"
        doc = {
            "schema": "khr-handover/1",
            "source": {
                "deploymentId": deployment,
                "stateSha256": "0" * 64,
                "exportedAt": "2030-01-01T00:00:00Z",
                "sourceSchema": "1",
            },
            "activationAfter": "2030-01-01T00:00:00+00:00",
            "account": {"username": "bot", "userId": ME},
            "requests": [
                {
                    "projectId": 7,
                    "noteableType": "Issue",
                    "noteableIid": 5,
                    "noteId": 30,
                    "jobId": job,
                    "state": "done",
                    "replyNoteId": None,
                    "topicBranch": None,
                    "mergeRequestIid": None,
                }
            ],
            "pendingReplies": [],
            "publications": [
                {
                    "jobId": job,
                    "projectId": 11,
                    "repository": "docs",
                    "topicBranch": self.branch,
                    "targetBranch": "main",
                    "committedSha": self.f.c1,
                    "pushed": True,
                    "mergeRequestIid": 8,
                    "status": "mr-open",
                }
            ],
            "replyMarkerPattern": publish.validate_manifest.REPLY_MARKER_PATTERN,
        }
        self.assertEqual(publish.validate_manifest.validate(doc), [])
        (self.root / publish.HANDOVER_NAME).write_text(json.dumps(doc))

    def package(self, **cont) -> tuple[Path, str]:
        pkg, _ = self.f.package()
        outcome = self.f.outcome()
        repo = outcome["repositories"][0]
        repo.update(base=self.f.c1, commits=[{"sha": self.f.c2, "subject": "x"}])
        repo["continues"] = {
            "mergeRequestIid": 8,
            "sourceBranch": self.branch,
            "head": self.f.c1,
            **cont,
        }
        sha = retar(pkg, {"outcome.json": json.dumps(outcome).encode()})
        return pkg, sha

    def run_(self, pkg: Path, sha: str, execute: bool = True) -> dict:
        args = argparse.Namespace(package=str(pkg), sha256=sha, execute=execute)
        return publish.run(args, self.api, str(self.f.root / "manifest.json"))

    def refused(self, needle: str, pkg_sha=None) -> None:
        pkg, sha = pkg_sha or self.package()
        with self.assertRaises(PublishError) as ctx:
            self.run_(pkg, sha)
        self.assertIn(needle, str(ctx.exception))
        self.assertEqual(self.api.writes(), [])
        self.assertEqual(self.remote(self.branch), self.f.c1)

    def remote(self, branch: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.f.remote), "rev-parse", "-q", "--verify", branch],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()

    def test_recorded_mr_of_the_issue_is_continued(self) -> None:
        self.record()
        pkg, sha = self.package()
        result = self.run_(pkg, sha)
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["mergeRequests"], [{"repository": "docs", "iid": 8, "webUrl": MR_URL}])
        # A fast-forward of the MR's own branch; no new branch, no MR created.
        self.assertEqual(self.remote(self.branch), self.f.c2)
        self.assertEqual(self.remote(self.f.topic), "")
        self.assertEqual(self.api.writes(), [("POST", "/projects/7/issues/5/notes")])
        self.assertIn(MR_URL, self.api.notes[0]["body"])

    def test_handover_publication_is_continued(self) -> None:
        self.handover()
        pkg, sha = self.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "published")
        self.assertEqual(self.remote(self.branch), self.f.c2)

    def test_retry_after_the_mr_merged_returns_the_recorded_result(self) -> None:
        self.record()
        pkg, sha = self.package()
        self.run_(pkg, sha)
        self.api.owned[8]["state"] = "merged"
        again = self.run_(pkg, sha)
        self.assertTrue(again["repeat"])
        self.assertEqual(again["status"], "published")

    def test_mr_request_continues_its_own_mr_without_a_record(self) -> None:
        req = {"project_id": 11, "kind": "mr", "iid": 8, "note_id": 40}
        self.f.manifest["jobRepositories"] = {"11": ["docs"]}
        self.f.write_manifest()
        self.f.use_request({**req, "discussion_id": "d1"})
        pkg, sha = self.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "published")
        self.assertEqual(self.remote(self.branch), self.f.c2)
        self.assertEqual(
            self.api.writes(),
            [("POST", "/projects/11/merge_requests/8/discussions/d1/notes")],
        )

    def mr_request_on_a_persons_mr(self) -> None:
        self.api.owned[8]["author"] = {"id": ME + 1}
        self.f.manifest["jobRepositories"] = {"11": ["docs"]}
        self.f.write_manifest()
        req = {"project_id": 11, "kind": "mr", "iid": 8, "note_id": 40}
        self.f.use_request({**req, "discussion_id": "d1"})

    def test_request_on_a_persons_mr_opens_a_new_draft_mr(self) -> None:
        self.mr_request_on_a_persons_mr()
        pkg, sha = self.f.package()
        result = self.run_(pkg, sha)
        self.assertEqual(result["status"], "published")
        # A new branch and Draft MR; the person's branch is untouched.
        self.assertEqual(self.remote(self.f.topic), self.f.c2)
        self.assertEqual(self.remote(self.branch), self.f.c1)
        self.assertEqual(
            self.api.writes(),
            [
                ("POST", "/projects/11/merge_requests"),
                ("POST", "/projects/11/merge_requests/8/discussions/d1/notes"),
            ],
        )
        created = [b for m, p, b in self.api.calls if m == "POST" and p.endswith("requests")]
        self.assertEqual(created[0]["title"], "Draft: khrbot: Fix the enum")
        self.assertRegex(self.f.topic, r"^codex/khrbot-khrbot-production-p11-i8-mr-note-40-")

    def sibling_of_the_tagged_mr(self, branch: str) -> tuple[Path, str]:
        """An MR request on owned !9; !8 shares its branch but is recorded for another thread."""
        if branch != self.branch:
            sh(self.f.wt, "git", "push", "-q", "origin", f"{self.f.c1}:refs/heads/{branch}")
            self.api.owned[8]["source_branch"] = branch
            self.branch = branch
        self.api.owned[9] = {**self.api.owned[8], "iid": 9, "target_branch": "dev"}
        self.record(thread="p7:issue:6")
        self.f.manifest["jobRepositories"] = {"11": ["docs"]}
        self.f.write_manifest()
        req = {"project_id": 11, "kind": "mr", "iid": 9, "note_id": 40}
        self.f.use_request({**req, "discussion_id": "d1"})
        return self.package()

    def test_sibling_on_the_tagged_mrs_source_bot_branch_is_continued(self) -> None:
        pkg, sha = self.sibling_of_the_tagged_mr(self.branch)
        self.assertEqual(self.run_(pkg, sha)["status"], "published")
        self.assertEqual(self.remote(self.branch), self.f.c2)

    def test_sibling_on_another_shared_branch_name_is_refused(self) -> None:
        # Only a source-bot branch names its request; any other shared name is not a link.
        pkg, sha = self.sibling_of_the_tagged_mr("feature/enum")
        self.refused("is not in the change set of this request", (pkg, sha))

    def record_mr9(self, thread: str) -> None:
        """Owned MR !9 of project 11, on a branch of its own, recorded for ``thread``."""
        other = khrjob.topic_branch({**EARLIER, "note_id": 31}, khrjob.DEFAULT_DEPLOYMENT)
        self.api.owned[9] = {**self.api.owned[8], "iid": 9, "source_branch": other}
        publish.append_log(
            self.root,
            {"kind": "mr", "projectId": 11, "iid": 9, "sourceBranch": other, "thread": thread},
        )

    def test_mr_request_continues_a_companion_of_the_issue_that_made_its_mr(self) -> None:
        # Issue 5 made !9 and, on another branch, !8: a request on !9 continues !8.
        self.record_mr9("p7:issue:5")
        self.record()
        self.f.manifest["jobRepositories"] = {"11": ["docs"]}
        self.f.write_manifest()
        self.f.use_request({"project_id": 11, "kind": "mr", "iid": 9, "note_id": 40, "discussion_id": "d1"})
        pkg, sha = self.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "published")
        self.assertEqual(self.remote(self.branch), self.f.c2)

    def test_issue_follow_up_continues_an_mr_made_on_a_member_mr(self) -> None:
        # Issue 5 made !9; a request on !9 made !8. Both are issue 5's change set.
        self.record_mr9("p7:issue:5")
        self.record(thread="p11:mr:9")
        pkg, sha = self.package()
        self.assertEqual(self.run_(pkg, sha)["status"], "published")
        self.assertEqual(self.remote(self.branch), self.f.c2)

    def test_mr_made_on_an_mr_of_another_change_set_is_refused(self) -> None:
        self.record_mr9("p7:issue:6")
        self.record(thread="p11:mr:9")
        self.refused("is not in the change set of this request")

    def test_new_mrs_of_two_projects_on_one_branch_are_kept_apart(self) -> None:
        mrs = [
            {"projectId": 11, "sourceBranch": self.branch},
            {"projectId": 12, "sourceBranch": self.branch},
        ]
        with mock.patch.object(
            publish, "_preflight_mr", side_effect=lambda api, mr, me, log: {"p": mr["projectId"]}
        ):
            reuse = publish.preflight_new_mrs(self.api, mrs, ME, [])
        self.assertEqual(
            reuse, {(11, self.branch): {"p": 11}, (12, self.branch): {"p": 12}}
        )

    def test_persons_mr_is_never_continued(self) -> None:
        self.mr_request_on_a_persons_mr()
        self.record(thread="p11:mr:8")  # even a forged record of it does not help
        self.refused("is not owned by the bot account")

    def test_unrecorded_mr_is_refused(self) -> None:
        self.refused("is not in the change set of this request")

    def test_mr_of_another_thread_is_refused(self) -> None:
        self.record(thread="p7:issue:6")
        self.refused("is not in the change set of this request")

    def test_closed_mr_is_refused(self) -> None:
        self.record()
        self.api.owned[8]["state"] = "closed"
        self.refused("only an open MR is continued")

    def test_mr_of_another_author_is_refused(self) -> None:
        self.record()
        self.api.owned[8]["author"] = {"id": ME + 1}
        self.refused("is not owned by the bot account")

    def test_mr_from_a_fork_is_refused(self) -> None:
        self.record()
        self.api.owned[8]["source_project_id"] = 12
        self.refused("comes from another project")

    def test_auto_merge_is_refused(self) -> None:
        self.record()
        self.api.owned[8]["merge_when_pipeline_succeeds"] = True
        self.refused("merge when its pipeline succeeds")

    def test_protected_branch_is_refused_by_wildcard(self) -> None:
        self.record()
        self.api.protected = [{"name": "release"}, {"name": "codex/*"}]
        self.refused("is a protected branch")

    def test_default_branch_is_refused(self) -> None:
        self.record()
        self.api.project["default_branch"] = self.branch
        self.refused("its source branch is never continued")

    def test_moved_branch_is_refused(self) -> None:
        self.record()
        other = self.f.root / "other"
        sh(self.f.root, "git", "clone", "-q", "-b", self.branch, str(self.f.remote), str(other))
        moved = commit(other, "spec.adoc", "a person's change\n", HUMAN)
        sh(other, "git", "push", "-q", "origin", self.branch)
        self.api.owned[8]["sha"] = moved
        pkg, sha = self.package()
        with self.assertRaisesRegex(PublishError, "moved since the job started"):
            self.run_(pkg, sha)
        self.assertEqual(self.api.writes(), [])

    def test_mr_head_behind_its_branch_is_refused(self) -> None:
        self.record()
        self.api.owned[8]["sha"] = self.f.base
        self.refused("is not at the MR head")

    def test_mr_that_moves_after_verification_is_refused(self) -> None:
        self.record()
        pkg, sha = self.package()
        self.assertEqual(self.run_(pkg, sha, execute=False)["status"], "verified")
        plan = json.loads((self.root / "jobs" / sha[:16] / "plan.json").read_text())
        self.api.owned[8]["sha"] = self.f.base  # the MR moved after the plan
        with self.assertRaisesRegex(PublishError, "moved since verification"):
            publish.execute(plan, self.root, self.api)
        self.assertEqual(self.api.writes(), [])

    def test_handover_for_another_deployment_is_refused(self) -> None:
        self.handover(deployment="other-dep")
        self.refused("is for another deployment")
