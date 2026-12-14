"""Give an eval coworker a clean slate: list, or move aside, everything an earlier job left
where the next trial can read it. Runs on the NanoClaw host, between jobs, as
`python3 eval_reset.py --root <nanoclaw checkout> --folder eval-slang-reviewer [--reset]`.

Without --reset it lists what it would move and exits 1 when anything is there (0 when
clean). With --reset it moves each item into `<root>/eval-quarantine/<folder>-<UTC time>/`
(neither groups/ nor data/, so no container mounts it), keeping its relative path:

  workspace         groups/<folder>/<rel> for every LEFTOVER_GLOBS entry (memory notes,
                    eval answers, trial worktrees, eval task files, the conversations
                    archive, .claude-trace, quarantine and reports folders); the CMake
                    build trees inside them are deleted, not moved (drop_build_trees)
  Claude state      data/v2-sessions/<group id>/.claude-shared/<rel> for every
                    CLAUDE_STATE_GLOBS entry (session transcripts, task lists, plans,
                    file history, shell snapshots, prompt history, .claude.json backups)
  shared learnings  data/shared/learnings/<group id>/ (what the eval copy itself wrote)
  checkouts         per git checkout in the workspace: extra local branches go into a
                    bundle and are deleted, tracked changes into a patch and are reverted,
                    untracked files are moved; then `git worktree prune`

and writes groups/<folder>/.eval-reset.json, which eval_run.py requires before a new job.
Shared learnings and wiki pages other coworkers wrote are not moved: eval_run.py lists the
ones that name a planned task's pull request in the job's `frozen.shared_mentions`.

No container of the group may run during the moves: a live trial would lose its files, and
Claude Code would write its session metadata back into a moved transcript. A trial's container
outlives its answer, though: the host stops an agent container only when its heartbeat is older
than CONTAINER_TIMEOUT (3 hours on prod), and the group's hourly worktree-gc task wakes its own
container every hour, so that one never ages out. With --reset the script therefore stops the
group's running containers first, but only when every one of them is idle (idle_container_problems:
a task session of this group with no turn in flight, no running tool, no message due within
DUE_MARGIN_SEC, no heartbeat for IDLE_STOP_SEC, and no detached Reviewer A run without an
exit-status in the group). If any container might be doing work, or docker cannot be asked, it
refuses and moves nothing. After the moves it drops the memory/index.md lines that name a note
no longer there. Python 3.9+, standard library only; imports the lists from eval_run.py beside it.
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from typing import Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_run as er


def group_id_of(root: str, folder: str) -> str | None:
    """The agent group id of a workspace folder, read from data/v2.db."""
    db = os.path.join(root, "data", "v2.db")
    if not os.path.isfile(db):
        return None
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        row = con.execute("select id from agent_groups where folder = ?", (folder,)).fetchone()
    finally:
        con.close()
    return row[0] if row else None


# The labels the host puts on every agent container (src/drivers/types.ts). Container names
# carry an install prefix and the session, not the folder, so the labels are the only reliable
# way to find a group's containers and the session each one serves.
GROUP_FOLDER_LABEL = "nanoclaw-group-folder"
GROUP_LABEL = "nanoclaw-group"
SESSION_LABEL = "nanoclaw-session"

# A running container is stopped by --reset only when its session has written no heartbeat
# for this long. A turn waiting on a long Bash call holds a processing claim, which is
# checked separately, so this window only has to cover the gap between SDK events.
IDLE_STOP_SEC = 600
# ... and when none of its session's messages falls due within this window, so the host
# does not start a new container for it while the reset moves files.
DUE_MARGIN_SEC = 300
# The processing_ack states after which the host never runs the message again
# (src/mailbox/sqlite/session-db.ts getTerminalProcessingAcks). A 'bounced-*' ack is not one
# of them: the host redrives that message.
TERMINAL_ACKS = ("completed", "failed", "script-skip:error", "script-skip:gated")
TASK_THREAD_PREFIX = "system:tasks:"


def running_containers(folder: str) -> list[dict]:
    """The running containers of the group, found by GROUP_FOLDER_LABEL, as {name, group,
    session} from their labels. Raises RuntimeError when docker cannot be asked: a reset that
    cannot see the containers must not assume there are none, because Claude Code in a live
    container writes its session metadata back into the transcript the reset just moved."""
    fmt = "\t".join(["{{.Names}}", f'{{{{.Label "{GROUP_LABEL}"}}}}', f'{{{{.Label "{SESSION_LABEL}"}}}}'])
    try:
        r = subprocess.run(["docker", "ps", "--filter", f"label={GROUP_FOLDER_LABEL}={folder}", "--format", fmt],
                           capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"docker ps failed: {exc}") from exc
    if r.returncode != 0:
        raise RuntimeError(f"docker ps failed: {r.stderr.strip() or r.returncode}")
    out = []
    for line in r.stdout.splitlines():
        if line.strip():
            name, group, session = (line.split("\t") + ["", ""])[:3]
            out.append({"name": name.strip(), "group": group.strip(), "session": session.strip()})
    return out


def stop_containers(names: list[str]) -> None:
    """`docker stop` the named containers. The host supervises each container through its
    attach process, so it sees the exit and tears the session's runtime down the way it does
    for a container that exits on its own; a task session with no live task is then closed by
    the next sweep. Raises RuntimeError when docker refuses."""
    try:
        r = subprocess.run(["docker", "stop", "-t", "10", *names], capture_output=True, text=True, timeout=120,
                           check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"docker stop failed: {exc}") from exc
    if r.returncode != 0:
        raise RuntimeError(f"docker stop failed: {r.stderr.strip() or r.returncode}")


def parse_time(raw: str) -> float | None:
    """Epoch seconds of an ISO 8601 or SQLite `datetime('now')` timestamp, read as UTC when it
    names no zone; None when it cannot be read."""
    text = raw.strip().replace(" ", "T").replace("Z", "+00:00")
    try:
        t = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def read_only(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def idle_container_problems(root: str, group_id: str, container: dict, now: float) -> list[str]:
    """Why `container` might be doing work, read from the host's records of its session; an
    empty list means it is idle and --reset may stop it.

    Consider the containers of eval-slang-reviewer after a Reviewer A job: one per trial,
    whose one-shot task is acknowledged `completed`, and the worktree-gc session's, whose
    next hourly fire is a pending row due at :07. Each is idle once its heartbeat is older
    than IDLE_STOP_SEC. Anything outside that shape, or unreadable, counts as work: a
    container of another group or session, a session that is not a task session of this
    group, a `processing` claim (a turn in flight, even one blocked in a long Bash call), a
    running tool, a pending message due within DUE_MARGIN_SEC that carries no terminal ack,
    or no heartbeat at all."""
    if container["group"] != group_id:
        return [f"its {GROUP_LABEL} label is {container['group'] or '(none)'}, not {group_id}"]
    sid = container["session"]
    if not sid:
        return [f"it has no {SESSION_LABEL} label"]
    try:
        con = read_only(os.path.join(root, "data", "v2.db"))
        try:
            row = con.execute("select agent_group_id, thread_id, status from sessions where id = ?",
                              (sid,)).fetchone()
        finally:
            con.close()
    except sqlite3.Error as exc:
        return [f"session {sid} cannot be read from data/v2.db ({exc})"]
    if not row:
        return [f"session {sid} is not in data/v2.db"]
    if row[0] != group_id:
        return [f"session {sid} belongs to {row[0]}"]
    if row[2] != "active":
        return [f"session {sid} is {row[2]}"]
    if not str(row[1] or "").startswith(TASK_THREAD_PREFIX):
        return [f"session {sid} is not a task session (thread {row[1]})"]
    sdir = os.path.join(root, "data", "v2-sessions", group_id, sid)
    problems = []
    try:
        out = read_only(os.path.join(sdir, "outbound.db"))
        try:
            acks = dict(out.execute("select message_id, status from processing_ack").fetchall())
            tool = out.execute("select current_tool from container_state").fetchone()
        finally:
            out.close()
        inb = read_only(os.path.join(sdir, "inbound.db"))
        try:
            pending = inb.execute("select id, process_after from messages_in where status = 'pending' "
                                  "and trigger = 1").fetchall()
        finally:
            inb.close()
    except sqlite3.Error as exc:
        return [f"the mailbox of session {sid} cannot be read ({exc})"]
    claimed = sorted(m for m, st in acks.items() if st == "processing")
    if claimed:
        problems.append(f"a turn is in flight (message {claimed[0]} is being processed)")
    if tool and tool[0]:
        problems.append(f"tool {tool[0]} is running")
    for mid, after in pending:
        if acks.get(mid) in TERMINAL_ACKS:
            continue
        due = parse_time(after) if after else now
        if due is None:
            problems.append(f"message {mid} has an unreadable process_after {after!r}")
        elif due <= now + DUE_MARGIN_SEC:
            problems.append(f"message {mid} is due {'now' if due <= now else 'at ' + after}")
    try:
        quiet = now - os.path.getmtime(os.path.join(sdir, ".heartbeat"))
    except OSError:
        problems.append("it has written no heartbeat")
    else:
        if quiet < IDLE_STOP_SEC:
            problems.append(f"its heartbeat is {int(quiet)}s old (idle means {IDLE_STOP_SEC}s)")
    return problems


def unfinished_runs(group_dir: str) -> list[str]:
    """The detached run directories of the group (a Reviewer A run under eval/<task>/r<k>/, or
    a runner run under runs/) that hold a `pid` but no `exit-status`. detach.sh writes
    exit-status when its command ends, failed or not, so such a run may still be going in a
    container whose agent turn already ended."""
    out = []
    for pid in sorted(glob.glob(os.path.join(group_dir, "eval", "*", "r*", "*", "pid"))
                      + glob.glob(os.path.join(group_dir, "runs", "*", "pid"))):
        if not os.path.exists(os.path.join(os.path.dirname(pid), "exit-status")):
            out.append(os.path.relpath(os.path.dirname(pid), group_dir))
    return out


def print_containers(root: str, folder: str, group_id: str, group_dir: str) -> None:
    """List the group's running containers and whether --reset would stop them, for a dry run."""
    try:
        live = running_containers(folder)
    except RuntimeError as exc:
        print(f"containers: unknown ({exc}); --reset will refuse")
        return
    t = time.time()
    for c in live:
        problems = idle_container_problems(root, group_id, c, t)
        print(f"container {c['name']}: " + ("idle, --reset stops it" if not problems else
                                            "busy, --reset refuses: " + "; ".join(problems)))
    for r in unfinished_runs(group_dir) if live else []:
        print(f"detached run {r} has no exit-status; --reset refuses while a container runs")


def stop_idle_containers(root: str, folder: str, group_id: str, group_dir: str,
                         now: Callable[[], float] = time.time) -> list[str]:
    """Stop the group's running containers when every one of them is idle, and return their
    names. Raises RuntimeError, and stops nothing, when docker cannot be asked, when one of
    them might be doing work, or when a container is still running afterwards (the host
    started a new one): the reset must then not move anything."""
    live = running_containers(folder)
    if not live:
        return []
    t = now()
    problems = [f"{c['name']}: {p}" for c in live for p in idle_container_problems(root, group_id, c, t)]
    problems += [f"detached run {r} has no exit-status" for r in unfinished_runs(group_dir)]
    if problems:
        raise RuntimeError("a container of the group might be doing work:\n  " + "\n  ".join(problems))
    names = [c["name"] for c in live]
    stop_containers(names)
    left = running_containers(folder)
    if left:
        raise RuntimeError(f"still running after the stop: {', '.join(c['name'] for c in left)}")
    return names


def prune_memory_index(group_dir: str, dest: str) -> int:
    """Drop the list lines of memory/index.md that name a note no longer in memory/ (the
    reset just moved it), keeping the original in `dest`; returns how many lines went."""
    dangling = er.dangling_index_lines(group_dir)
    if not dangling:
        return 0
    index = os.path.join(group_dir, er.MEMORY_INDEX)
    os.makedirs(dest, exist_ok=True)
    shutil.copy2(index, os.path.join(dest, "index.md"))
    with open(index, encoding="utf-8") as fh:
        lines = fh.read().splitlines(keepends=True)
    drop = set(dangling)
    with open(index, "w", encoding="utf-8") as fh:
        fh.writelines(ln for ln in lines if ln.rstrip("\r\n") not in drop)
    return len(dangling)


def git(checkout: str, *args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", checkout, *args], capture_output=True, text=True, check=False, **kw)


def plan(root: str, folder: str, group_id: str) -> dict:
    """What a reset moves: `paths` as (base dir, rel path) pairs and the checkouts with
    their extra branches and uncommitted changes."""
    group_dir = os.path.join(root, "groups", folder)
    claude_dir = os.path.join(root, "data", "v2-sessions", group_id, ".claude-shared")
    paths = []
    for pattern in er.LEFTOVER_GLOBS:
        for p in sorted(glob.glob(os.path.join(group_dir, pattern))):
            rel = os.path.relpath(p, group_dir)
            if not rel.startswith(er.MEMORY_SEED):
                paths.append((group_dir, rel))
    for pattern in er.CLAUDE_STATE_GLOBS:
        paths.extend((claude_dir, os.path.relpath(p, claude_dir)) for p in sorted(glob.glob(os.path.join(claude_dir, pattern))))
    learned = os.path.join(root, "data", "shared", "learnings", group_id)
    if glob.glob(os.path.join(learned, "*")):
        paths.append((os.path.join(root, "data", "shared"), os.path.join("learnings", group_id)))
    checkouts = []
    for git_dir in sorted(glob.glob(os.path.join(group_dir, "*", ".git"))):
        checkout = os.path.dirname(git_dir)
        if not os.path.isdir(git_dir) or os.path.basename(checkout).startswith("wt-"):
            continue
        branches, changes = er.local_branches(checkout), er.checkout_changes(checkout)
        if branches or changes:
            checkouts.append({"dir": checkout, "branches": branches, "changes": changes})
    return {"group_dir": group_dir, "claude_dir": claude_dir, "paths": paths, "checkouts": checkouts,
            "dangling": er.dangling_index_lines(group_dir)}


def label(root: str, base: str, rel: str) -> str:
    return os.path.relpath(os.path.join(base, rel), root)


def unlock_gone_trial_worktrees(checkout: str) -> None:
    """Unlock each locked trial worktree (wt-*) whose folder no longer exists, so that
    `git worktree prune` drops its record.

    Prune keeps a locked worktree even when its folder is gone, and git then refuses to delete
    the branch it has checked out. A trial leaves such a lock when its `git worktree add` is
    stopped midway or when it locks the worktree itself. The folder is a trial's, so the reset
    owns it: either the reset has moved it into the quarantine, or it is a container path
    that does not exist on the host."""
    listing = git(checkout, "worktree", "list", "--porcelain").stdout
    for entry in listing.split("\n\n"):
        lines = entry.splitlines()
        path = next((line[len("worktree "):] for line in lines if line.startswith("worktree ")), "")
        locked = any(line == "locked" or line.startswith("locked ") for line in lines)
        if locked and os.path.basename(path).startswith("wt-") and not os.path.exists(path):
            git(checkout, "worktree", "unlock", path)


def reset_checkout(c: dict, dest: str) -> None:
    """Bundle and delete the extra branches, save and revert tracked changes, put the
    initialized submodules back at the commits HEAD records, and move the untracked files
    into `dest`.

    We prune the worktrees whose directories went away before deleting branches: the reset
    has already moved the trial worktrees (wt-*) into the quarantine, and git refuses to
    delete a branch that a recorded worktree still has checked out."""
    checkout = c["dir"]
    os.makedirs(dest, exist_ok=True)
    unlock_gone_trial_worktrees(checkout)
    git(checkout, "worktree", "prune")
    if c["branches"]:
        refs = [f"refs/heads/{b}" for b in c["branches"]]
        r = git(checkout, "bundle", "create", os.path.join(dest, "branches.bundle"), *refs)
        if r.returncode != 0:
            raise RuntimeError(f"git bundle in {checkout}: {r.stderr.strip()}")
        for b in c["branches"]:
            r = git(checkout, "branch", "-D", b)
            if r.returncode != 0:
                raise RuntimeError(f"git branch -D {b} in {checkout}: {r.stderr.strip()}")
    diff = git(checkout, "diff", "--binary", "HEAD", "--ignore-submodules=dirty").stdout
    if diff:
        with open(os.path.join(dest, "tracked.patch"), "w", encoding="utf-8") as fh:
            fh.write(diff)
        git(checkout, "checkout", "--", ".")
    # A trial or an earlier `git checkout` can leave an initialized submodule at another
    # commit than HEAD records; the runner counts that as a change, so put it back.
    git(checkout, "submodule", "update", "--checkout", "--recursive")
    untracked = git(checkout, "ls-files", "--others", "--exclude-standard", "-z").stdout.split("\0")
    for rel in filter(None, untracked):
        move_aside(os.path.join(checkout, rel), os.path.join(dest, "untracked", rel))


def drop_build_trees(path: str) -> int:
    """Delete every CMake build tree under `path` (a folder that holds CMakeCache.txt) and
    return how many went.

    A fixer trial builds Slang in its worktree: 5 to 8 GB a trial, about 200 GB for a 42-task
    job. The trial's commits can make that output again, so the reset deletes it. Kept in the
    quarantine, it takes the disk the next job needs, and a move across file systems copies
    every byte of it."""
    if os.path.islink(path) or not os.path.isdir(path):
        return 0
    dropped = 0
    for dirpath, dirnames, filenames in os.walk(path):
        if "CMakeCache.txt" in filenames:
            shutil.rmtree(dirpath)
            dirnames[:] = []
            dropped += 1
    return dropped


def move_aside(src: str, dst: str) -> None:
    """Move `src` to `dst`, making the parent folders of `dst`.

    The group folder can sit on another file system than the quarantine (prod keeps eval
    groups on /ephemeral), so a plain rename fails with EXDEV; shutil.move copies and
    deletes in that case."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--root", required=True, help="the NanoClaw checkout (holds groups/ and data/)")
    p.add_argument("--folder", required=True, help="the eval group's workspace folder, e.g. eval-slang-reviewer")
    p.add_argument("--reset", action="store_true", help="move everything listed into the quarantine folder")
    p.add_argument("--quarantine", help="default <root>/eval-quarantine/<folder>-<UTC time>")
    args = p.parse_args(argv)
    root = os.path.abspath(os.path.expanduser(args.root))
    if not args.folder.startswith("eval-"):
        print(f"refused: {args.folder} is not an eval group (its folder does not start with eval-)", file=sys.stderr)
        return 2
    group_id = group_id_of(root, args.folder)
    if not group_id:
        print(f"no agent group with folder {args.folder} in {root}/data/v2.db", file=sys.stderr)
        return 2
    todo = plan(root, args.folder, group_id)
    for base, rel in todo["paths"]:
        print(f"leftover: {label(root, base, rel)}")
    for c in todo["checkouts"]:
        print(f"checkout {os.path.relpath(c['dir'], root)}: {len(c['branches'])} extra branch(es), "
              f"{len(c['changes'])} uncommitted change(s)")
    for line in todo["dangling"]:
        print(f"memory/index.md lists a missing note: {line.strip()[:100]}")
    dirty = todo["paths"] or todo["checkouts"] or todo["dangling"]
    if not args.reset:
        print_containers(root, args.folder, group_id, todo["group_dir"])
        print("clean" if not dirty else "run again with --reset to move these aside")
        return 0 if not dirty else 1
    try:
        stopped = stop_idle_containers(root, args.folder, group_id, todo["group_dir"])
    except RuntimeError as exc:
        print(f"refused: {args.folder} may have a container at work; nothing was moved ({exc})", file=sys.stderr)
        return 2
    for name in stopped:
        print(f"stopped idle container {name}")
    stamp_at = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = os.path.abspath(args.quarantine or os.path.join(root, "eval-quarantine", f"{args.folder}-{stamp_at}"))
    builds = 0
    for base, rel in todo["paths"]:
        src = os.path.join(base, rel)
        builds += drop_build_trees(src)
        if os.path.lexists(src):
            move_aside(src, os.path.join(dest, label(root, base, rel)))
    for c in todo["checkouts"]:
        reset_checkout(c, os.path.join(dest, "checkouts", os.path.relpath(c["dir"], root)))
    pruned = prune_memory_index(todo["group_dir"], os.path.join(dest, "memory-index"))
    if pruned:
        print(f"memory/index.md: dropped {pruned} line(s) naming notes that were moved (original kept in the quarantine)")
    if builds:
        print(f"deleted {builds} CMake build tree(s) instead of moving them")
    stamp = {"at": stamp_at, "quarantine": dest, "moved": len(todo["paths"]), "build_trees_dropped": builds,
             "index_lines_dropped": pruned,
             "checkouts": [os.path.relpath(c["dir"], root) for c in todo["checkouts"]], "stopped": stopped}
    with open(os.path.join(todo["group_dir"], er.RESET_STAMP), "w", encoding="utf-8") as fh:
        json.dump(stamp, fh, indent=2)
        fh.write("\n")
    print(f"moved {len(todo['paths'])} item(s) and reset {len(todo['checkouts'])} checkout(s) into {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
