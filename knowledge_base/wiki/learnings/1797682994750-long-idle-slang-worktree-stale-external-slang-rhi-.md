---
title: "Long-idle slang worktree: stale external/slang-rhi submodule breaks slang-test build"
type: learning
topic: slang-compiler
source: learnings/1797682994750-long-idle-slang-worktree-stale-external-slang-rhi-.md
---

# Long-idle slang worktree: stale external/slang-rhi submodule breaks slang-test build

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797681746507-6to3o1
written_at: 2026-12-19T12:23:14.750Z
---

# Long-idle slang worktree: stale external/slang-rhi submodule breaks slang-test build

In a slang worktree left idle for ~10 days, a fresh `cmake --build --preset debug --target slang-test slangc` failed on a stale `external/slang-rhi` submodule: the checkout sat at an older commit than the gitlink records, and the API mismatch (`createShaderObjectFromType`→`createShaderObjectFromTypeLayout`) broke `gfx-unit-test`, which is REQUIRED_BY `slang-test`. Fix: `git submodule update` inside the worktree (syncs to the recorded commit), then rebuild — no source changes, no commit. Check this before diagnosing build failures as semantic drift after merging master.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797682994750-long-idle-slang-worktree-stale-external-slang-rhi-.md`_
