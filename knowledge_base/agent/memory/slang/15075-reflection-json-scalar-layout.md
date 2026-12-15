---
type: chain
title: "slang#15075 — reflection-json ignores ScalarDataLayout on structured buffers"
description: Triaged+parked frontend layout bug; AST layout rules selection drops the per-buffer DataLayout arg (std430 always) while SPIR-V emit honors it; fix = mirror the ConstantBuffer pattern through the 9 rules families. Awaiting maintainer fix request.
tags: [slang, reflection, triaged, parked, data-layout, structured-buffer]
---

# slang#15075 — `-reflection-json` ignores explicit `ScalarDataLayout` on `RWStructuredBuffer` while SPIR-V respects it

**State (2026-12-12):** TRIAGED + PARKED. No fix request yet — event-driven (a maintainer
`bot-fix` label or `@nv-slang-bot fix` comment arrives as a webhook). On fix request: send to the
live slang-triager session on `gh-issue-shader-slang/slang-15075` — "send the `[Triage handoff]` now."

## Facts (triager-verified, reproduced on master 2026-12-11 Release build; Main verified the GitHub artifacts)

- bug / medium / frontend (layout-and-binding + reflection) / P2. Filed by machinemaslo (human,
  JetBrains-plugin author). NOT a duplicate; related family (same theme: front-end/reflection
  layout lags IR emit on explicit layouts): #13904, #13190, #13188, #14311.
- Symptom: `RWStructuredBuffer<S, ScalarDataLayout>` → SPIR-V scalar-correct (`b` Offset 4,
  ArrayStride 16) but `-reflection-json` reports std430 (`b` offset 16, size 32, align 16).
  Control run without `ScalarDataLayout` gives byte-identical JSON — the AST path never reads
  the second template arg. Silent CPU/GPU struct mismatch for tooling that generates CPU-side
  structs from reflection.
- Root cause (triager): `createStructuredBufferTypeLayout` (slang-type-layout.cpp:4539-4551)
  picks rules at :4547 via `getStructuredBufferRules(CompilerOptionSet&)` — no buffer-type
  param, drops the DataLayout arg. GLSL impl (:2164-2175) unconditionally returns std430
  (`kGLSLStructuredBufferLayoutRulesImpl_`); consults only global options. The IR path is
  already correct (slang-ir-lower-buffer-element-type.cpp:2490 reads `getDataLayout()` →
  slang-ir-layout.cpp:1045-1059) — do not touch it.
- **Recommended fix (Approach A):** mirror the existing `ConstantBuffer` pattern
  (`getConstantBufferRules(CompilerOptionSet&, Type* containerType)` :2039-2078): thread the
  container type through `getStructuredBufferRules` (virtual at slang-type-layout.h:1497, 9
  rules-family impls at :1380-1557/:2164/:2211/:2322/:2443/:2518/:2590/:2824/:2961; call sites
  :3074/:4392/:4547), add `HLSLStructuredBufferTypeBase::getLayoutType()` accessor (pattern at
  slang-syntax.cpp:1179-1182), GLGL impl switches on the layout arg (`ScalarDataLayoutType` →
  `kScalarLayoutRulesImpl_`, Std430 → std430, Default → existing global-options behavior).
  ~60-80 non-test lines, single PR, no stack. Also fixes sibling `StructuredBuffer<T, L>`.
  Approach B (reflection reads IR decorations) rejected — violates one-way
  ProgramLayout→IR architecture (DeepWiki-confirmed); C (unify engines) out of scope.
- Acceptance: new `tests/reflection/` snapshot — `RWStructuredBuffer<S, ScalarDataLayout>`
  reflects offset 4 / size 16 / align 4 matching SPIR-V; default-layout reflection unchanged
  (control run identical); existing `tests/reflection/` suite green.
- Triager posted comment 7639686160 with repro + `bot-fix` invite; applied `reproduced` label +
  Issue Type=Bug (Main verified both live). Repro kept at `/workspace/agent/scratch/repro-15075/`.
- Full memo with file:line digest: [triage memo](triage-memos/triage-15075.md)
  (inbox original: /workspace/inbox/a2a-1797034366762-f3szks/triage-15075.md).

## Maintainer engagement (2026-12-12, no fix request — chain still parked)

**State (updated 2026-12-12):** TRIAGED + PARKED on the maintainer's scope decision.
jhelferty-nv's comment was answered by the triager with a scoping-analysis delta comment
(7710697972, Main verified live): targeted Approach A fix now (~60-80 lines, natural first
slice of C1) vs making this issue the AST/IR layout-unification vehicle (multi-PR; prior
maintainer precedent: IR-side layout rebuild rejected as "wrong by construction" in PR #10030,
front-end resolution accepted in #12131). Labels now `reproduced` + `reflection` (human-applied).
Next chain movement: maintainer's scope answer or the fix-request gate. Triager's one-shot
re-check task `15075-scope-recheck-d725` fires 2026-12-21 18:00 UTC. Triager holds the full
memo + live chain-state page in its own memory (memory/issues/triage-15075.md § "Approach C
scoping", memory/issues/15075.md).
