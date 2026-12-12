---
type: triage
---
# Triage: shader-slang/slang#15056 — SPIR-V: 2D arrays of resources lose their descriptor bindings (or produce invalid SPIR-V)
Date: 2026-12-11 | bug | high | P2 | target-emit (SPIR-V)

## What's broken / being requested
A resource wrapped in a 2D (nested) array is miscompiled by the SPIR-V backend:
- Inside `ParameterBlock` (2D array of structs holding a resource): emitted as a Function-scope (Private at -O0; spirv-opt PrivateToLocal makes it Function at -O1+) variable of a 2D array of StorageBuffer *pointers*, with NO DescriptorSet/Binding. Passes spirv-val; silently reads garbage at runtime.
- Global scope (`StructuredBuffer<uint> bufs[2][3];`): emitted as `Uniform` variable of 2D pointer array → FAILS spirv-val ("variables that allocate pointers must be in Function or Private").
- 1D control (`Elem elems[6]`): correct arrayed descriptor `%_ptr_StorageBuffer__arr_StructuredBuffer_int_6 StorageBuffer`, Binding 1 / DescriptorSet 1 / NonWritable.
- HLSL output for the 2D case is correct → SPIR-V-backend-specific.

## Repro (verified on master ebe6eec94-ish; build2/Release slangc 2026.24-2-g986e2f3d8 — binary 1 commit behind HEAD, delta commit is unrelated msad4 fix; build/ dir broken: stale slang-bootstrap segfaults)
```
export LD_LIBRARY_PATH=<build2>/Release/lib   # slang-glslang needed for spirv-asm/dis
SLANG_RUN_SPIRV_VALIDATION=1 slangc repro.slang -target spirv-asm -entry computeMain -stage compute -o out.spvasm
```
Issue's repro reproduces verbatim; scratch copies in /workspace/agent/scratch-15056/ (repro.slang, repro-global.slang, repro-1d.slang).

## Root cause (verified by direct source reads)
`SPIRVLegalizationContext::processGlobalParam` (`source/slang/ir-passes/slang-ir-spirv-legalize.cpp:510`) strips EXACTLY ONE array level: `as<IRArrayTypeBase>(inst->getDataType())` (:523), `innerType = arrayType->getElementType()` (:528). The structured-buffer leaf branch `as<IRHLSLStructuredBufferTypeBase>(innerType)` (:627) therefore never fires for `array<array<SB,3>,2>` (after one unwrap innerType is still `SB[3]`). Cascade:
1. The buffer leaf never goes through `lowerStructuredBufferType` (:629, def :126) → no Block-struct, no StorageBuffer override (:630), needLoad stays true.
2. `getGlobalParamAddressSpace` (:813): the param's VarLayout carries DescriptorTableSlot(→Uniform, :775-777) AND SubElementRegisterSpace(→Generic via default: :807); the "PushConstants exception" at :850-851 clobbers Uniform→Generic → processGlobalParam keeps ThreadLocal (:531-535) → emitted as Private (slang-emit-spirv.cpp:1616-1617). Global-scope variant has only DescriptorTableSlot → Uniform → spirv-val failure. (This clobber is moot for 1D because :630 overrides the address space; it only bites BECAUSE :627 was skipped.)
3. `emitVarLayout` (slang-emit-spirv.cpp:3591-3653) drops Binding/DescriptorSet because `isBindingAllowed(Private)` is false (:3190-3201).
4. The surviving module-level `StructuredBuffer<uint>` type is later rewritten to `ptr<StorageBuffer, loweredStruct>` by the blanket type-USE replacement at :2996-3030 (`t->replaceUsesWith(builder.getPtrType(...))` :3025-3029) → the unclaimed 2D array type becomes a 2D array of pointers.

Upstream is fine with nesting: layout assigns ONE DescriptorTableSlot range with multiplied count for ND arrays (`_createArrayTypeLayout`, slang-type-layout.cpp:5295-5360, count multiply :5352); `isSpirvUniformConstantType` (:462-463) and the type-legalization array branch (slang-legalize-types.cpp:1593-1611) DO recurse all array levels — only processGlobalParam doesn't.

Known-long-standing: tests/cross-compile/func-resource-param-array.slang:21-29 documents this exact gap for global `RWStructuredBuffer<int> c[4][3]` ("yet another legalization step that Slang should perform... For now we are fine with generating invalid SPIR-V"). NOT a regression.

## Candidate approaches
### Approach A: recurse the array unwrap/re-wrap in processGlobalParam (RECOMMENDED)
- Where: slang-ir-spirv-legalize.cpp:510-704 (unwrap :523-529, leaf branches :558/627/650, re-wrap :667-676, getElement→getElementPtr use-rewrite :689+).
- Behaviour delta: collect ALL nested array levels (op + element count per level), unwrap to leaf, run the existing leaf branches (structured buffer → Block struct + StorageBuffer :627-648, cbuffer/paramblock :558-625, etc.), re-wrap every level inside-out. Result: single arrayed descriptor `ptr<StorageBuffer, arr<arr<BlockStruct,3>,2>>` with the existing VarLayout → Binding/DescriptorSet emitted normally (matches how GLSL compiles `sampler2D tex[2][3]` — one binding, descriptorCount=6; legal SPIR-V).
- Tradeoffs: target-scoped (SPIR-V only), reuses all existing leaf logic; must verify the :689+ use-rewrite handles nested `getElement(getElement(p,i),j)` chains (only direct getElement users of the param are rewritten; outer getElement then operates on a ptr — check whether it needs getElementPtr too). Textures/samplers already work via the isSpirvUniformConstantType recursion — must not regress.
- Risk: medium-low. Edge cases: unsized inner arrays (RuntimeArray), mixed array-of-cbuffer nesting.
### Approach B: flatten ND resource arrays to 1D in resource type legalization
- Where: slang-legalize-types.cpp:1593-1611 array branch; rewrite `arr<arr<R,3>,2>` → `arr<R,6>` and index chains `a[i][j]` → `a[i*3+j]` at use sites.
- Tradeoffs: fixes all targets at once but touches cross-target legalization and every index expression; much wider blast radius. SPIR-V doesn't need the flatten (nested arrays under one binding are legal).
- Risk: medium-high.
### Approach C: emit multiple bindings / split the array
- Rejected: layout already models ND resource arrays as ONE binding range with multiplied count; no flattening to binding ranges exists or is needed.

## Recommended path (solution brief)
- Hypothesis: single-level array unwrap in processGlobalParam (:523-529) skips the structured-buffer leaf branch (:627) for ND arrays → pointer-array + lost binding cascade above.
- Suspected files: source/slang/ir-passes/slang-ir-spirv-legalize.cpp:510-704 (primary); :813-856 (secondary, becomes moot); source/slang/emission/slang-emit-spirv.cpp:3591-3653 (symptom only, no change).
- Repro command: see Repro above; expected after fix: `%block_elems_buf = OpVariable %_ptr_StorageBuffer__arr__arr_StructuredBuffer_int_3_int_2 StorageBuffer ; Binding 1, DescriptorSet 1`, spirv-val clean for global `bufs[2][3]` too.
- Acceptance criteria: 2D+ arrays of structured buffers (global scope AND inside ParameterBlock) emit a single arrayed-descriptor variable with correct Binding/DescriptorSet; `SLANG_RUN_SPIRV_VALIDATION=1` passes; HLSL output unchanged; new regression tests under tests/spirv/ (ParameterBlock 2D, global 2D, plus the existing func-resource-param-array.slang:21-29 gap note can be revisited).
- Recommended: Approach A — fastest correct fix at the owning pass; no ABI/public change; ~40-80 changed lines + tests (under 100, no stack).
- Alternatives + risks: see above.

## Classification / routing
- bug / high / P2 / target-emit (SPIR-V). Duplicates: none found. Related: #9062 (OPEN — autodiff variant of resource-legalization structural blindness, different shape: struct-field blindness vs single-level-array blindness), #13022 (descriptor-heap ConstantBuffer w/ array of struct), tests/cross-compile/func-resource-param-array.slang:21-29 (documents this gap).
- Reproduced on master → `reproduced` label applied. Not a regression (long-standing, documented) → no `regression` label. Issue Type already Bug.
- No fix request on the chain → posted triage with "bot-fix label / @nv-slang-bot fix" call-to-action; parked, no handoff.

## Sources
- Local reads: slang-ir-spirv-legalize.cpp:505-704, 770-859 (verified inline); subagent digests for :126-211, :2996-3030, slang-legalize-types.cpp:1593-1611, slang-type-layout.cpp:5295-5360, slang-emit-spirv.cpp:1609-1674/3190-3201/3591-3653/4049-4108.
- Shared learning: slang#9062 (wiki/learnings/1783524098198) — same defect CLASS (resource-legalization shape blindness), different shape.
- DeepWiki: asked 2 focused questions; its index lacks these functions — no useful output, local code authoritative.
