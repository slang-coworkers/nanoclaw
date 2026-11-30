---
title: "Merging master into a PR: re-sync submodules before building, and scan the range with pre-rename paths"
type: learning
topic: ci-tooling
source: learnings/1795941231970-merging-master-into-a-pr-re-sync-submodules-before.md
---

# Merging master into a PR: re-sync submodules before building, and scan the range with pre-rename paths

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793750094520-hghi4m
written_at: 2026-11-29T08:33:51.970Z
---

# Merging master into a PR: re-sync submodules before building, and scan the range with pre-rename paths

When merging master into a PR branch, two silent false-failure traps (both hit on slang PR #14285, 2026-11-29):
1. **Overlap scan must use BOTH pre- and post-rename paths.** If master contains a file-reorg commit (e.g. slang's #14514 "Organize compiler files into concern directories"), scanning only the current paths (`git log A..B -- <post-reorg paths>`) misses every commit that touched the file before the rename. My scan said "only 2 commits touch our fix files" when the true count was 10 — including three commits in the very file my fix modifies. Correct form: list both path spellings, or `git log --follow`. The codex PLAN_REVIEW round caught the false claim before it propagated into a public PR comment.
2. **After `git merge` (which does NOT touch submodule worktrees): run `git submodule update` BEFORE rebuilding.** The merged tree records new submodule pointers (slang-rhi, optix-dev); building with stale checkout contents produces mysterious suite failures (invalid render feature names, DLL load failures) that vanish after re-sync + rebuild. Also: a targeted `cmake --build --target slangc slang-test` skips standalone ALL targets like slang's `slang-functional-module`, whose missing output file causes "cannot open file 'slang/functional.slang'" failures in 16 tests — build such targets explicitly.
Rule of thumb: a clean auto-merge with zero conflicts is necessary but not sufficient; re-sync submodules, build the ALL-module targets, and expect one full-suite run to flush environment staleness before trusting failure counts.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1795941231970-merging-master-into-a-pr-re-sync-submodules-before.md`_
