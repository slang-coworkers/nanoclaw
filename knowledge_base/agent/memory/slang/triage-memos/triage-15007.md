---
type: triage
---
# Triage: shader-slang/slang#15007 — SPIR-V: a struct used as both a block and a buffer element creates a nested `Block`
Date: 2026-12-10 | bug | medium | P2 | target-emit (SPIR-V) | duplicate: no (closest #11008, different mechanism)

## What's broken
A struct used as a `GLSLShaderStorageBuffer<T>` element AND as a `RWStructuredBuffer<T>` element emits SPIR-V where the shared storage struct `%Pair_std430` carries `OpDecorate Block` while nested as the runtime-array element inside the RWStructuredBuffer's wrapper `Block` → validator: "A Block or BufferBlock cannot be nested within another Block or BufferBlock". Fails on default SPIR-V (1.4+, `Block`) AND `-profile spirv_1_3` (`BufferBlock`, line 661 branch). `ConstantBuffer<Pair>`+`RWStructuredBuffer<Pair>` does NOT repro (std140 vs std430 storage structs differ, no sharing).

## Repro (verified on master v2026.23.1-71-g2c614dec6, exit=2)
```
SLANG_RUN_SPIRV_VALIDATION=1 slangc repro.slang -target spirv-asm -O0
# repro.slang: struct Pair{float4 a; float b;}; GLSLShaderStorageBuffer<Pair> gBlock;
#   RWStructuredBuffer<Pair> gPairs; main: gPairs[id.x].b = gBlock.b;
```

## Root cause (verified via -dump-ir)
After `lowerBufferElementTypeToStorageType`, BOTH buffer globals reference ONE shared nominal storage struct `%Pair_std430` (PhysicalType, field Offset decorations). In `legalizeSPIRV` (`SpirvLegalizeContext::processGlobalParam`, source/slang/ir-passes/slang-ir-spirv-legalize.cpp:510):
- SSBO branch (lines 649-664): `innerType = elementType` (the shared struct); line 656 `addDecorationIfNotExist(innerType, kIROp_SPIRVBlockDecoration)` — decorates the SHARED struct; global becomes ptr directly to it.
- Structured-buffer branch (lines 627-629): `lowerStructuredBufferType` (line 126) builds wrapper struct `{ unsizedArray(Pair_std430) }`, decorates WRAPPER with Block (line 204; BufferBlock at 206 pre-1.4).
Emitter emits one OpTypeStruct for Pair_std430 with Block, nested inside the wrapper Block → invalid.
Note: `lowerGLSLShaderStorageBufferObjectsToStructuredBuffers` is gated `!isKhronosTarget` (slang-emit.cpp:1193), so the SSBO type survives to spirv-legalize by design (GLSL-text emitter wants native `buffer` blocks).

## Candidate approaches
### Approach A: clone the element struct for the standalone-SSBO block role (RECOMMENDED)
- Where: slang-ir-spirv-legalize.cpp:649-664 (the `IRGLSLShaderStorageBufferType` branch of `processGlobalParam`).
- Behaviour delta: build a fresh nominal struct (same field keys/types, copy Offset/PhysicalType/SizeAndAlignment/name-hint decorations), decorate the CLONE with Block/BufferBlock, point the SSBO global's ptr type at the clone. Shared original stays undecorated for its element role.
- Models for struct construction: `lowerStructuredBufferType` (spirv-legalize.cpp:172-178); struct cloning at slang-ir-link.cpp:904.
- Tradeoffs: targeted (~50-80 lines incl. helper); blast radius = GLSL SSBO globals on SPIRV only. Optionally gate clone on "element type also used by a structured-buffer type" (use-scan) to avoid a duplicate type when unneeded — unconditional clone is simpler and harmless.
- Risk: must copy every semantics-bearing decoration (field Offsets!) or layouts diverge.
### Approach B: rewrite GLSL SSBOs to RWStructuredBuffer for SPIRV
- Where: ungate/duplicate `lowerStructLikeSSBOs` (slang-ir-lower-glsl-ssbo-types.cpp:136) for the SPIRV pipeline (gate at slang-emit.cpp:1193), making the 649-664 branch dead for struct-like SSBOs.
- Behaviour delta: both buffers share the memoized wrapper block type; element struct never decorated.
- Tradeoffs: "one canonical representation" fix, but reshapes SPIR-V for ALL GLSL-style SSBOs (wrapper block + runtime array + index-0 access chains); pass-ordering interactions with `lowerBufferElementTypeToStorageType`; many golden tests.
- Risk: high churn, reflection/layout edge cases.
### Approach C: emitter-side decoration-aware type split (like #11008)
- Rejected: the Block decoration lives on the shared IR struct inst; splitting per-use in the emitter is consumer-side patching of a bad IR shape (unprincipled).

## Recommended path (solution brief)
Hypothesis: spirv-legalize decorates the shared storage struct with Block for the standalone SSBO role while the same struct is nested as a structured-buffer element in another Block.
Recommended: Approach A — clone-then-decorate in the SSBO branch of `processGlobalParam` (slang-ir-spirv-legalize.cpp:649-664); cover BOTH line-656 (Block) and line-661 (BufferBlock) paths.
Suspected files: source/slang/ir-passes/slang-ir-spirv-legalize.cpp:649-664 (fix), :126-213 (wrapper model), tests/spirv/ or tests/bugs/ (new regression test).
Repro command: `SLANG_RUN_SPIRV_VALIDATION=1 build/Release/bin/slangc repro.slang -target spirv-asm -O0` (also with `-profile spirv_1_3`).
Acceptance: repro compiles clean with validation on, both profiles; emitted SPIR-V shows the SSBO's block struct distinct from the RWStructuredBuffer element struct; new regression test under tests/ (note: `SIMPLE`+`spirv-asm` alone does NOT run spirv-val — the test needs real `-target spirv` + `SLANG_RUN_SPIRV_VALIDATION=1` to catch this).
Size: ~50-80 lines + test → single PR, under 100.

## Sources
- DeepWiki: Block decoration goes on wrapper struct for structured buffers; `lowerStructLikeSSBOs` does not clone; could not see spirv-legalize internals (verified locally instead).
- gh dedup search: no duplicate; #11008 (emitter type memoization, closed) is the nearest mechanism family; #6219/#9575 same error family, different causes.
- Shared learnings: GLSLShaderStorageBuffer<T> is `//@hidden` at hlsl.meta.slang:73-77, StorageBuffer Block + std430, no runtime array.
