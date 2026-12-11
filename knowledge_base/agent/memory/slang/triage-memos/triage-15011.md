---
type: triage
---
# Triage: shader-slang/slang#15011 — SPIR-V call sites grow exponentially when one branch selects multiple resources

Date: 2026-12-10 | Category: bug | Severity: high | Priority: P2 | Component: IR (Khronos resource-selection legalization) | Duplicate: no (related: #14101, #14358, #14649, #14342, #10526)

## What's broken / being requested
An `if` that selects N resources together (2 textures + 2 samplers in the repro) makes Slang emit a SPIR-V call site per combination of selected resources: 2^N call copies. Repro at `-O0`: 15 `OpBranchConditional` (all testing the same condition) + 16 `OpFunctionCall`, where 2 call sites suffice. Reporter is MEMBER (pdeayton-nv), env v2026.23.1.

## Repro (verified on top-of-tree, 2026-12-10, Release slangc rebuilt before repro)
- File: /workspace/agent/scratch/repro-15011/repro.slang (verbatim from issue)
- `slangc repro.slang -target spirv-asm -O0` → 15 OpBranchConditional, 16 OpFunctionCall — matches issue exactly.
- Without -O0 (default opt): 15 OpBranchConditional, 0 OpFunctionCall (calls inlined; the 2^N branch structure survives at all opt levels).
- `-dump-ir-before/after specializeResourceUsage`: before = 1 call to samplePair; after = 4 cloned `samplePairN` variants x 4 sampler combos = 16 calls. Blowup is inside `specializeResourceSelections` (run by the specializeResourceUsage fixpoint).
- Workaround (reported by author, consistent with mechanism): move the call into each arm of the `if`.

## Codebase digest (file:line pointers)
- Pass: `specializeResourceSelections` — source/slang/ir-passes/slang-ir-specialize-resource-selections.cpp (entry :1762); invoked per fixpoint round in slang-ir-specialize-resources.cpp:1556-1579 (`specializeResourceUsage`), dispatched from slang-emit.cpp:2266 (Khronos targets only).
- Blowup site: `emitConsumer` — slang-ir-specialize-resource-selections.cpp:1435. Recurses one resource argument per level; documented at :1442-1447: "A retained call with four independently selected two-way sampler arguments produces 16 call copies before simplification, even with only two roots shared by all arguments." — the exact issue scenario, known to the authors.
- Header non-goal: slang-ir-specialize-resource-selections.h:18-19 — "This pass does not cap combinations ... Independent resource choices can multiply both analysis work and generated code."
- Existing correlation handling is narrow: :1466-1480 dispatches a combined pair on the original condition only when its selector is an IRSelect with two constant arms; :945-969 `emitValueSelect` folds nested same-condition scalar selects ("arise when a texture and sampler are both chosen using c"). Neither generalizes to separate consumer arguments.
- Origin condition NOT retained for block-parameter (phi) selections (DeepWiki-confirmed): multi-recipe block params get a fresh bool/int selector; `ResourceSelectionValue` has `selector` but no origin-condition field; no grouping keyed by shared condition.
- Origin of the pass: #14358 "Legalize resource selections across independent bindings" (0fc069e94); recent fixes #14649 (crash, 183eb93d1), #14342 eliminateUndefinedOpaqueHandles. #14076 `__assumeValidResourceOperands` = spirv_asm opt-in qualifier used by hlsl.meta.slang texture intrinsics — adjacent machinery, not a fix path here.
- Tests: tests/spirv/resource-selection-*.slang family (undefined-fields uses SAME-COUNT-1 / CHOSEN-COUNT-4 OpFunctionCall style; call-locations + control-flow-diagnostics assert E56020/E56021 conditional-execution warnings). Caution: CHOSEN-COUNT-4 in resource-selection-undefined-fields.slang may enshrine product behavior — audit before changing counts. tests/diagnostics/opaque-local-resource-select-hlsl.slang (#10526).

## Candidate approaches
### Approach A: correlation-aware joint dispatch (recommended)
- Where: analysis phase + `emitConsumer` (slang-ir-specialize-resource-selections.cpp:1435; extends :1466-1480).
- Behaviour delta: record the origin branch condition for each two-alternative selection (IRSelect condition, or the if/else condition feeding a block-param merge) during analysis; in emitConsumer, group arguments sharing one origin condition and dispatch the group under a single branch with consistent per-arm recipe mapping. Same-condition selections (the common real-world case) produce 2 call sites instead of 2^N; genuinely independent selections still product.
- Tradeoffs: principled, producer-side fix (matches "fix the phase that made the wrong shape"); generalizes an already-documented special case. Needs new provenance tracking through selector/payload replacement; partial-correlation subsets (k of N args share a condition) need grouping care; cycles/loops in selection graphs must stay on the product path.
- Risk: medium — existing resource-selection-* tests assert exact OpFunctionCall counts (some may encode the product); interplay with same-array optimization and E56020/E56021 warnings must be preserved.

### Approach B: fold nested same-condition branches in a later IR simplification
- Where: generic IR simplify/cleanup pass (not the selection pass).
- Behaviour delta: `if c { if c {A} else {B} } else { if c {C} else {D} }` collapses; output shrinks post-hoc.
- Tradeoffs: small and generic, but only when the nested conditions are provably the same SSA value; does NOT fix the pass's own 2^N analysis/emit compile-time cost; the 15 surviving branches at default opt show current simplification can't recover this (selectors are distinct generated bools per value).
- Risk: wider blast radius for a partial fix.

### Approach C: cap combinations + diagnostic
- Where: header-documented non-goal (:18-19) — add a combination budget and emit a diagnostic advising the manual workaround.
- Behaviour delta: turns blowup into an error with guidance. Not a fix; mitigation only.

## Recommended path
Approach A — correlation-aware joint dispatch in specializeResourceSelections.
- Hypothesis: emitConsumer's per-argument recursion (line 1435) builds the full 2^N product; selections driven by one condition must be dispatched jointly.
- Suspected files: source/slang/ir-passes/slang-ir-specialize-resource-selections.cpp:1435 (emitConsumer), :1466-1480 (narrow correlation case to generalize), analysis/replacement where block-param selectors are minted (~:925-969 neighborhood; ResourceSelectionValue).
- Repro command: `build/Release/bin/slangc repro.slang -target spirv-asm -O0` then count OpFunctionCall (16) / OpBranchConditional (15); scratch file at /workspace/agent/scratch/repro-15011/repro.slang.
- Acceptance criteria: issue repro yields 1 conditional branch + 2 OpFunctionCall at -O0; tests/spirv/resource-selection-* suite passes (updating any expectations that encoded the product, with justification); no new E56020/E56021 for the repro; same-array optimization tests unaffected.
- Size: ~100-200 changed lines + tests → plan as a stack: PR1 = origin-condition tracking + joint dispatch for the all-arguments-share-one-condition case (covers the issue); PR2 = partial-correlation grouping if PR1 review wants it. Test lines don't count toward the bound.

## Sources
- Local: slang-ir-specialize-resource-selections.cpp (header docs :25-121, :109-113; emitConsumer :1435-1561; emitValueSelect :945-969), slang-ir-specialize-resources.cpp:1556-1579, slang-emit.cpp:2264-2266, header :8-27.
- DeepWiki: Cartesian-product confirmation + no origin-condition retention for block-param selections (searches 06803e9c / 7526f1a2).
- Git history: 0fc069e94 (#14358), 183eb93d1 (#14649), 42a3ad750 (#14342).
- Related issues: #14101 (closed; made independent-binding selection legal at all), #10526 (E56004 family, HLSL), #14076/#14342 (undefined opaque handles).
- Recall: /workspace/shared/wiki/concepts/slang-backends-spirv-emit-and-legalization-defects.md, slang-compiler-ir-phis-and-global-value-placement.md, review-pr-slang-review-lenses.md (clone-specialize, never inlineCall).
