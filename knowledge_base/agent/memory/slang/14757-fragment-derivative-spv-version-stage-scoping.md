---
type: issue-chain
title: "slang#14757 — fragment derivative silently raises module to SPIR-V 1.4 despite -profile spirv_1_3"
description: Human-filed (charlesjhlee) 11-29; triaged P2, root cause fully traced; fix = stage-scope entry-point spirv/metal version-atom decoration in lower-to-ir; draft PR #14763
---

# slang#14757 → PR #14763 (LIVE, 11-29)

Human-filed 11-29 07:03Z (charlesjhlee, no labels). Webhook → triager → fixer same morning; fixer session
`sess-1795936925395-gmwc1v` on canonical thread `gh-issue-shader-slang/slang-14757`.

## Problem
With `-target spirv -profile spirv_1_3`, any `ddx`/`ddy`/`fwidth` in a fragment entry point emits a
SPIR-V **1.4** module, silently (no E41012; module needs only OpCapability Shader). Tint (≤1.3) rejects
it. `ddx_fine`/`ddx_coarse` DO warn (spvDerivativeControl) but also emit 1.4. `-emit-spirv-via-glsl`
gives 1.0. Reproduced by triager on fresh master `247ed12a0`.

## Root cause (triager trace, triage-14757.md in raw/)
1. `ddx` requires `fragmentprocessing` (hlsl.meta.slang:10451).
2. Its NV-compute-derivatives disjunct expands via `raygen`/`mesh`/`amplification` stage aliases to
   spirv conjunctions carrying `_spirv_1_4` (SPV_KHR_ray_tracing & SPV_EXT_mesh_shader are both
   `: _spirv_1_4`) — correct for those stages, wrong to apply to fragment.
3. `CapabilitySet::join` (slang-capability.cpp:1171) wholesale-copies the multi-stage requirement into
   the initially-empty entry-point inferred set (proof: a fragment-stage helper call BEFORE ddx keeps
   1.3 — join filters stages once non-empty).
4. Entry-point decoration loop (slang-lower-to-ir.cpp:16629-16644) flattened spirv version atoms
   across ALL stage sets via `getAtomSets()` → `_spirv_1_4` decorated on fsMain.
5. `determineSpirvVersion` (slang-ir-spirv-legalize.cpp:2552) takes max → 1.4. Silent because E41012
   (slang-check-shader.cpp:2006) uses `atLeastOneSetImpliedInOther` — the fragment conjunction IS
   implied by spirv_1_3.

## Fix (triager Approach A)
Stage-scope the decoration loop via `CapabilitySet::join` with the entry's own stage atom
(`getAtomFromStage`), mirroring `collectSemanticAccessorRequirement`; keeps stage-agnostic raises
(e.g. `[require(spirv, spirv_1_5)]`) working. Approaches B (split capdef alias) / C (change join
semantics) evaluated and rejected in the memo.
## State (11-29 09:03Z, round 2 complete)
- **Draft PR #14763** @ head `a48e037ebf` (verified live; draft, merge_state blocked = awaiting
  human review) — 4 commits +145/−0: 428567f893 failing repro test · e0e73c9bcb fix · 766724cbb0
  review feedback (in-place join, mechanism comment, compute+mesh lanes) · a48e037ebf mesh E41012
  warn lane. Base master `247ed12a05`, label `pr: non-breaking`.
- Review: slang-reviewer **APPROVE_WITH_NITS (0 bugs)** applied in full (1 test gap, 2 clarity
  comments); no re-review round needed per verdict vocabulary. Devin fresh at e0e73c9: no
  vulnerabilities/bugs. Codex PLAN/CODE/OUTPUT_REVIEW approve.
- Tests: 13/13 lanes in tests/spirv/fragment-derivative-spirv-version.slang (incl. mesh warns +
  legitimately raises to 1.4; compute stays 1.3). Suites on L40S: spirv 1258/1258, capability
  100/100, vkray 200/200, ray-tracing-2 264/264, diagnostics 1124/1124.
- CI: runs priority-yielded (bot-PR yield mechanism, not failures); re-triggered at new head —
  run 46244813188, webhook-awaited. Explanation comment refreshed for head
  (PR issuecomment-7252973153).

## Next
Webhook-driven: CI run 46244813188 + human review; ready-flip → weekly operator list. Triage side
closed 08:18Z ([Triage Resolution]; labels `reproduced` + Issue Type `Bug` applied). Fix shape kept
from round 1: stage-scoped `CapabilitySet::join` with the entry's stage atom in the lower-to-ir
decoration loop, mirroring `collectSemanticAccessorRequirement`; stage-agnostic raises survive.
Related, not dupes: #11631 (entry-point [require] caps don't update codegen — inverse gap), #10513,
#12097/#12099.
