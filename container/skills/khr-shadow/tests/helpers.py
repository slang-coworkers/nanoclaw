"""Shared test scaffolding: invented repositories, jobs and a fake GitLab. No real content."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

FAKE_JUDGE = HERE / "fixtures" / "fake_judge.py"
# The judge runs only with its own gateway proxy URL; an invented one for tests.
TEST_JUDGE_PROXY = "http://judge-proxy.invalid:9"
os.environ.setdefault("KHR_SHADOW_JUDGE_PROXY", TEST_JUDGE_PROXY)
HOST = "gitlab.example.org"
PID = 101
SOURCE_USER = 900
SENTINEL = "SENTINELBODYTEXT"

BASE_ADOC = """\
= Example chapter

The command vkCmdExampleDraw records a draw into the command buffer. The
pname:exampleCount member must: be greater than zero when the example feature
is enabled.

[[VUID-vkCmdExampleDraw-exampleCount-00001]]
Some other paragraph that stays the same.
"""
BASE_XML = """\
<registry>
  <command name="vkCmdExampleDraw"/>
</registry>
"""


def git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.org",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.org",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    ).stdout.strip()


def fake_codex(
    root: Path, mode: str, counter: Path | None = None, dump: Path | None = None
) -> Path:
    """An executable ``codex`` that runs the fake judge in ``mode`` (see fixtures)."""
    bin_dir = root / f"bin-{mode}" / ("dump" if dump else "plain")
    bin_dir.mkdir(parents=True, exist_ok=True)
    path = bin_dir / "codex"
    path.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_JUDGE}" codex {mode} '
        f'"{counter or "-"}" "{dump or "-"}" "$@"\n'
    )
    path.chmod(0o755)
    return path


FAKE_DOCKER = HERE / "fixtures" / "fake_docker.py"


def fake_docker(root: Path, mode: str) -> tuple[Path, Path]:
    """An executable ``docker`` (see fixtures) and the directory it records into."""
    record = root / f"docker-{mode}"
    record.mkdir(parents=True, exist_ok=True)
    path = record / "docker"
    path.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_DOCKER}" {mode} "{record}" "$@"\n'
    )
    path.chmod(0o755)
    return path, record


class World:
    """One temp tree: a bare cache repo, a jobs dir, state and report dirs."""

    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cache = self.root / "cache"
        self.jobs = self.root / "jobs"
        self.state = self.root / "state"
        self.reports = self.root / "reports"
        self.counter = self.root / "judge-calls"
        self.jobs.mkdir()
        work = self.root / "seed"
        work.mkdir()
        git(work, "init", "-q", "-b", "main")
        (work / "chapters").mkdir()
        (work / "chapters" / "example.adoc").write_text(BASE_ADOC)
        (work / "xml").mkdir()
        (work / "xml" / "registry.xml").write_text(BASE_XML)
        git(work, "add", "-A")
        git(work, "commit", "-q", "-m", "base")
        self.base = git(work, "rev-parse", "HEAD")
        self.cache.mkdir()
        subprocess.run(
            ["git", "clone", "-q", "--bare", str(work), str(self.cache / "docs")],
            check=True,
            capture_output=True,
        )
        self.seed = work
        self.routes: dict[str, Any] = {}
        self.notes: dict[tuple[str, int], list[dict]] = {}
        self.next_note = 50000
        self.next_mr = 7

    def close(self) -> None:
        self.tmp.cleanup()

    # --- change sets -----------------------------------------------------------

    def commit_variant(self, files: dict[str, str], branch: str) -> str:
        git(self.seed, "checkout", "-q", "-B", branch, self.base)
        for rel, text in files.items():
            (self.seed / rel).write_text(text)
        git(self.seed, "add", "-A")
        git(self.seed, "commit", "-q", "-m", f"variant {branch}")
        return git(self.seed, "rev-parse", "HEAD")

    def gitlab_diffs(self, head: str, base: str | None = None) -> list[dict]:
        base = base or self.base
        out = []
        for path in git(self.seed, "diff", "--name-only", base, head).splitlines():
            text = git(self.seed, "diff", base, head, "--", path)
            hunks = text[text.index("@@") :] + "\n"
            out.append(
                {
                    "old_path": path,
                    "new_path": path,
                    "a_mode": "100644",
                    "b_mode": "100644",
                    "diff": hunks,
                    "new_file": False,
                    "deleted_file": False,
                    "renamed_file": False,
                }
            )
        return out

    # --- our side --------------------------------------------------------------

    def our_job(
        self,
        note: int,
        iid: int = 5,
        kind: str = "issue",
        files: dict[str, str] | None = None,
        status: str | None = "complete",
        tests: tuple[str, ...] = ("passed",),
    ) -> Path:
        name = f"p{PID}-{'i' if kind == 'issue' else 'm'}{iid}-n{note}"
        job = self.jobs / name
        (job / "result").mkdir(parents=True)
        (job / "request.json").write_text(
            json.dumps(
                {
                    "project_id": PID,
                    "kind": kind,
                    "iid": iid,
                    "note_id": note,
                    "note_created_at": "2026-12-01T10:00:00Z",
                }
            )
        )
        if status is None:
            return job
        repos = []
        if files:
            head = self.commit_variant(files, f"ours-{note}")
            git(
                self.seed,
                "bundle",
                "create",
                str(job / "result" / "docs.bundle"),
                f"ours-{note}",
                f"^{self.base}",
            )
            repos.append(
                {
                    "name": "docs",
                    "projectPath": "grp/docs",
                    "base": self.base,
                    "head": head,
                    "changed": True,
                    "commits": [],
                    "problems": [],
                    "topicBranch": f"ours-{note}",
                    "targetBranch": "main",
                    "path": "/x",
                }
            )
        (job / "result" / "note.md").write_text(
            f"**Job status:** {status}\n\n{SENTINEL}\n"
        )
        (job / "outcome.json").write_text(
            json.dumps(
                {
                    "job": name,
                    "status": status,
                    "repositories": repos,
                    "tests": [{"result": r} for r in tests],
                    "incidents": [],
                }
            )
        )
        return job

    # --- source bot side -------------------------------------------------------

    def _thread(self, kind: str, iid: int) -> list[dict]:
        key = (kind, iid)
        if key not in self.notes:
            self.notes[key] = []
            seg = "issues" if kind == "issue" else "merge_requests"
            path = (
                f"/api/v4/projects/{PID}/{seg}/{iid}/notes?order_by=created_at&sort=asc"
            )
            self.routes[path] = self.notes[key]
        return self.notes[key]

    def add_note(self, kind: str, iid: int, body: str, author: int, at: str) -> int:
        self.next_note += 1
        self._thread(kind, iid).append(
            {
                "id": self.next_note,
                "body": body,
                "system": False,
                "author": {"id": author, "username": f"u{author}"},
                "created_at": at,
            }
        )
        return self.next_note

    def mr_routes(
        self,
        mr: int,
        key: str,
        head: str,
        base: str,
        versions: list[dict] | None = None,
        entries: list[dict] | None = None,
        compare_extra: dict | None = None,
    ) -> str:
        enc = urllib.parse.quote("grp/docs", safe="")
        digest = hashlib.sha256(key.encode()).hexdigest()[:12]
        self.routes[f"/api/v4/projects/{enc}/merge_requests/{mr}"] = {
            "project_id": 202,
            "iid": mr,
            "state": "opened",
            "author": {"id": SOURCE_USER},
            "source_branch": f"codex/khrbot-dep1-job-{digest}",
        }
        mrp = f"/api/v4/projects/202/merge_requests/{mr}"
        self.routes[mrp + "/versions"] = (
            versions
            if versions is not None
            else [
                {
                    "id": 1,
                    "created_at": "2026-12-01T10:30:00Z",
                    "head_commit_sha": head,
                    "base_commit_sha": base,
                }
            ]
        )
        compare = f"/api/v4/projects/202/repository/compare?from={base}&straight=true&to={head}"
        self.routes[compare] = {
            "diffs": entries if entries is not None else self.gitlab_diffs(head, base),
            **(compare_extra or {}),
        }
        return mrp

    def eric_reply(
        self,
        note: int,
        kind: str,
        iid: int = 5,
        mr_kind: str = "issue",
        head: str | None = None,
        tests: tuple[str, ...] = ("passed",),
        action: str = "created",
        at: str = "2026-12-01T11:00:00Z",
        base: str | None = None,
        summary: str = "",
        after: str = "",
        **route_args: Any,
    ) -> str:
        key = f"dep1:p{PID}:issue-note:{note}"
        lines = [
            f"khrbot job `j{note}` completed.",
            "",
            f"Summary {SENTINEL}",
            summary,
            "",
        ]
        lines.append("Draft merge requests:")
        if head is not None:
            mr = self.next_mr
            self.next_mr += 1
            lines.append(
                f"- [docs](https://{HOST}/grp/docs/-/merge_requests/{mr}) — {action}"
            )
            self.mr_routes(mr, key, head, base or self.base, **route_args)
        else:
            lines.append("- None; Codex produced no committed repository changes.")
        if after:  # model-written text the daemon places after the MR section
            lines += ["", after]
        lines += ["", "Tests:"] + [f"- `make check`: {t}" for t in tests]
        lines += ["", f"<!-- khrbot:{kind}:{key} -->"]
        self.add_note(mr_kind, iid, "\n".join(lines), SOURCE_USER, at)
        return key

    def ack(self, note: int, iid: int = 5) -> None:
        self.add_note(
            "issue",
            iid,
            f"accepted\n\n<!-- khrbot:ack:dep1:p{PID}:issue-note:{note} -->",
            SOURCE_USER,
            "2026-12-01T10:00:30Z",
        )

    # --- config & run ----------------------------------------------------------

    def config(self, judge_mode: str = "same", **extra: Any) -> Path:
        judge = {
            "codex": str(fake_codex(self.root, judge_mode, self.counter)),
            "timeoutSeconds": 20,
            **extra.pop("judge", {}),
        }
        cfg = {
            "gitlabUrl": f"https://{HOST}",
            "projects": [PID],
            "sourceAccount": {"username": "source-bot", "userId": SOURCE_USER},
            "jobsDir": str(self.jobs),
            "repoCacheDir": str(self.cache),
            "stateDir": str(self.state),
            "reportDir": str(self.reports),
            "judge": judge,
            **extra,
        }
        path = self.root / "config.json"
        path.write_text(json.dumps(cfg))
        return path

    def transport(self):
        return FakeGitLab(self.routes)

    def run(self, *args: str, judge_mode: str = "same", transport=None, **extra: Any):
        import shadow

        out, err = io.StringIO(), io.StringIO()
        code = shadow.main(
            ["--config", str(self.config(judge_mode, **extra)), *args],
            out=out,
            err=err,
            root=self.root / "checkout",
            transport=transport or self.transport(),
        )
        return code, out.getvalue(), err.getvalue()

    def report(self) -> dict:
        return json.loads((self.reports / "shadow-report.json").read_text())

    def judge_calls(self) -> int:
        return len(self.counter.read_text()) if self.counter.exists() else 0


class FakeGitLab:
    """Answers ``path?sorted-query`` (paging removed) from a dict; records every URL."""

    def __init__(self, routes: dict[str, Any], page_size: int = 2):
        self.routes, self.page_size, self.requests = routes, page_size, []

    def __call__(self, url: str):
        from khrread import GitLabError

        self.requests.append(url)
        parts = urllib.parse.urlsplit(url)
        assert parts.netloc == HOST, url
        query = dict(urllib.parse.parse_qsl(parts.query))
        page = int(query.pop("page", "0") or 0)
        query.pop("per_page", None)
        key = parts.path + (
            "?" + urllib.parse.urlencode(sorted(query.items())) if query else ""
        )
        if key not in self.routes and query.get("sort") == "desc":
            asc = (
                parts.path
                + "?"
                + urllib.parse.urlencode(sorted({**query, "sort": "asc"}.items()))
            )
            if asc in self.routes and isinstance(self.routes[asc], list):
                self.routes[key] = list(reversed(self.routes[asc]))
                body = self.routes.pop(key)
                return self._page(body, page)
        if key not in self.routes:
            key = parts.path
        if key not in self.routes:
            raise GitLabError(f"GET {parts.path} -> 404", status=404)
        return self._page(self.routes[key], page)

    def _page(self, body, page):
        if not page or not isinstance(body, list):
            return body, {}
        chunk = body[(page - 1) * self.page_size : page * self.page_size]
        more = page * self.page_size < len(body)
        return chunk, {"x-next-page": str(page + 1) if more else ""}
