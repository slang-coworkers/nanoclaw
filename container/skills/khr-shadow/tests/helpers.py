"""Shared test scaffolding: invented repositories, jobs and a fake GitLab. No real content."""

from __future__ import annotations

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

    def gitlab_diffs(self, head: str) -> list[dict]:
        out = []
        for path in git(self.seed, "diff", "--name-only", self.base, head).splitlines():
            text = git(self.seed, "diff", self.base, head, "--", path)
            hunks = text[text.index("@@") :] + "\n"
            out.append(
                {
                    "old_path": path,
                    "new_path": path,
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
    ) -> None:
        key = f"dep1:p{PID}:issue-note:{note}"
        lines = [f"khrbot job `j{note}` completed.", "", f"Summary {SENTINEL}", ""]
        if kind == "complete":
            lines.append("Draft merge requests:")
            if head is not None:
                mr = self.next_mr
                self.next_mr += 1
                lines.append(
                    f"- [docs](https://{HOST}/grp/docs/-/merge_requests/{mr}) — {action}"
                )
                enc = urllib.parse.quote("grp/docs", safe="")
                self.routes[f"/api/v4/projects/{enc}/merge_requests/{mr}"] = {
                    "project_id": 202,
                    "iid": mr,
                    "state": "opened",
                    "diff_refs": {"head_sha": head},
                }
                mrp = f"/api/v4/projects/202/merge_requests/{mr}"
                self.routes[mrp + "/commits"] = [{"id": head}]
                self.routes[mrp + "/versions"] = []
                self.routes[mrp + "/diffs"] = self.gitlab_diffs(head)
            else:
                lines.append("- None; Codex produced no committed repository changes.")
            lines += ["", "Tests:"] + [f"- `make check`: {t}" for t in tests]
        lines += ["", f"<!-- khrbot:{kind}:{key} -->"]
        self.add_note(mr_kind, iid, "\n".join(lines), SOURCE_USER, at)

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
        cfg = {
            "gitlabUrl": f"https://{HOST}",
            "projects": [PID],
            "sourceAccount": {"username": "source-bot", "userId": SOURCE_USER},
            "jobsDir": str(self.jobs),
            "repoCacheDir": str(self.cache),
            "stateDir": str(self.state),
            "reportDir": str(self.reports),
            "judge": {
                "command": [
                    sys.executable,
                    str(FAKE_JUDGE),
                    judge_mode,
                    "{out}",
                    str(self.counter),
                ],
                "timeoutSeconds": 20,
            },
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
        if key not in self.routes:
            key = parts.path
        if key not in self.routes:
            raise GitLabError(f"GET {parts.path} -> 404", status=404)
        body = self.routes[key]
        if not page or not isinstance(body, list):
            return body, {}
        chunk = body[(page - 1) * self.page_size : page * self.page_size]
        more = page * self.page_size < len(body)
        return chunk, {"x-next-page": str(page + 1) if more else ""}
