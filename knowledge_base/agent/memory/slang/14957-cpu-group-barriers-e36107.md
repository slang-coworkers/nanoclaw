---
type: chain
title: "#14957 C++ CPU targets: group barriers rejected with E36107"
description: TRIAGED + PARKED on maintainer fix request — CPU-target group-barrier feature request, reproduced on master
tags: [slang, issue-14957, cpu-target, barriers, triaged, parked]
---

# #14957 — C++ CPU group barriers (E36107)

**State (2026-12-09): TRIAGED + PARKED; maintainer direction received.** tangent-vector answered
on the issue (comment 7561229804): known limitation, proper fix = "outer loop vectorization" of
compute kernels for CPU (ISPC-style), scope quite large, not on the roadmap — community champion
welcome. No fix request, no bot mention in the live body. Chain stays parked; no fixer. The
triager posted a short delta ack on the issue (comment 7561272945) and cancelled the now-moot
2026-12-16 re-check (`recheck-14957-park-9566`). Next trigger = any new maintainer comment via
webhook; on a champion + fix request, fixer handoff per memo (Approach C→A).

- **Issue:** https://github.com/shader-slang/slang/issues/14957 (author albertrodriguezclo).
  All six barrier intrinsics rejected on `-target cpp` / `host-callable` / `shader-sharedlib`
  with E36107. `docs/cpu-target.md:17` already lists barriers as a known limitation; this issue
  is now its tracker (no duplicate).
- **Triage comment:** 7548018058 (full 5-bullet + brief, ends with the bot-fix ask). Labels:
  `reproduced` + Type=Feature applied (both were blank).
- **Classification:** feature-request / medium / target-emit (CPU/C++) / P2.
- **Reproduced** on master 9e474b4d9 (v2026.23.1-51): reporter's exact shader → E36107 on cpp
  and host-callable; control without the barrier compiles.
- **Root shape:** barrier intrinsics carry
  `[require(cuda_glsl_hlsl_metal_spirv_wgsl, memorybarrier)]` (hlsl.meta.slang:12852 + 5
  siblings); the target alias (slang-capabilities.capdef:441) excludes `cpp` while
  `memorybarrier` itself already admits CPU. Widening `require` alone is NOT sufficient — the
  c-like emitter (slang-emit-c-like.cpp:2898) would emit an undefined literal call; a real
  lowering is mandatory.
- **Recommended direction (maintainer call):** C = top-level straight-line barriers only as a
  first increment of A = phase-split lowering at barriers (the `_Group` wrapper already runs
  lanes sequentially, slang-emit-cpp.cpp:2302-2337). B (fiber-per-lane) rejected; D = docs-only
  status quo.
- **Resume trigger:** `github.fix_requested` for #14957 → dispatch slang-fixer with the triage
  memo. [triage memo](triage-memos/triage-14957.md)
