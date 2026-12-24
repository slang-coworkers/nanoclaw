---
type: triage
---
# Triage: shader-slang/slang#15056 — SPIR-V: ND arrays of resources produce invalid SPIR-V / lose descriptor bindings
Date: 2026-12-11 (revised 2026-12-24 after g-whiz's comment 8014601166, verified on master) | bug | high | P2 | target-emit (SPIR-V)

## What's broken / being requested
A resource wrapped in a 2D (nested) array is miscompiled by the SPIR-V backend. Verified variants (all on master, slangc 2026.24-2-g986e2f3d8, spirv-val SPIRV-Tools v2026.4):
1. `ParameterBlock` with 2D array of structs holding a `StructuredBuffer`: Function-scope (Private at -O0; spirv-opt PrivateToLocal at -O1+) var of 2D array of StorageBuffer *pointers*, NO DescriptorSet/Binding. Passes spirv-val; silently reads garbage at runtime.
2. Global `StructuredBuffer<uint> bufs[2][3]`: `Uniform` var of 2D pointer array → FAILS spirv-val (pointer allocation in Uniform).
3. Global AND ParameterBlock `Texture2D<float4> textures[2][2]`: `UniformConstant` var of array-of-arrays → FAILS spirv-val VUID-StandaloneSpirv-UniformConstant-04655 (Vulkan envs; plain spv1.5 accepts). Storage class and bindings are right here — only the array SHAPE is illegal.
4. `ConstantBuffer<Params> params[2][2]`: array-of-arrays of `ptr<Uniform, Params>` in `Uniform` → fails spirv-val even under spv1.5 (Logical addressing: Uniform var allocating pointers). This is #4472's case: the old `SLANG_UNEXPECTED("Constant buffer type remaining in spirv emit")` no longer fires on 2026.24.x — the blanket type-use rewrite now silently defuses the crash into invalid output.
5. 1D arrays of all the above: correct (arrayed descriptor / legal nested-free form).
HLSL output for the 2D cases is correct → SPIR-V-backend-specific.

## Repro (scratch copies in /workspace/agent/scratch-15056/: repro.slang, repro-global.slang, repro-1d.slang, texture-2d.slang, texture-2d-block.slang, cbuffer-2d.slang, nested-block.spvasm, onelevel.spvasm)
```
export LD_LIBRARY_PATH=<build2>/Release/lib   # slang-glslang needed
SLANG_RUN_SPIRV_VALIDATION=1 slangc <file>.slang -target spirv -entry computeMain -stage compute -o out.spv
# external check: build/external/spirv-tools/tools/Debug/spirv-val --target-env vulkan1.3 out.spv
```
Slang's embedded validator (SLANG_RUN_SPIRV_VALIDATION=1) catches variants 2-4 (Vulkan env); variant 1 passes validation and needs the binding/inspection check.

## Root cause (verified by direct source reads + output dumps)
`SPIRVLegalizationContext::processGlobalParam` (`source/slang/ir-passes/slang-ir-spirv-legalize.cpp:510`) strips EXACTLY ONE array level (:523-529) before matching the leaf (:558 cbuffer/paramblock, :627 structured buffer, :650 GLSL SSBO). For `array<array<Leaf,3>,2>` the element after one unwrap is still an array, so NO leaf branch fires. Cascade:
1. The leaf is never lowered (no Block struct for buffers, no proper cbuffer handling) and `needLoad` stays true.
2. `getGlobalParamAddressSpace` (:813-856): VarLayout with DescriptorTableSlot(→Uniform :775-777) AND SubElementRegisterSpace(→Generic via default :807) hits the "PushConstants exception" at :850-851 → Generic → ThreadLocal (:531-535) → Private (emit map slang-emit-spirv.cpp:1616-1617); `emitVarLayout` (:3591-3653) then drops Binding/DescriptorSet (isBindingAllowed(Private)=false, :3190-3201). Global-only layouts have just DescriptorTableSlot → Uniform. (This clobber is moot whenever a leaf branch fires, because :630 overrides the address space.)
3. The blanket module-level type-USE replacement at :2996-3030 rewrites surviving resource leaves to raw pointer types → the 2D array becomes array-of-arrays-of-pointers (variants 1, 2, 4).
4. Textures take the isSpirvUniformConstantType path (:546-549, predicate recurses :462-463) → right storage class and bindings, but the nested OpTypeArray itself violates 04655 for Vulkan envs (variant 3).

## The Vulkan one-array-level constraint (verified 2026-12-24, external spirv-tools v2026.4)
- `StorageBuffer` var of `arr<arr<Block,2>,2>`: REJECTED for vulkan1.2/1.3 (VUID-StandaloneSpirv-Uniform-06807: "must be typed as OpTypeStruct, or an array of this type" — exactly ONE array level), ACCEPTED for spv1.5. One-level `arr<Block,4>`: PASSES vulkan1.2.
- `UniformConstant` var of array-of-arrays of OpTypeImage: REJECTED (04655) for Vulkan envs, accepted spv1.5.
So ANY fix that keeps nested array types around resource leaves — including re-wrapping every level — emits spirv-val-REJECTED code for Vulkan. This kills Approach A as a fix for Vulkan targets (it would only work for non-Vulkan spv1.5+ environments).

## Candidate approaches
### Approach A: recurse the array unwrap/re-wrap in processGlobalParam (DEMOTE — insufficient for Vulkan)
- Would emit `ptr<StorageBuffer, arr<arr<BlockStruct,3>,2>>` — exactly the 06807-rejected shape. Only valid where Vulkan envs are not used. Not the fix.
### Approach B: flatten ND resource arrays to 1D with combined indices (RECOMMENDED — csyonghe's #4472 suggestion, confirmed by g-whiz's 06807 experiment)
- Where: SPIR-V legalization, `source/slang/ir-passes/slang-ir-spirv-legalize.cpp` — either inside `processGlobalParam` (extend :523-529 to walk ALL array levels, flatten to `array<Leaf, M*N>` keeping per-level counts, run the existing leaf branches on the leaf) or a dedicated pre-pass over global params. Must ALSO rewrite use sites: a nested `getElement(getElement(p, i), j)` chain becomes `getElement(p, i*InnerN + j)` (combined linear index; the existing :689+ getElement→getElementPtr rewrite then applies on the flattened 1D form).
- Coverage: ALL resource leaf kinds — structured buffers (Block/StorageBuffer), textures+sampler (UniformConstant, 04655), ConstantBuffer/ParameterBlock elements (Uniform Block). HLSL output must stay untouched (it is already correct) → keep the flatten SPIR-V-target-scoped.
- Behaviour delta: ND resource arrays emit ONE legal 1D arrayed descriptor (matches layout: slang-type-layout.cpp:5295-5360 already assigns one binding range with count multiplied across dims — a 1D array of M*N is exactly what layout models).
- Tradeoffs: use-site index rewrite is the real work; needs care with non-uniform indices (combined index preserves descriptor-indexing semantics), unsized arrays (RuntimeArray must remain outermost — inner dims are always sized), and the textures path (which currently keeps bindings; only the type shape changes).
- Risk: medium. Estimate: ~100-200 changed lines + tests; over ~100 → suggest a stack (Step 1: structured buffers incl. the ParameterBlock binding-drop cascade; Step 2: textures/ConstantBuffer shapes + 04655).
### Approach C: emit multiple bindings / split the array
- Rejected: layout already models ND resource arrays as ONE binding range with multiplied count.

## Recommended path (solution brief — REVISED)
- Mechanism (verified): single-level unwrap in processGlobalParam (:523-529) skips every leaf branch for ND arrays → pointer-array + lost binding (buffers), illegal nested-array shape (textures, and any future re-wrap). Independently, Vulkan envs cap arrays around Block/struct/opaque types at ONE level (06807/04655, verified with hand-assembled modules) → flatten is REQUIRED, not optional.
- Suspected files: source/slang/ir-passes/slang-ir-spirv-legalize.cpp:510-704 (primary; :2996-3030 blanket rewrite explains the pointer shapes), slang-emit-spirv.cpp:3190-3201/3591-3653 (symptom), slang-type-layout.cpp:5295-5360 (no change; already one range × count).
- Repro command: see above; expected after fix: `%block_elems_buf = OpVariable %_ptr_StorageBuffer__arr_StructuredBuffer_int_6 StorageBuffer ; Binding 1, DescriptorSet 1` (flattened 1D), textures `%_ptr_UniformConstant__arr_Image_4 UniformConstant`, cbuffer as 1D arrayed Block or per-element Blocks per existing 1D semantics.
- Acceptance criteria: ND arrays of structured buffers / textures / ConstantBuffers — global scope AND inside ParameterBlock — emit legal 1D arrayed descriptors with correct bindings; `spirv-val --target-env vulkan1.3` (and slang embedded validation) passes; HLSL output unchanged; new regression tests under tests/spirv/ (buffer-2D, texture-2D global+block, cbuffer-2D).
- Recommended: Approach B (flatten to 1D + combined indices, SPIR-V-scoped). Deciding experiments already run (06807/04655 hand-assembled + real repros).
- Alternatives + risks: Approach A insufficient (06807); Approach C rejected (layout). Risks: use-site rewrite completeness (all getElement chains into the array), unsized inner dims (must stay outermost), non-uniform index semantics.

## Classification / routing
- bug / high / P2 / target-emit (SPIR-V). Duplicates: none. Related: #4472 (OPEN — ConstantBuffer[2][2]; csyonghe's flatten suggestion; old assert now silent miscompile), #9062 (OPEN — autodiff struct-field blindness, same defect CLASS), tests/cross-compile/func-resource-param-array.slang:21-29 (documents the buffer-2D gap).
- Reproduced on master → `reproduced` label applied (2026-12-11). Not a regression (long-standing) → no `regression` label. Issue Type already Bug.
- No fix request on the chain (re-checked 2026-12-24: no bot-fix label, no bot mention) → parked; triage comment updated 2026-12-24 (delta comment, g-whiz findings verified).

## Sources
- g-whiz comment 8014601166 (verified on master 2026-12-24: 04655 textures global+ParameterBlock, ConstantBuffer pointer-array, 06807 hand-assembled nested Block arrays).
- Local reads: slang-ir-spirv-legalize.cpp:505-704, 770-859; spirv-val/spirv-as runs (SPIRV-Tools v2026.4) on nested-block.spvasm/onelevel.spvasm + real repros.
- #4472 (csyonghe's flatten suggestion), #9062 shared learning (defect class).
- DeepWiki: asked 2 focused questions (2026-12-11); its index lacks these functions — local code authoritative.
