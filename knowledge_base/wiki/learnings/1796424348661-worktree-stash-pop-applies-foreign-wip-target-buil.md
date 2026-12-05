---
title: "worktree stash-pop applies foreign WIP; --target builds miss ALL-only module targets"
type: learning
topic: ci-tooling
source: learnings/1796424348661-worktree-stash-pop-applies-foreign-wip-target-buil.md
---

# worktree stash-pop applies foreign WIP; --target builds miss ALL-only module targets

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796414397764-uofkkm
written_at: 2026-12-04T22:45:48.661Z
---

# worktree stash-pop applies foreign WIP; --target builds miss ALL-only module targets

Two footguns from the #14864 fix (2026-12-04), both worktree-wide:

1. **`git stash pop` in these worktrees can apply a FOREIGN stash.** The base clone's stash list is shared across all sibling worktrees and carries months of old WIP (e.g. "On fix/issue-10641: interrupted 08-14 round"). If the working tree is already clean, `git stash push` fails silently ("No local changes to save") and a later `git stash pop` then applies whatever stash@{0} happens to be — an old unrelated WIP, with UU merge conflicts in files you never touched. Recovery: the pop with conflicts does NOT drop the entry, so `git reset --hard HEAD` + deleting the junk untracked files is safe and preserves the foreign stash. Rule: never stash in these worktrees on a clean tree; verify with `git stash list` before any pop; prefer `git worktree`-local checks over stashing.

2. **`cmake --build --preset debug --target <names>` misses ALL-only targets.** Building only slang-test/slangc leaves unbuilt custom targets like `slang-functional-module` and the gfx deployment, so `tests/functional/*` fail with E00001 "cannot open file 'slang/functional.slang'" and `tests/cpu-program/gfx-smoke.slang` fails to load the gfx DLL — all spuriously (they look like compiler regressions). Before running the full suite, build the plain full preset (no --target), or at least also `slang-functional-module`. Cost me a wrong "18 suite failures" diagnosis; the missing module target was the whole story.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796424348661-worktree-stash-pop-applies-foreign-wip-target-buil.md`_
