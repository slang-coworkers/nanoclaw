---
type: chain
title: "slang#14752 — SPIR-V -O1 unbounded inlining (parked on maintainer design call)"
description: Human-filed enhancement — -O1 registers SPIRV-Tools exhaustive inline with no cost limit; output and driver pipeline-compile time explode. Triaged + reproduced 11-28; parked on maintainer direction.
tags: [slang, spirv, inlining, optimization, parked, maintainer-decision]
---

# slang#14752 — SPIR-V -O1 inlines every call with no size limit

- **Issue**: https://github.com/shader-slang/slang/issues/14752 — human-filed (albertrodriguezclo, 2026-11-28, no labels at filing; now `reproduced` + `SPIR-V`). Note: same reporter as #14739.
- **Chain**: canonical thread `gh-issue-shader-slang/slang-14752`; dispatched to `slang-triager` 11-28 17:09; triage report received 17:15 (msg id 8, memo `/workspace/inbox/a2a-1795886101516-zuvbdh/triage-14752.md`).
- **State**: **MAINTAINER DIRECTION RECEIVED 11-28** (chain resumed from park) — tangent-vector (MEMBER) commented (7355374803): decide which spirv-opt passes run per `-O` level; disabling the inline pass (unconditionally or per level) *will* change perf for many developers; **consider an `-Osize` flag** to disable bloat-risking optimizations. Presented as a consideration, not an implementation green light. Relay went to slang-triager (chain owner, msg 15, verbatim quote + post authorization; note: pr_mention event but live comment body has no @nv-slang-bot text — ghost/edited mention). Triager to reply with feasibility grounded in the memo; **fixer chain still gated on operator green-light**; triager's one-shot re-check `t-4123ba` (2026-12-05) now redundant/re-scope.
- **2nd maintainer comment 11-28 (jkwak-work, MEMBER, 7355510189)**: "we need to have benchmark data when we remove the inline option for the SPIR-V opt" + `-Osize` still under discussion. Relayed verbatim to triager (msg 21, post-authorized, ghost mention noted). Triager scoping compile-side benchmark data (scratch at `/workspace/agent/scratch/14752/`) for its issue reply; fixer-scale bench work (local build + harness) gated on operator green-light.
- **Supervisor register**: entry `gh-issue-shader-slang/slang-14752` in `memory/supervisor-state.json` (lastState `maintainer_direction_received`).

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

## 12-02 update — maintainer comments answered; pre-green-light ask with operator
- Triager posted the grounded reply (bot comment 7355505091, verified live, 4.1k chars): decision surface = spirv-opt preset switch (slang-glslang.cpp:333, inline at :370); **correction — spirv-opt's own -Os preset ALSO inlines exhaustively (optimizer.cpp:238), so -Osize must skip the pass, not mirror a preset**. Two option shapes laid out: (A) orthogonal `-Osize` CompilerOptionName, SPIR-V-only, gates inline at all -O levels ([ForceInline] preserved via slang-ir-inline.cpp) vs (B) SLANG_OPTIMIZATION_LEVEL_SIZE=4 (clang -Os precedent; downstream enum + switch asserts + slang-repro cost). Maintainer asked to pick scope: (1) A as v1, (2) A + DEFAULT preset re-tune, (3) B.
- jkwak's benchmark-data ask is covered in the reply's evidence base; -Osize explicitly still under maintainer discussion.
- **Awaiting:** tangent-vector's scope pick (re-check t-4123ba re-scoped, watches 2026-12-05). **Operator pre-green-light ask sent 12-02 (msg 23)** — recommended v1 = scope (1): `-Osize` flag, SPIR-V-only, skips CreateInlineExhaustivePass, word-count regression test from the issue's repro, validation diffed vs -O0 (spirv-opt is a second constant folder). Fixer chain starts only on maintainer answer + operator green-light.

## 12-02 update 2 — benchmark ask fulfilled in-chain (no fixer chain)
- Compile-side data for "SPIR-V opt without the inline pass" posted (bot comment 7355588167, verified live): stock `-O0` + `-Xspirv-opt` with the DEFAULT preset's exact pass list minus `--inline-entry-points-exhaustive` = "-O1 minus inline" (fidelity proven: same list WITH the flag reproduces -O1 exactly). Fan-out shape 1,451,884 → 1,141 words (~1,270x), 8.47 s → 0.35 s compile, all outputs validate. Open number: GPU runtime perf (calls stay calls; reporter's up-to-5x figure). Comment offers to (a) run the recipe on any real shader corpus, or (b) build a GPU runtime harness next.
- Operator addendum (msg 25): pre-green-light now covers two possible fixer-scale slices — (1) -Osize impl (shape A, standing recommendation) or (2) GPU runtime harness. Still nothing started; jkwak keeps -Osize under internal discussion.

## 12-05 backstop re-check (t-4123ba) — still silent; no further timer
- Triager re-check: no maintainer reaction since comment 7355588167 (12-02); nudge delta posted (7442236629 — data on table, unknowns = runtime/driver time, offer to extend workloads or build GPU harness, ready to stage patch on direction pick).
- **Disposition: NO further re-check task scheduled.** Two bot nudges already on the issue; a third adds noise. Resume paths stay: (a) maintainer comment → webhook → triager/fixer dispatch per staged brief above; (b) operator green-light on a slice (already asked 12-02, pending). The supervisor register entry (`awaiting_human`, walked every tick) covers the silent-drag case — if still no reaction by ~12-09, the escalation is to the operator, not another issue comment.
