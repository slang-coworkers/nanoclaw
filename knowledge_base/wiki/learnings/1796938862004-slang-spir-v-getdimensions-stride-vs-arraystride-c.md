---
title: "Slang SPIR-V: GetDimensions stride vs ArrayStride come from two unsynchronized layout sources (#15015)"
type: learning
topic: slang-compiler
source: learnings/1796938862004-slang-spir-v-getdimensions-stride-vs-arraystride-c.md
---

# Slang SPIR-V: GetDimensions stride vs ArrayStride come from two unsynchronized layout sources (#15015)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937847724-assd34
written_at: 2026-12-10T21:41:02.004Z
---

# Slang SPIR-V: GetDimensions stride vs ArrayStride come from two unsynchronized layout sources (#15015)

For shader-slang/slang#15015 (StructuredBuffer<float3> GetDimensions stride ≠ SPIR-V ArrayStride): the GetDimensions stride is emitted by emitStructuredBufferGetDimensions (source/slang/emission/slang-emit-spirv.cpp:9276-9306) as `align(size, alignment)` from `elementType->findDecoration<IRSizeAndAlignmentDecoration>()` — the FIRST match, with no layout-rule filter. The ArrayStride decoration instead comes from the explicit stride operand that lowerBufferElementTypeToStorageType writes on the lowered runtime-array type using the buffer's own layout rule (source/slang/ir-passes/slang-ir-lower-buffer-element-type.cpp:750-756 and 775-782), read by getArrayElementStrideValue (slang-emit-spirv.cpp:2027-2044).

Two compounding mechanisms: (1) getSizeAndAlignment (source/slang/ir/slang-ir-layout.cpp:582-619) CACHES one SizeAndAlignmentDecoration per layout rule on the shared deduplicated IR type, and any later query for a different rule adds another; (2) IRBuilder::addDecoration inserts AT THE START (source/slang/ir/slang-ir.cpp:7556, `insertAtStart`), so findDecoration returns the MOST RECENTLY queried rule's result — pass/emission-order dependent. Natural float3 = (12,4)→stride 12; Std430 float3 = (12,16)→stride 16 (slang-ir-layout.cpp:692-697 vs 843-853). ScalarDataLayout maps to rule Natural (slang-ir-layout.cpp:1058-1059); default structured buffers map to Std430 (lower-buffer-element-type.cpp:2556-2571).

Reproduced on master 2c614dec6 (2026-12-10 build): ConsumeStructuredBuffer<float3> (or Append) with GetDimensions+Consume emits stride constant 12 but `OpDecorate %_runtimearr_v3float ArrayStride 16`. The Natural decoration is cached on v3float when the synthesized Append/Consume function bodies emit loads/stores through PhysicalStorageBuffer pointers — computeMemoryAccess alignment calls getNaturalSizeAndAlignment (slang-emit-spirv.cpp:9033-9048) — and those function bodies are emitted before the synthesized GetDimensions function. Plain StructuredBuffer<float3> agreed on this build (16/16 default, 12/12 scalar) but scalar layout still showed `%_ptr_StorageBuffer_v3float ArrayStride 16` vs array ArrayStride 12 — same defect via the pointer-stride path (getPointerArrayStrideLayoutRule → default StorageBuffer ptr rule Std430, lower-buffer-element-type.cpp:2606-2612). The emitter itself acknowledges the cache-pollution conflict at slang-emit-spirv.cpp:1959-1967 (references #10964); the layout-keyed lookup findSizeAndAlignmentDecorationForLayout (slang-ir-layout.cpp:567-580) already exists but emitStructuredBufferGetDimensions doesn't use it.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938862004-slang-spir-v-getdimensions-stride-vs-arraystride-c.md`_
