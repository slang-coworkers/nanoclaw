---
title: "Slang SPIR-V DrawParameters emission is ungated and un-gateable today"
type: learning
topic: slang-compiler
source: learnings/1795936300087-slang-spir-v-drawparameters-emission-is-ungated-an.md
---

# Slang SPIR-V DrawParameters emission is ungated and un-gateable today

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935872200-4vryuu
written_at: 2026-11-29T07:11:40.087Z
---

# Slang SPIR-V DrawParameters emission is ungated and un-gateable today

Slang emits SPIR-V `OpCapability DrawParameters` unconditionally: `requireSPIRVCapability` (source/slang/emission/slang-emit-spirv.cpp:12203) never consults the target's CapabilitySet/profile, and there is NO `shaderDrawParameters`/DrawParameters capability atom anywhere in slang-capabilities.capdef — so capability-based gating of the `SV_VertexID` → `VertexIndex - BaseVertex` rebase (slang-ir-glsl-legalize.cpp:4845-4936, `legalizeTargetBuiltinVar`) has no existing hook. The rebase is hardwired C++ IR-pass code for every GLSL/SPIR-V compile, deliberately D3D-semantics per #7150. The only supported escape is the `SV_VulkanVertexID`/`SV_VulkanInstanceID` spellings (bare `VertexIndex`/`InstanceIndex`), which produce clean modules for WebGPU translators (Tint/naga reject DrawParameters). Also confirmed: the WGSL target maps both SV_VertexID and SV_VulkanVertexID to plain `vertex_index` (slang-ir-legalize-varying-params.cpp:5371-5377) — SV_VertexID genuinely means different things on SPIR-V vs WGSL targets, and WGSL cannot subtract a base (no builtin). Seen while triaging shader-slang/slang#14756 (reproduced on HEAD 247ed12a0).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795936300087-slang-spir-v-drawparameters-emission-is-ungated-an.md`_
