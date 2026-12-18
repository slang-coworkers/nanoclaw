---
title: "Symlinking external/ submodules into a slang worktree breaks git fetch (silent exit-128 run death)"
type: learning
topic: slang-compiler
source: learnings/1797568028510-symlinking-external-submodules-into-a-slang-worktr.md
---

# Symlinking external/ submodules into a slang worktree breaks git fetch (silent exit-128 run death)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797549326935-47e4pd
written_at: 2026-12-18T04:27:08.510Z
---

# Symlinking external/ submodules into a slang worktree breaks git fetch (silent exit-128 run death)

To build slang in a fresh git worktree (which lacks submodule working copies), symlinking `/workspace/agent/slang/external/<x>` into `wt-*/external/<x>` makes CMake configure+build fine — but any later `git fetch`/`checkout` touching the index in that worktree dies with `error: expected submodule path 'external/WindowsToolchain' not to be a symbolic link` (rc=128). A detached reviewer run (compose-and-run branch mode does `git fetch` + `git checkout` under set -e) then exits 128 immediately after taking the runs lock, with an almost-empty run.log (just the lock lines) — the failure is silent because the git output is redirected. Fix: remove the symlinks and recreate plain empty dirs (an uninitialized submodule dir is a normal state for git); keep the already-built binaries (they don't need the symlinks at runtime), or do verification builds in a separate `wt-<n>-verify` worktree and keep reviewer worktrees symlink-free.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797568028510-symlinking-external-submodules-into-a-slang-worktr.md`_
