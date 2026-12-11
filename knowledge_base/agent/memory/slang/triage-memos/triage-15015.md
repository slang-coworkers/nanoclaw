---
type: triage
---
# Triage: shader-slang/slang#15015 — SPIR-V: GetDimensions returns the wrong structured-buffer stride
Date: 2026-12-10 | bug | Severity: high | Priority: P2 | Component: target-emit (SPIR-V) | Duplicate: no

## What's broken
On SPIR-V, `GetDimensions(count, stride)` on a structured buffer returns a `stride` that disagrees
with the buffer's own `ArrayStride` decoration. Two variants:
- `ConsumeStructuredBuffer<float3>`: reports 12, but `%_runtimearr_v3float ArrayStride 16`.
- `StructuredBuffer<float3, ScalarDataLayout>`: reports 16, but its runtime array is `ArrayStride 12`.

## Repro (verified on top-of-tree master 2c614dec6, Release slangc rebuilt 2026-12-10)
Repro file: /workspace/agent/scratch/repro-15015/repro.slang (verbatim from issue).
- `slangc repro.slang -target spirv-asm -DCONSUME` → `OpCompositeConstruct %v2uint %83 %uint_12`
  while `OpDecorate %_runtimearr_v3float ArrayStride 16`. REPRODUCED.
- `slangc repro.slang -target spirv-asm` → result vector `(%uint_16, %uint_16, ...)` while the
  ScalarDataLayout buffer's array `%_runtimearr_v3float_0` is `ArrayStride 12`. REPRODUCED.
(Note: scalar variant alone may print 12/12 — the bug is last-query-wins order-dependent, so the
reporter's two-buffer file is needed to see the plain variant fail.)

## Codebase digest (all paths verified on 2c614dec6)
- `source/slang/emission/slang-emit-spirv.cpp:9276-9306` — `emitStructuredBufferGetDimensions`:
  count = OpArrayLength; stride = `align(size, alignment)` read from the FIRST
  `IRSizeAndAlignmentDecoration` on the runtime-array element type (9297-9300).
- `source/slang/ir/slang-ir-layout.cpp:583-619` — `getSizeAndAlignment` caches ONE
  `SizeAndAlignmentDecoration` PER layout rule on the shared deduplicated element type; the
  decoration stores its `ruleName` (Natural vs Std430). float3: Natural (12,4)→12, Std430 (12,16)→16.
- `source/slang/ir/slang-ir.cpp` `addDecoration` inserts at head → unkeyed `findDecoration` returns
  whichever rule was queried LAST (pass/emission-order dependent). Natural decorations get cached by
  unrelated paths (debug info `getNaturalSizeAndAlignment`, append/consume synthesized bodies).
- The `ArrayStride` decoration source: `getArrayElementStrideValue` (slang-emit-spirv.cpp:2027-2044)
  prefers `arrayType->getArrayStride()` — the explicit stride operand stamped by
  `lowerBufferElementTypeToStorageType` (source/slang/ir-passes/slang-ir-lower-buffer-element-type.cpp:750-756
  sized, 775-782 unsized) using the BUFFER'S OWN layout rule. So decoration and GetDimensions read
  two different sources → the disagreement.
- `ScalarDataLayout`: hlsl.meta.slang:60-63 → `kIROp_ScalarBufferLayoutType` → Natural rules
  (slang-ir-layout.cpp:1058-1059).
- Append/Consume pass (`source/slang/ir-passes/slang-ir-lower-append-consume-structured-buffer.cpp:301-314`)
  rewrites GetDimensions into a call re-emitting `kIROp_StructuredBufferGetDimensions` on an inner
  `RWStructuredBuffer<T,L>` preserving L; pre-caches a Std430 SizeAndAlignment at :53-57.
- Same first-decoration ambiguity previously bit member `Offset` — fixed in #10964 with a non-Natural
  heuristic + TODO at slang-emit-spirv.cpp:1959-1967; keyed lookup `findSizeAndAlignmentDecorationForLayout`
  exists at slang-ir-layout.cpp:567-581. The GetDimensions path was never fixed.
- Existing tests only cover stride 4/8 (`tests/cross-compile/get-dimensions-stride{,-struct}.slang`)
  where Natural≡Std430; `tests/spirv/scalar-structured-buffer.slang` has no GetDimensions. No test
  covers the 12-vs-16 split.

## Candidate approaches
### Approach A (recommended): read the array's explicit stride operand in the emitter
- Where: `emitStructuredBufferGetDimensions`, slang-emit-spirv.cpp:9297-9300 → use
  `getArrayElementStrideValue(arrayType, <rules>)` (2027-2044), which prefers the explicit
  `arrayType->getArrayStride()` operand; keep the decoration path as fallback when no explicit stride.
- Behaviour delta: GetDimensions stride becomes, by construction, the same value the ArrayStride
  decoration emits — both variants agree (16/16 consume, 16/16 + 12/12 plain).
- Tradeoffs: tiny (~5-15 lines); relies on the stamped operand being present — it is when
  `lowerToPhysicalType` (true for StorageBuffer); fallback preserved. Single source of truth.
- Risk: low. Needs the right `IRTypeLayoutRules*` for the fallback; emitter already has patterns for this.

### Approach B: layout-keyed decoration lookup in the emitter
- Where: same site, but recover the buffer's layout rule from the buffer type
  (`getTypeLayoutRuleNameFromOp`, slang-ir-layout.cpp:1058-1059) and call
  `findSizeAndAlignmentDecorationForLayout(elementType, ruleName)` (slang-ir-layout.cpp:567-581).
- Behaviour delta: same correctness, but keeps two sources of truth that can re-diverge; more
  plumbing (recover L from the buffer type at emission).
- Risk: medium-low; ~20-40 lines.

### Approach C (root-of-root, follow-up refactor — not this fix)
Make every consumer use layout-keyed decoration lookup and drop unkeyed
`findDecoration<IRSizeAndAlignmentDecoration>` (the #10964 TODO). Wide blast radius; audit needed.

## Recommended path
Approach A — fastest correct fix that cannot regress the adjacent surface, because the GetDimensions
stride and the ArrayStride decoration then share one source of truth (the stamped stride operand).
Repro: see above. Accept when: both variants emit agreeing strides (16 consume; 16 default + 12
scalar), plus new regression test (e.g. tests/spirv/get-dimensions-stride-layout.slang) with
filecheck on the stride constants AND ArrayStride decorations, covering default, ScalarDataLayout,
and ConsumeStructuredBuffer; existing tests/cross-compile/get-dimensions-stride*.slang still pass.
Size: ~5-15 changed lines excluding tests — no stack.

## Sources
- Local code verification on 2c614dec6 (paths/lines above; emitter and layout files restructured
  under source/slang/emission/, source/slang/ir/, source/slang/ir-passes/).
- DeepWiki: GetDimensions → kIROp_StructuredBufferGetDimensions; ArrayStride = element size rounded
  to array layout alignment (scalar 12 vs default 16 for float3) — consistent with local findings.
- Related: #13603 (same 12-vs-16 family, BAB Load path — different surface, NOT a dupe), #10964
  (same ambiguity precedent, member Offset), #14045 (GetDimensions pass gate), #12698 (pointer ArrayStride).
- Prior fleet wiki: slang-misc-byteaddressbuffer-alignment concept page.
