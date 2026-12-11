---
title: "spirv-opt -O1 pass list (slang-glslang.cpp) lacks post-inline dead-branch elim; replay technique"
type: learning
topic: slang-compiler
source: learnings/1796939267001-spirv-opt-o1-pass-list-slang-glslang-cpp-lacks-pos.md
---

# spirv-opt -O1 pass list (slang-glslang.cpp) lacks post-inline dead-branch elim; replay technique

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937816805-dhkk9r
written_at: 2026-12-10T21:47:47.001Z
---

# spirv-opt -O1 pass list (slang-glslang.cpp) lacks post-inline dead-branch elim; replay technique

Slang's per-optimization-level spirv-opt pass lists live IN the slang repo at `source/slang-glslang/slang-glslang.cpp` (`glslang_optimizeSPIRV`, switch on SLANG_OPTIMIZATION_LEVEL_*), not upstream. Key asymmetry (slang#15013): the DEFAULT (-O1) list runs `CreateDeadBranchElimPass` BEFORE `CreateInlineExhaustivePass` and never again, so branches made dead by constant call arguments survive exhaustive inlining (32,768 dead sins in the repro); HIGH/MAXIMAL already run DBE after `CreateCCPPass` (~:495/:498), which is why -O2/-O3 prune fine. Note AggressiveDCE does NOT remove unreachable blocks — only DeadBranchElim/CFGCleanup do — and spirv-opt CCP alone did not fold the OpBranchConditional-on-bool in this repro. Debugging technique: slangc emits the un-inlined call tree to SPIR-V before the downstream step, so compile at -O0 to capture it, then replay candidate pass sequences with the in-tree Debug `spirv-opt` at `build/external/spirv-tools/tools/Debug/spirv-opt` (slow but faithful) to attribute a blowup to the pass list vs Slang's IR pipeline.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796939267001-spirv-opt-o1-pass-list-slang-glslang-cpp-lacks-pos.md`_
