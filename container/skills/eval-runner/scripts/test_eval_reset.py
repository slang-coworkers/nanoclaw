"""Tests for eval_reset.py: a real git checkout and a real sqlite database in a temporary
NanoClaw root. Docker is replaced by a fake that reports no running container, except in
the tests of running_containers itself."""

from __future__ import annotations

import datetime as dt
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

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
        con.execute("create table sessions (id text, agent_group_id text, thread_id text, status text)")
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

        patcher = mock.patch.object(eval_reset, "running_containers", return_value=[])
        self.containers = patcher.start()
        self.addCleanup(patcher.stop)
        stopper = mock.patch.object(eval_reset, "stop_containers")
        self.stop = stopper.start()
        self.addCleanup(stopper.stop)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_reset(self, *extra: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            rc = eval_reset.main(["--root", self.root, "--folder", FOLDER, *extra])
        return rc, out.getvalue()

    def dirty(self) -> None:
        for rel in ("memory/howto/probes.md", "eval/slang-pr-1-abc/r1/answer.json", "wt-slang-pr-1-abc-r1/a.c",
                    "conversations/2026-11-17.md", ".claude-trace/s.jsonl", "tasks/eval-review-slang-pr-1.md",
                    "runs/A-slang-pr-1-r1/final-review.md"):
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
                     "groups/eval-slang-reviewer/runs/A-slang-pr-1-r1",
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
        self.assertEqual((stamp["quarantine"], stamp["moved"]), (quarantine, 14))

    def test_a_fix_trial_group_keeps_only_its_seed(self):
        # The eval-base-only overlay marks a group whose trials clone their own repository,
        # so the group checkout, logs, notes and trace folders of earlier trials all move.
        for rel in (".overlay-eval-base-only", ".overlay-eval-sandbox", "container.json", ".fmt-bin/prettier"):
            write_file(os.path.join(self.group, rel), "seed")
        for rel in ("logs-13278-build.log", "pr-body-13278.md", ".opencode-trace/s.jsonl", "plugins/check.sh",
                    "scratch-12093/notes.md", "eval/slang-1/r1/answer.json", "memory/howto/probes.md"):
            write_file(os.path.join(self.group, rel), "x")
        rc, out = self.run_reset()
        self.assertEqual(rc, 1)
        listed = {line.split()[1] for line in out.splitlines() if line.startswith("leftover: groups/")}
        self.assertEqual(listed, {f"groups/{FOLDER}/{rel}" for rel in (
            ".opencode-trace", "eval", "logs-13278-build.log", "memory/howto/probes.md", "plugins", "pr-body-13278.md",
            "scratch-12093", "slang")})
        quarantine = os.path.join(self.root, "q")
        rc, out = self.run_reset("--reset", "--quarantine", quarantine)
        self.assertEqual(rc, 0, out)
        self.assertEqual(er.workspace_leftovers(self.group, GID, self.shared, self.claude), [])
        self.assertEqual(sorted(os.listdir(self.group)), sorted([
            ".eval-reset.json", ".fmt-bin", ".overlay-eval-base-only", ".overlay-eval-sandbox", "CLAUDE.md",
            "container.json", "memory"]))
        self.assertTrue(os.path.isfile(os.path.join(quarantine, "groups", FOLDER, "slang", "CLAUDE.md")))

    def test_reset_deletes_the_branch_of_a_trial_worktree_it_moved(self):
        # A trial leaves its branch checked out in wt-*; the reset moves that folder first,
        # so git still records the worktree until it is pruned.
        git(self.slang, "worktree", "add", "-q", "-b", "eval/job-1/slang-pr-1-r1",
            os.path.join(self.group, "wt-slang-pr-1-r1"))
        rc, out = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(git(self.slang, "branch", "--format=%(refname:short)").split(), ["master"])
        self.assertEqual(er.workspace_leftovers(self.group, GID, self.shared, self.claude), [])

    def test_reset_deletes_the_branch_of_a_locked_trial_worktree(self):
        # A lock left on a trial worktree keeps its record through `git worktree prune`.
        git(self.slang, "worktree", "add", "-q", "--lock", "-b", "eval/job-1/slang-pr-1-r1",
            os.path.join(self.group, "wt-slang-pr-1-r1"))
        rc, out = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(git(self.slang, "branch", "--format=%(refname:short)").split(), ["master"])
        self.assertEqual(git(self.slang, "worktree", "list", "--porcelain").count("worktree "), 1)

    def test_reset_deletes_build_trees_and_moves_the_rest(self):
        # A trial's Slang build is output its commits can make again, so it is not kept.
        wt = os.path.join(self.group, "wt-slang-pr-1-r1")
        write_file(os.path.join(wt, "a.c"), "x")
        write_file(os.path.join(wt, "build", "CMakeCache.txt"), "cache")
        write_file(os.path.join(wt, "build", "Debug", "lib", "libslang.so"), "x")
        write_file(os.path.join(wt, "external", "dep", "build", "CMakeCache.txt"), "cache")
        quarantine = os.path.join(self.root, "q")
        rc, out = self.run_reset("--reset", "--quarantine", quarantine)
        self.assertEqual(rc, 0, out)
        moved = os.path.join(quarantine, "groups", FOLDER, "wt-slang-pr-1-r1")
        self.assertTrue(os.path.isfile(os.path.join(moved, "a.c")))
        self.assertFalse(os.path.exists(os.path.join(moved, "build")))
        self.assertFalse(os.path.exists(os.path.join(moved, "external", "dep", "build")))
        self.assertFalse(os.path.exists(wt))
        self.assertEqual(er.reset_stamp(self.group)["build_trees_dropped"], 2)

    def test_reset_fails_when_a_branch_cannot_be_deleted(self):
        # A worktree outside the group folder is not moved, so its branch stays checked out.
        outside = tempfile.mkdtemp(prefix="wt-outside.")
        self.addCleanup(shutil.rmtree, outside, True)
        git(self.slang, "worktree", "add", "-q", "-b", "eval/job-1/slang-pr-2-r1", os.path.join(outside, "w"))
        with self.assertRaisesRegex(RuntimeError, "eval/job-1/slang-pr-2-r1"):
            self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertFalse(os.path.exists(os.path.join(self.group, er.RESET_STAMP)))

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

    def test_reset_drops_index_lines_of_the_notes_it_moved(self):
        self.dirty()
        index = os.path.join(self.group, "memory", "index.md")
        write_file(index, "# Memory Index\n\n## Map\n\n"
                          "- [Memory system definition](system/definition.md) - how this memory works\n"
                          "- [Probes](howto/probes.md) - the 4,000-char cap and how to probe a base build\n")
        quarantine = os.path.join(self.root, "q")
        rc, out = self.run_reset("--reset", "--quarantine", quarantine)
        self.assertEqual(rc, 0, out)
        self.assertIn("dropped 1 line(s)", out)
        with open(index, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("(system/definition.md)", text)
        self.assertNotIn("howto/probes.md", text)
        with open(os.path.join(quarantine, "memory-index", "index.md"), encoding="utf-8") as fh:
            self.assertIn("howto/probes.md", fh.read())
        self.assertEqual(er.reset_stamp(self.group)["index_lines_dropped"], 1)
        self.assertEqual(er.workspace_leftovers(self.group, GID, self.shared, self.claude), [])

    def test_an_index_line_naming_a_missing_note_is_a_leftover(self):
        write_file(os.path.join(self.group, "memory", "index.md"), "- [Gone](howto/gone.md) - the answer key\n")
        self.assertIn("memory/index.md: 1 line(s) list a note that is gone",
                      er.workspace_leftovers(self.group, GID, self.shared, self.claude)[0])
        rc, out = self.run_reset()
        self.assertEqual(rc, 1)
        self.assertIn("memory/index.md lists a missing note: - [Gone](howto/gone.md)", out)

    def session(self, sid, thread="system:tasks:eval-review-slang-rev-1-r1", status="active", group=GID,
                acks=(), pending=(), tool=None, quiet_sec=3600):
        """A session row and its mailbox as the host keeps them, and the container label
        record running_containers returns for it."""
        con = sqlite3.connect(os.path.join(self.root, "data", "v2.db"))
        con.execute("insert into sessions values (?, ?, ?, ?)", (sid, group, thread, status))
        con.commit()
        con.close()
        sdir = os.path.join(self.root, "data", "v2-sessions", group, sid)
        os.makedirs(sdir)
        inb = sqlite3.connect(os.path.join(sdir, "inbound.db"))
        inb.execute("create table messages_in (id text, status text, process_after text, trigger integer)")
        inb.executemany("insert into messages_in values (?, 'pending', ?, 1)", pending)
        inb.commit()
        inb.close()
        out = sqlite3.connect(os.path.join(sdir, "outbound.db"))
        out.execute("create table processing_ack (message_id text, status text, status_changed text)")
        out.executemany("insert into processing_ack values (?, ?, '2026-12-08 06:12:07')", acks)
        out.execute("create table container_state (id integer, current_tool text)")
        out.execute("insert into container_state values (1, ?)", (tool,))
        out.commit()
        out.close()
        if quiet_sec is not None:
            write_file(os.path.join(sdir, ".heartbeat"), "")
            t = time.time() - quiet_sec
            os.utime(os.path.join(sdir, ".heartbeat"), (t, t))
        return {"name": f"ncl-41b9e3fd-{sid}", "group": group, "session": sid}

    def at(self, minutes):
        """An ISO time `minutes` from now, as the host writes process_after."""
        t = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=minutes)
        return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    def trial(self, sid="sess-1-trial", **kw):
        """The container of a finished trial: its one-shot task acknowledged as completed."""
        kw.setdefault("acks", [("eval-review-slang-rev-1-r1", "completed")])
        return self.session(sid, **kw)

    def gc(self, next_fire_min=40, **kw):
        """The worktree-gc session's container between two hourly fires."""
        return self.session("sess-1-gc", thread="system:tasks:worktree-gc-2b29",
                            pending=[("task-next", self.at(next_fire_min))],
                            acks=[("task-prev", "script-skip:gated")], **kw)

    def refused(self, live, why):
        """Run --reset with `live` running: it must refuse with `why`, stop nothing and move nothing."""
        if not os.path.isfile(os.path.join(self.group, "memory", "howto", "probes.md")):
            self.dirty()
        self.containers.return_value = live
        err = io.StringIO()
        with redirect_stderr(err):
            rc, _ = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 2)
        self.assertIn("may have a container at work", err.getvalue())
        self.assertIn(why, err.getvalue())
        self.stop.assert_not_called()
        self.assertTrue(os.path.isfile(os.path.join(self.group, "memory", "howto", "probes.md")))

    def test_reset_stops_the_idle_trial_and_gc_containers_then_moves(self):
        self.dirty()
        live = [self.trial(), self.gc()]
        self.containers.side_effect = [live, []]
        rc, out = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 0, out)
        self.stop.assert_called_once_with(["ncl-41b9e3fd-sess-1-trial", "ncl-41b9e3fd-sess-1-gc"])
        self.assertIn("stopped idle container ncl-41b9e3fd-sess-1-gc", out)
        self.assertFalse(os.path.exists(os.path.join(self.group, "memory", "howto", "probes.md")))
        self.assertEqual(er.reset_stamp(self.group)["stopped"], [c["name"] for c in live])

    def test_reset_refuses_while_a_turn_is_in_flight(self):
        # A trial blocked in wait-run.sh writes no heartbeat for minutes, but holds its claim.
        self.refused([self.trial(acks=[("eval-review-slang-rev-1-r1", "processing")])], "a turn is in flight")

    def test_reset_refuses_while_a_tool_runs(self):
        self.refused([self.trial(tool="Bash")], "tool Bash is running")

    def test_reset_refuses_a_container_active_within_the_idle_window(self):
        self.refused([self.trial(quiet_sec=60)], "heartbeat is 60s old")

    def test_reset_refuses_a_container_without_a_heartbeat(self):
        self.refused([self.trial(quiet_sec=None)], "no heartbeat")

    def test_reset_refuses_when_the_gc_fires_within_the_margin(self):
        self.refused([self.trial(), self.gc(next_fire_min=2)], "message task-next is due at")

    def test_reset_refuses_a_message_waiting_to_run(self):
        self.refused([self.trial(pending=[("m-1", None)], acks=[])], "message m-1 is due now")

    def test_reset_refuses_a_bounced_message_the_host_will_redrive(self):
        self.refused([self.trial(pending=[("m-1", None)], acks=[("m-1", "bounced-transient")])], "m-1 is due now")

    def test_reset_refuses_a_session_that_is_not_a_task_of_the_group(self):
        self.refused([self.session("sess-chat", thread="thread-42")], "not a task session")
        self.refused([dict(self.trial("sess-2"), group="ag-prod")], "not ag-eval-1")
        self.refused([{"name": "x", "group": GID, "session": "sess-unknown"}], "not in data/v2.db")

    def test_reset_refuses_while_a_detached_run_has_no_exit_status(self):
        write_file(os.path.join(self.group, "eval", "slang-rev-1", "r1", "reviewer-a", "pid"), "42\n")
        self.refused([self.trial()], "detached run eval/slang-rev-1/r1/reviewer-a has no exit-status")

    def test_reset_refuses_when_a_container_starts_during_the_stop(self):
        self.dirty()
        live = [self.trial()]
        self.containers.side_effect = [live, [self.gc()]]
        err = io.StringIO()
        with redirect_stderr(err):
            rc, _ = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 2)
        self.assertIn("still running after the stop: ncl-41b9e3fd-sess-1-gc", err.getvalue())
        self.assertTrue(os.path.isfile(os.path.join(self.group, "memory", "howto", "probes.md")))

    def test_a_dry_run_lists_what_reset_would_stop_and_what_blocks_it(self):
        self.containers.return_value = [self.trial(), self.gc(next_fire_min=2)]
        _rc, out = self.run_reset()
        self.assertIn("container ncl-41b9e3fd-sess-1-trial: idle, --reset stops it", out)
        self.assertIn("container ncl-41b9e3fd-sess-1-gc: busy, --reset refuses: message task-next is due", out)
        self.stop.assert_not_called()

    def test_reset_refuses_when_docker_cannot_be_asked(self):
        self.dirty()
        self.containers.side_effect = RuntimeError("docker ps failed: permission denied")
        err = io.StringIO()
        with redirect_stderr(err):
            rc, _ = self.run_reset("--reset", "--quarantine", os.path.join(self.root, "q"))
        self.assertEqual(rc, 2)
        self.assertIn("nothing was moved (docker ps failed: permission denied)", err.getvalue())
        self.assertTrue(os.path.isfile(os.path.join(self.group, "memory", "howto", "probes.md")))

    def test_refuses_a_group_that_is_not_an_eval_copy(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = eval_reset.main(["--root", self.root, "--folder", "slang-reviewer", "--reset"])
        self.assertEqual(rc, 2)
        self.assertIn("not an eval group", err.getvalue())


class RunningContainersTest(unittest.TestCase):
    """Prod names a container `ncl-<install>-sess-<session>`, without the folder; the host's
    `nanoclaw-group-folder` label is what ties it to the group."""

    def test_containers_are_found_by_the_group_folder_label(self):
        done = subprocess.CompletedProcess([], 0, stdout=f"ncl-41b9e3fd-sess-1-abc\t{GID}\tsess-1-abc\n", stderr="")
        with mock.patch("subprocess.run", return_value=done) as run:
            self.assertEqual(eval_reset.running_containers(FOLDER),
                             [{"name": "ncl-41b9e3fd-sess-1-abc", "group": GID, "session": "sess-1-abc"}])
        argv = run.call_args[0][0]
        self.assertEqual(argv[:4], ["docker", "ps", "--filter", f"label=nanoclaw-group-folder={FOLDER}"])
        self.assertIn('{{.Label "nanoclaw-session"}}', argv[-1])

    def test_a_docker_failure_is_an_error_not_an_empty_list(self):
        with mock.patch("subprocess.run", side_effect=FileNotFoundError("docker")), self.assertRaises(RuntimeError):
            eval_reset.running_containers(FOLDER)
        failed = subprocess.CompletedProcess([], 1, stdout="", stderr="permission denied")
        with (
            mock.patch("subprocess.run", return_value=failed),
            self.assertRaisesRegex(RuntimeError, "permission denied"),
        ):
            eval_reset.running_containers(FOLDER)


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
