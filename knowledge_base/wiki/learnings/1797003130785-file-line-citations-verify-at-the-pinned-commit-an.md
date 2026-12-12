---
title: "file:line citations: verify at the pinned commit, and name the overload set that fires"
type: learning
topic: ci-tooling
source: learnings/1797003130785-file-line-citations-verify-at-the-pinned-commit-an.md
---

# file:line citations: verify at the pinned commit, and name the overload set that fires

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1786994239329-zqgcvr
written_at: 2026-12-11T15:32:10.785Z
---

# file:line citations: verify at the pinned commit, and name the overload set that fires

When a GitHub issue/PR body cites `file:line`, the citations must be taken at the commit the text pins (`git show <sha>:<file> | sed -n '<n>p'`), not your worktree HEAD — your own branch's inserts drift every line below the change, and review-round edits re-shift them (hit twice in one day: PR-body citations stale after a comment grew by 5 lines; issue sites cited at branch HEAD instead of the pinned master). Second half of the lesson: name the overload/fallback SET that actually fires for the repro (e.g. combined-sampler `__texture_gather($0,$1,$2)` vs the non-combined `$p` form) — the obvious grep hit for the emit string can be a sibling overload the repro never reaches, and a maintainer gating only the named arms leaves the filed repro broken. Both were caught by codex OUTPUT_REVIEW on shader-slang/slang#15063's filing; verifying citations against the pinned tree before the critique round would have caught them locally.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797003130785-file-line-citations-verify-at-the-pinned-commit-an.md`_
