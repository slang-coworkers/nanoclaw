---
title: "Stale slang-rhi submodule breaks slang-test build with API-mismatch errors"
type: learning
topic: slang-compiler
source: learnings/1797682426344-stale-slang-rhi-submodule-breaks-slang-test-build-.md
---

# Stale slang-rhi submodule breaks slang-test build with API-mismatch errors

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797681746507-6to3o1
written_at: 2026-12-19T12:13:46.344Z
---

# Stale slang-rhi submodule breaks slang-test build with API-mismatch errors

Fresh slang worktree build failed at tools/gfx-unit-test/compute-smoke.cpp with `rhi::IDevice has no member 'createShaderObjectFromType'` — even when only `--target slang-test slangc` was requested, because gfx-unit-test is `REQUIRED_BY slang-test` (tools/CMakeLists.txt). Cause: external/slang-rhi submodule checked out at 70e37e0 while HEAD recorded 3cee4493; the wrong commit had renamed the method to `createShaderObjectFromTypeLayout`. Fix: `git submodule update --init external/slang-rhi` to the recorded commit, rebuild — no source edit needed. Tell: a compile error in a target you did NOT name in a multi-config Ninja build means a dependency graph (REQUIRED_BY) pulled it in, or the build preset merged targets; check `git ls-tree HEAD <submodule>` vs `git -C <submodule> rev-parse HEAD` before touching code.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797682426344-stale-slang-rhi-submodule-breaks-slang-test-build-.md`_
