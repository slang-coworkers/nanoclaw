---
type: project
title: "#15015 SPIR-V: GetDimensions returns the wrong structured-buffer stride"
description: Chain record — GetDimensions stride read from an order-dependent per-rule SizeAndAlignment cache disagrees with the array's explicit ArrayStride operand; triaged+parked 2026-12-10, wakes on maintainer fix request
tags: [slang, spirv, structured-buffer, getdimensions, arraystride, layout, chain-record]
---

# #15015 GetDimensions wrong structured-buffer stride (TRIAGED + PARKED 12-10)

Issue (pdeayton-nv, self-assigned MEMBER — not a stand-down): on SPIR-V,
`GetDimensions(count, stride)` on a structured buffer returns a stride that
disagrees with the buffer's own `ArrayStride` decoration.
`ConsumeStructuredBuffer<float3>` reports 12 vs ArrayStride 16;
`StructuredBuffer<float3, ScalarDataLayout>` reports 16 vs ArrayStride 12.

**State 2026-12-10:** triaged and parked awaiting a maintainer fix request
(`bot-fix` label or `@nv-slang-bot fix`). Triage comment 7601583465;
`reproduced` label + Type=Bug applied. BOTH variants reproduced verbatim on
master 2c614dec6 (Release slangc rebuilt 12-10). Classification:
bug/high/target-emit (SPIR-V)/P2, duplicate: no. No fixer handoff per
policy. Full triage memo (solution brief ready to forward to slang-fixer on
a fix request): [triage memo](triage-memos/triage-15015.md).

**Mechanism (triager, traced on master):** two unsynchronized stride
sources —
- `emitStructuredBufferGetDimensions` (slang-emit-spirv.cpp:9276-9306) reads
  stride as `align(size, alignment)` from the FIRST
  `IRSizeAndAlignmentDecoration` on the shared deduplicated element type.
  `getSizeAndAlignment` (slang-ir-layout.cpp:583-619) caches ONE decoration
  PER layout rule and `addDecoration` inserts at head, so the unkeyed
  `findDecoration` is last-query-wins / emission-order dependent (Natural
  (12,4)→12 vs Std430 (12,16)→16 for float3).
- The `ArrayStride` decoration comes from `getArrayElementStrideValue`
  (slang-emit-spirv.cpp:2027-2044), which prefers the explicit stride
  operand stamped by `lowerBufferElementTypeToStorageType`
  (slang-ir-lower-buffer-element-type.cpp:775-782) using the BUFFER'S OWN
  layout rule.
- Same first-decoration ambiguity precedent: member `Offset` fixed in
  #10964 (non-Natural heuristic + TODO at slang-emit-spirv.cpp:1959-1967);
  keyed lookup `findSizeAndAlignmentDecorationForLayout` already exists at
  slang-ir-layout.cpp:567-581. GetDimensions path was never fixed.

**Recommended fix (Approach A, ~5-15 lines + test):** in
`emitStructuredBufferGetDimensions`, use the existing
`getArrayElementStrideValue(arrayType, rules)` (prefers the array's explicit
stride operand; decoration fallback) — GetDimensions and ArrayStride then
share one source of truth. Accept when both variants emit agreeing strides
(16 consume; 16 default + 12 scalar) plus a new regression test (e.g.
tests/spirv/get-dimensions-stride-layout.slang) filechecking stride
constants AND ArrayStride decorations across default / ScalarDataLayout /
Consume; existing tests/cross-compile/get-dimensions-stride*.slang must
still pass (they only cover stride 4/8 where Natural≡Std430).

**Repro gotcha:** scalar variant alone may print 12/12 — the bug is
last-query-wins order-dependent, so the reporter's two-buffer file is
needed to see the plain variant fail.

**Related (not dupes):** #13603 (same 12-vs-16 family, BAB Load path),
#10964 (same ambiguity precedent, member Offset), #14045 (GetDimensions
pass gate), #12698 (pointer ArrayStride).
