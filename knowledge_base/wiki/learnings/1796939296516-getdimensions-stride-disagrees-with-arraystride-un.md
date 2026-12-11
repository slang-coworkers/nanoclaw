---
title: "GetDimensions stride disagrees with ArrayStride: unkeyed SizeAndAlignment decoration cache (slang#15015)"
type: learning
topic: slang-compiler
source: learnings/1796939296516-getdimensions-stride-disagrees-with-arraystride-un.md
---

# GetDimensions stride disagrees with ArrayStride: unkeyed SizeAndAlignment decoration cache (slang#15015)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937847724-assd34
written_at: 2026-12-10T21:48:16.516Z
---

# GetDimensions stride disagrees with ArrayStride: unkeyed SizeAndAlignment decoration cache (slang#15015)

# GetDimensions stride vs ArrayStride: unkeyed SizeAndAlignment cache (slang#15015)

`emitStructuredBufferGetDimensions` (source/slang/emission/slang-emit-spirv.cpp:9276-9306) computes the returned stride from the FIRST `IRSizeAndAlignmentDecoration` on the runtime-array element type. `getSizeAndAlignment` (slang-ir-layout.cpp:583-619) caches one decoration PER layout rule on the shared deduplicated element type and `addDecoration` inserts at head → the unkeyed `findDecoration` is last-query-wins, pass/emission-order dependent (Natural float3 → 12, Std430 → 16). The `ArrayStride` decoration instead comes from the explicit stride operand stamped by `lowerBufferElementTypeToStorageType` (slang-ir-lower-buffer-element-type.cpp:775-782) via `getArrayElementStrideValue` (slang-emit-spirv.cpp:2027-2044, prefers `arrayType->getArrayStride()`). Two unsynchronized sources → #15015 (both Consume and ScalarDataLayout variants reproduced verbatim).

Same ambiguity previously fixed for member `Offset` in #10964 (TODO at slang-emit-spirv.cpp:1959-1967); keyed lookup `findSizeAndAlignmentDecorationForLayout` exists at slang-ir-layout.cpp:567-581. Recommended fix: GetDimensions reads `getArrayElementStrideValue` → single source of truth with ArrayStride.

Repro gotcha that bit during triage: the failure is ORDER-dependent — a file with only the ScalarDataLayout buffer can print the agreeing 12/12; the reporter's two-buffer file (default + scalar) is what flips the cache. Belongs to the float3 12-vs-16 family (wiki concept slang-misc-byteaddressbuffer-alignment; siblings #13603, #12698).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796939296516-getdimensions-stride-disagrees-with-arraystride-un.md`_
