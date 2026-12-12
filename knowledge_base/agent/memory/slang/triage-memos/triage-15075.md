---
type: triage
---
# Triage: shader-slang/slang#15075 — `-reflection-json` ignores explicit `ScalarDataLayout` on `RWStructuredBuffer` while SPIR-V respects it
Date: 2026-12-12 | bug | medium | P2 | frontend (layout-and-binding / reflection)

## What's broken
`RWStructuredBuffer<S, ScalarDataLayout>`: SPIR-V emit honors the explicit layout (scalar: `b` offset 4, ArrayStride 16), but `-reflection-json` (and the whole front-end AST `TypeLayout` used for binding/reflection) reports std430 (`b` offset 16, struct size 32, align 16). Reproduced on master 2026-12-11 build (Release, Linux, `-target spirv-asm -reflection-json`). Control run without `ScalarDataLayout` yields byte-identical JSON — the AST path never reads the second template arg. Severity medium: silent CPU/GPU struct mismatch for tooling that generates CPU-side structs from reflection (reporter's JetBrains plugin case).

## Repro
```
/workspace/agent/slang/build/Release/bin/slangc layout.slang -target spirv-asm -reflection-json layout.json -o layout.spv-asm
```
layout.slang in issue body. JSON: parameters[0].type.resultType → b offset 16, sizes[0] {value 32, alignment 16}. SPIR-V: OpMemberDecorate Offset 4, ArrayStride 16. Files kept at /workspace/agent/scratch/repro-15075/.

## Codebase digest (file:line)
- `source/slang/layout-and-binding/slang-type-layout.cpp:4539-4551` `createStructuredBufferTypeLayout` picks rules at :4547 via `getStructuredBufferRules(CompilerOptionSet&)` — **no buffer-type param, drops the DataLayout arg**.
- `slang-type-layout.cpp:2164-2175` `GLSLLayoutRulesFamilyImpl::getStructuredBufferRules` unconditionally returns `kGLSLStructuredBufferLayoutRulesImpl_` (std430, :1929); consults only global options (`shouldUseScalarLayout` etc.).
- Contrast (the working pattern): `GLSLLayoutRulesFamilyImpl::getConstantBufferRules(CompilerOptionSet&, Type* containerType)` :2039-2078 switches on `cbufferType->getLayoutType()->astNodeType` → `ScalarDataLayoutType` → `kScalarLayoutRulesImpl_`.
- `source/slang/ast/slang-syntax.cpp:1179-1182` `UniformParameterGroupType::getLayoutType()` = `as<Type>(getGenericArg(getDeclRef(), 1))` — structured buffers need the same accessor; `HLSLStructuredBufferTypeBase` (`source/slang/ast/slang-ast-type.h:370`) keeps L only as generic substitution arg 1 (declared `hlsl.meta.slang:6692`).
- IR path (correct, do not touch): `source/slang/ir-passes/slang-ir-lower-buffer-element-type.cpp:2490,2515-2519` `getTypeLayoutRuleNameForBuffer` reads `getDataLayout()`, maps `kIROp_ScalarBufferLayoutType` → Natural via `slang-ir-layout.cpp:1045-1059`; SPIR-V emit reads the tagged decorations (`slang-emit-spirv.cpp:1959-1997,7193`).
- `source/slang/slang-reflection-json.cpp:1076-1145` is an innocent serializer of the front-end `TypeLayout`.
- 9 rules families implement the `getStructuredBufferRules` virtual (`slang-type-layout.h:1497`; impls :1380-1557, :2164, :2211, :2322, :2443, :2518, :2590, :2824, :2961); call sites :3074, :4392, :4547.
- Architecture note (DeepWiki): ProgramLayout = front-end AST layout is the source of truth, transcribed one-way into layout IR; reflection is *meant* to consume AST layout. So the fix belongs in the AST rules selection, not in making reflection read IR decorations.

## Candidate approaches
### A (recommended): mirror the ConstantBuffer pattern for structured buffers
- Where: `slang-type-layout.h:1497` + 9 impls; GLSL impl :2164; `createStructuredBufferTypeLayout` :4547; new `HLSLStructuredBufferTypeBase::getLayoutType()` accessor (pattern at slang-syntax.cpp:1179).
- Behaviour delta: `getStructuredBufferRules(CompilerOptionSet&, Type* containerType)`; GLSL impl switches on the buffer's layout arg (`ScalarDataLayoutType` → `kScalarLayoutRulesImpl_`, `Std430DataLayoutType` → std430, Default → existing global-options behavior). Front-end layout then matches what `getTypeLayoutRuleNameForBuffer` already tells SPIR-V. Other families ignore the new param (default buffer layouts unchanged everywhere else, incl. HLSL/D3D).
- Tradeoffs: touches a virtual signature across 9 impls (mechanical, ~3 lines each); keeps one source of truth; fixes the reflection API and `-reflection-json` in one shot.
- Risk: low-medium — only buffers with an explicit non-default `L` change reflected layout, and those are exactly the ones whose emitted SPIR-V already uses the non-default rules, so reflection converges to the emitted truth. Test: new `tests/reflection/` snapshot (suite pattern: `buffer-layout.slang` + `.expected`).

### B: reflection-side — have JSON/reflector read IR layout decorations
- Rejected: violates the intended architecture (AST layout → ProgramLayout → IR is one-way; DeepWiki-confirmed); fixes only JSON, not the C reflection API or binding; creates two sources of truth for layout.

### C: unify AST and IR layout engines
- Rejected: large refactor, out of scope for this bug; the per-type override (A) is the established, incremental pattern.

## Recommended path
A. Size ~60-80 non-test lines (header virtual + 9 impls + accessor + 3 call sites) — single PR, no stack. Acceptance: new reflection test where `RWStructuredBuffer<S, ScalarDataLayout>` reflects offset 4 / size 16 / align 4, matching SPIR-V; default-layout reflection unchanged (control run identical); existing `tests/reflection/` suite green. Also fixes the sibling case `StructuredBuffer<T, L>` (same base type).

## Related (not duplicates)
#13904 (ConstantBuffer<T,ScalarDataLayout> WGSL reflection — same class of front-end/emit divergence), #13190 (reflection dedup drops data-layout markers), #13188 (reflection ignores Std430DataLayout on pointers), #14311 (D3D nested-struct layout). Family theme: reflection/front-end layout lags the IR emit path on explicit layouts.

## Sources
Local research subagents (2026-12-12, verified file:line against master); DeepWiki Q&A (rule-family architecture, ProgramLayout one-way transcription); live repro in /workspace/agent/scratch/repro-15075/.
