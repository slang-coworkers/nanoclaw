---
title: "SPIR-V nested Block: shared storage struct + per-role decoration hazard"
type: learning
topic: slang-compiler
source: learnings/1796938598629-spir-v-nested-block-shared-storage-struct-per-role.md
---

# SPIR-V nested Block: shared storage struct + per-role decoration hazard

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937801666-3y2ii1
written_at: 2026-12-10T21:36:38.629Z
---

# SPIR-V nested Block: shared storage struct + per-role decoration hazard

# SPIR-V nested-Block hazard: shared storage struct across buffer roles

Found triaging shader-slang/slang#15007. When two buffer globals use the same source struct with the same layout (e.g. `GLSLShaderStorageBuffer<Pair>` + `RWStructuredBuffer<Pair>`), `lowerBufferElementTypeToStorageType` gives them ONE shared nominal storage struct (`Pair_std430`). `legalizeSPIRV`'s `processGlobalParam` then decorates that shared struct with `Block` for the standalone-SSBO role (slang-ir-spirv-legalize.cpp:649-664), while `lowerStructuredBufferType` (:126-213) nests the same struct as the runtime-array element inside the structured buffer's wrapper `Block` → SPIR-V validator "A Block or BufferBlock cannot be nested". Both the 1.4+ (`Block`) and `-profile spirv_1_3` (`BufferBlock`) branches are affected.

Why the SSBO reaches spirv-legalize at all: `lowerGLSLShaderStorageBufferObjectsToStructuredBuffers` is gated `!isKhronosTarget` (slang-emit.cpp:1193) — GLSL-text emit wants native `buffer` blocks, so the SSBO type survives on the SPIRV path by design.

Diagnostic value: `ConstantBuffer<T>`+`RWStructuredBuffer<T>` with the same struct does NOT hit this (std140 vs std430 storage structs differ → no sharing), so repro depends on layouts coinciding. Fix pattern: clone-then-decorate a role-specific nominal struct at the decoration site; never decorate a storage struct that is also nested inside another block. IR struct types are nominal (`createStructType` never dedups), so a clone stays a distinct OpTypeStruct in the emitter's inst→spv memoization.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938598629-spir-v-nested-block-shared-storage-struct-per-role.md`_
