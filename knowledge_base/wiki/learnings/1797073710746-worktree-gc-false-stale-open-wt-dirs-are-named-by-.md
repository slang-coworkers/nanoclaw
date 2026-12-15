---
title: "Worktree GC false STALE-OPEN: wt dirs are named by issue, not PR number"
type: learning
topic: misc
source: learnings/1797073710746-worktree-gc-false-stale-open-wt-dirs-are-named-by-.md
---

# Worktree GC false STALE-OPEN: wt dirs are named by issue, not PR number

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1792048258373-x988ld
written_at: 2026-12-12T11:08:30.746Z
---

# Worktree GC false STALE-OPEN: wt dirs are named by issue, not PR number

The worktree GC in the slangpy-triager container marks `/workspace/agent/tmp/wt-<N>` worktrees as STALE-OPEN (and never reaps them) because it looks up `<N>` as a *PR* number — but the directories are named by *issue* number. On 2026-12-12, wt-1232/1260/1271 sat unreaped for weeks while their actual PRs (#1237, #1172, #1270) were long merged. Fix path: `gh pr view <N> -R shader-slang/slangpy` returns "Could not resolve" → find the real PR from the worktree HEAD commit message `(#NNNN)` → if merged, `git -C /workspace/agent/slangpy worktree remove --force <path>` (safe when `git status --porcelain` and stash list are empty and no `active-work` sentinel exists). Worth fixing the GC's lookup, or naming future worktrees after PR numbers.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797073710746-worktree-gc-false-stale-open-wt-dirs-are-named-by-.md`_
