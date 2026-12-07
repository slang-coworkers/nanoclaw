"""Tests for eval_reset.py: a real git checkout and a real sqlite database in a temporary
NanoClaw root, no docker (running_containers finds none)."""

from __future__ import annotations

import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eval_reset
import eval_run as er

GID = "ag-eval-1"
FOLDER = "eval-slang-reviewer"


def write_file(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def git(cwd: str, *args: str) -> str:
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True).stdout


class ResetTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="eval-reset.")
        os.makedirs(os.path.join(self.root, "data"))
        con = sqlite3.connect(os.path.join(self.root, "data", "v2.db"))
        con.execute("create table agent_groups (id text, folder text)")
        con.executemany("insert into agent_groups values (?, ?)", [(GID, FOLDER), ("ag-prod", "slang-reviewer")])
        con.commit()
        con.close()
        self.group = os.path.join(self.root, "groups", FOLDER)
        self.claude = os.path.join(self.root, "data", "v2-sessions", GID, ".claude-shared")
        self.shared = os.path.join(self.root, "data", "shared")
        for seed in ("memory/index.md", "memory/system/definition.md", "CLAUDE.md"):
            write_file(os.path.join(self.group, seed), "seed")
        write_file(os.path.join(self.claude, "settings.json"), "{}")
        write_file(os.path.join(self.claude, "skills", "x", "SKILL.md"), "skill")
        self.slang = os.path.join(self.group, "slang")
        os.makedirs(self.slang)
        git(self.slang, "init", "-q", "-b", "master")
        git(self.slang, "config", "user.email", "t@example.com")
        git(self.slang, "config", "user.name", "t")
        write_file(os.path.join(self.slang, "CLAUDE.md"), "rules v1\n")
        git(self.slang, "add", ".")
        git(self.slang, "commit", "-q", "-m", "base")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_reset(self, *extra: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            rc = eval_reset.main(["--root", self.root, "--folder", FOLDER, *extra])
        return rc, out.getvalue()

    def dirty(self) -> None:
        for rel in ("memory/howto/probes.md", "eval/slang-pr-1-abc/r1/answer.json", "wt-slang-pr-1-abc-r1/a.c",
                    "conversations/2026-11-17.md", ".claude-trace/s.jsonl", "tasks/eval-review-slang-pr-1.md"):
            write_file(os.path.join(self.group, rel), "x")
        for rel in ("projects/-workspace-agent/s1.jsonl", "projects/-workspace-agent/s1/subagents/a.jsonl",
                    "projects/-workspace-agent/memory/MEMORY.md", "tasks/s1/1.json", "todos/s1.json",
                    "backups/.claude.json.backup.1"):
            write_file(os.path.join(self.claude, rel), "x")
        write_file(os.path.join(self.shared, "learnings", GID, "1.md"), "pr-1 asked for a test")
        git(self.slang, "branch", "wip/reap/wt-slang-pr-1-abc-r1")
        write_file(os.path.join(self.slang, "CLAUDE.md"), "rules at the merge base\n")
        write_file(os.path.join(self.slang, "reply.json"), "{}")

    def test_a_clean_group_lists_nothing(self):
        rc, out = self.run_reset()
        self.assertEqual((rc, out.strip()), (0, "clean"))

    def test_reset_moves_every_leftover_and_the_runner_then_finds_none(self):
        self.dirty()
        self.assertTrue(er.workspace_leftovers(self.group, GID, self.shared, self.claude))
        rc, out = self.run_reset()
        self.assertEqual(rc, 1)
        for want in ("groups/eval-slang-reviewer/memory/howto", "groups/eval-slang-reviewer/eval/slang-pr-1-abc",
                     "data/v2-sessions/ag-eval-1/.claude-shared/projects/-workspace-agent/s1.jsonl",
                     ".claude-shared/projects/-workspace-agent/memory", ".claude-shared/backups/.claude.json.backup.1",
                     "data/shared/learnings/ag-eval-1",
                     "checkout groups/eval-slang-reviewer/slang: 1 extra branch(es), 2 uncommitted change(s)"):
            self.assertIn(want, out)
        quarantine = os.path.join(self.root, "q")
        rc, out = self.run_reset("--reset", "--quarantine", quarantine)
        self.assertEqual(rc, 0, out)
        self.assertEqual(er.workspace_leftovers(self.group, GID, self.shared, self.claude), [])
        self.assertEqual(self.run_reset(), (0, "clean\n"))
        # Seeds and configuration stay; what moved is kept, and the branch is in a bundle.
        for kept in ("memory/index.md", "memory/system/definition.md", "CLAUDE.md"):
            self.assertTrue(os.path.isfile(os.path.join(self.group, kept)), kept)
        self.assertTrue(os.path.isfile(os.path.join(self.claude, "skills", "x", "SKILL.md")))
        self.assertTrue(os.path.isfile(os.path.join(quarantine, "groups", FOLDER, "memory", "howto", "probes.md")))
        moved_checkout = os.path.join(quarantine, "checkouts", "groups", FOLDER, "slang")
        self.assertIn("refs/heads/wip/reap/wt-slang-pr-1-abc-r1",
                      git(self.slang, "bundle", "list-heads", os.path.join(moved_checkout, "branches.bundle")))
        with open(os.path.join(moved_checkout, "tracked.patch")) as fh:
            self.assertIn("+rules at the merge base", fh.read())
        self.assertTrue(os.path.isfile(os.path.join(moved_checkout, "untracked", "reply.json")))
        with open(os.path.join(self.slang, "CLAUDE.md")) as fh:
            self.assertEqual(fh.read(), "rules v1\n")
        stamp = er.reset_stamp(self.group)
        self.assertEqual((stamp["quarantine"], stamp["moved"]), (quarantine, 13))

    def test_reset_moves_across_file_systems(self):
        # A rename across file systems fails with EXDEV; the reset still moves everything.
        import errno
        from unittest import mock
        self.dirty()
        real_rename = os.rename

        def cross_device(src, dst, *a, **k):
            if os.path.realpath(src).startswith(os.path.realpath(self.group)):
                raise OSError(errno.EXDEV, "Invalid cross-device link")
            return real_rename(src, dst, *a, **k)

        quarantine = os.path.join(self.root, "q")
        with mock.patch("os.rename", side_effect=cross_device):
            rc, out = self.run_reset("--reset", "--quarantine", quarantine)
        self.assertEqual(rc, 0, out)
        self.assertEqual(er.workspace_leftovers(self.group, GID, self.shared, self.claude), [])
        self.assertTrue(os.path.isfile(os.path.join(quarantine, "groups", FOLDER, "memory", "howto", "probes.md")))

    def test_reset_puts_a_moved_submodule_back(self):
        # A submodule left at another commit than HEAD records is a change the runner refuses.
        sub = os.path.join(self.root, "sub-origin")
        os.makedirs(sub)
        git(sub, "init", "-q", "-b", "master")
        git(sub, "config", "user.email", "t@example.com")
        git(sub, "config", "user.name", "t")
        for n in ("1", "2"):
            write_file(os.path.join(sub, "f"), n)
            git(sub, "add", ".")
            git(sub, "commit", "-q", "-m", n)
        git(self.slang, "-c", "protocol.file.allow=always", "submodule", "add", "-q", sub, "external/sub")
        git(self.slang, "commit", "-q", "-m", "add sub")
        git(os.path.join(self.slang, "external", "sub"), "checkout", "-q", "HEAD~1")
        self.assertTrue(er.checkout_changes(self.slang))
        rc, out = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(er.checkout_changes(self.slang), [])

    def test_refuses_a_group_that_is_not_an_eval_copy(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = eval_reset.main(["--root", self.root, "--folder", "slang-reviewer", "--reset"])
        self.assertEqual(rc, 2)
        self.assertIn("not an eval group", err.getvalue())


class MentionTest(unittest.TestCase):
    def test_shared_pages_naming_a_planned_pull_request(self):
        root = tempfile.mkdtemp(prefix="eval-mention.")
        self.addCleanup(shutil.rmtree, root, True)
        write_file(os.path.join(root, "learnings", "ag-prod", "1.md"), "On PR #13401 the reviewer asked for a test.")
        write_file(os.path.join(root, "learnings", "2.md"), "slang-10267-pr-11224 coverage gap")
        write_file(os.path.join(root, "wiki", "a.md"), "see https://github.com/shader-slang/slang/pull/13401")
        write_file(os.path.join(root, "wiki", "b.md"), "issue 99999 is unrelated; version 13401.5 is not a PR")

        def task(tid):
            return er.Task(id=tid, dir="", kind="review", instruction="", metadata={}, agent_timeout_sec=1,
                           verifier_timeout_sec=1)
        got = er.shared_mentions(root, [task("slang-pr-13401-abc1234"), task("slang-pr-11224-def"),
                                        task("slang-pr-5-x")])
        self.assertEqual(got, {"slang-pr-13401-abc1234": ["learnings/ag-prod/1.md", "wiki/a.md"],
                               "slang-pr-11224-def": ["learnings/2.md"]})


if __name__ == "__main__":
    unittest.main()
