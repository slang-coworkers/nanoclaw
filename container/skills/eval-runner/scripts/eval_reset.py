"""Give an eval coworker a clean slate: list, or move aside, everything an earlier job left
where the next trial can read it. Runs on the NanoClaw host, between jobs, as
`python3 eval_reset.py --root <nanoclaw checkout> --folder eval-slang-reviewer [--reset]`.

Without --reset it lists what it would move and exits 1 when anything is there (0 when
clean). With --reset it moves each item into `<root>/eval-quarantine/<folder>-<UTC time>/`
(neither groups/ nor data/, so no container mounts it), keeping its relative path:

  workspace         groups/<folder>/<rel> for every LEFTOVER_GLOBS entry (memory notes,
                    eval answers, trial worktrees, eval task files, the conversations
                    archive, .claude-trace, quarantine and reports folders)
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

It refuses while a container of the group runs (a live trial would lose its files).
Python 3.9+, standard library only; imports the lists from eval_run.py beside it.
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


def running_containers(folder: str) -> list[str]:
    """Names of running containers of the group (`nanoclaw-<folder>-<session>-<time>`)."""
    try:
        r = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=20,
                           check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    return [n for n in r.stdout.split() if f"-{folder}-" in n]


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
    return {"group_dir": group_dir, "claude_dir": claude_dir, "paths": paths, "checkouts": checkouts}


def label(root: str, base: str, rel: str) -> str:
    return os.path.relpath(os.path.join(base, rel), root)


def reset_checkout(c: dict, dest: str) -> None:
    """Bundle and delete the extra branches, save and revert tracked changes, put the
    initialized submodules back at the commits HEAD records, move the untracked files into
    `dest`, and prune the worktrees whose directories went away."""
    checkout = c["dir"]
    os.makedirs(dest, exist_ok=True)
    if c["branches"]:
        refs = [f"refs/heads/{b}" for b in c["branches"]]
        r = git(checkout, "bundle", "create", os.path.join(dest, "branches.bundle"), *refs)
        if r.returncode != 0:
            raise RuntimeError(f"git bundle in {checkout}: {r.stderr.strip()}")
        for b in c["branches"]:
            git(checkout, "branch", "-D", b)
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
    git(checkout, "worktree", "prune")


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
    if not args.reset:
        print("clean" if not (todo["paths"] or todo["checkouts"]) else "run again with --reset to move these aside")
        return 0 if not (todo["paths"] or todo["checkouts"]) else 1
    live = running_containers(args.folder)
    if live:
        print(f"refused: {args.folder} has a running container ({', '.join(live)}); reset between jobs",
              file=sys.stderr)
        return 2
    stamp_at = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = os.path.abspath(args.quarantine or os.path.join(root, "eval-quarantine", f"{args.folder}-{stamp_at}"))
    for base, rel in todo["paths"]:
        move_aside(os.path.join(base, rel), os.path.join(dest, label(root, base, rel)))
    for c in todo["checkouts"]:
        reset_checkout(c, os.path.join(dest, "checkouts", os.path.relpath(c["dir"], root)))
    stamp = {"at": stamp_at, "quarantine": dest, "moved": len(todo["paths"]),
             "checkouts": [os.path.relpath(c["dir"], root) for c in todo["checkouts"]]}
    with open(os.path.join(todo["group_dir"], er.RESET_STAMP), "w", encoding="utf-8") as fh:
        json.dump(stamp, fh, indent=2)
        fh.write("\n")
    print(f"moved {len(todo['paths'])} item(s) and reset {len(todo['checkouts'])} checkout(s) into {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
