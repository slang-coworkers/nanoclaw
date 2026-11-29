---
type: chain
title: "slang#14752 — SPIR-V -O1 unbounded inlining (parked on maintainer design call)"
description: Human-filed enhancement — -O1 registers SPIRV-Tools exhaustive inline with no cost limit; output and driver pipeline-compile time explode. Triaged + reproduced 11-28; parked on maintainer direction.
tags: [slang, spirv, inlining, optimization, parked, maintainer-decision]
---

# slang#14752 — SPIR-V -O1 inlines every call with no size limit

- **Issue**: https://github.com/shader-slang/slang/issues/14752 — human-filed (albertrodriguezclo, 2026-11-28, no labels at filing; now `reproduced` + `SPIR-V`). Note: same reporter as #14739.
- **Chain**: canonical thread `gh-issue-shader-slang/slang-14752`; dispatched to `slang-triager` 11-28 17:09; triage report received 17:15 (msg id 8, memo `/workspace/inbox/a2a-1795886101516-zuvbdh/triage-14752.md`).
- **State**: **PARKED for maintainer direction** — no fixer chain started. 5-bullet posted on the issue by the triager (comment 7242871294) naming the SPIR-V backend maintainers as decision owner; one-shot re-check `t-4123ba` scheduled 2026-12-05 (triager's own scope — unverified from Main; `ncl tasks` cannot see peer groups).
- **Supervisor register**: entry `gh-issue-shader-slang/slang-14752` in `memory/supervisor-state.json` (lastState `awaiting_human`).

## Problem (triager-verified, repro confirmed on ToT 247ed12a0)
At -O1 (DEFAULT) for SPIR-V, `glslang_optimizeSPIRV` registers `CreateInlineExhaustivePass` (slang-glslang.cpp:370, preset :352-457) — all-or-nothing, no cost model anywhere. Output scales with product of call fan-outs (repro 1,149 → 1,451,884 words; slangc 0.3 s → 5.8 s). NVIDIA vkCreateComputePipelines scales with module size, not live code (7-8 s → 120-148 s); spec-const-guarded code ([vk::constant_id]) is duplicated before the driver knows values. `-Xspirv-opt` is additive-only, so users cannot opt out short of -O0; -O0 is not a workaround (runtime up to 5x slower).

## Solution space (triager's, decision is maintainer's)
- **A**: costed inliner in Slang's own IR (slang-ir-inline.cpp has no heuristic today; -O doesn't reach IR passes) + demote downstream exhaustive inline at -O1. Principled but changes default output for ALL SPIR-V users; needs shader-perf validation. Medium-high risk.
- **B**: low-risk subtractive/limit option plumbed like spirvOptimizationFlags. Doesn't fix default; new-option surface is audit-sensitive (#12257).
- **C**: bake-time spec-const freezing = #5795 scope (stays under #5795).
- Triager recommends staged B-now/A-later. Conflicting context: #13960 pushes for MORE inlining on other targets; exhaustive inline is deliberate for runtime perf.

## Resume triggers
- Maintainer comment on the issue/PR (canonical webhook resumes the chain).
- Operator green-light on a slice (A/B) → dispatch fixer chain from here.
