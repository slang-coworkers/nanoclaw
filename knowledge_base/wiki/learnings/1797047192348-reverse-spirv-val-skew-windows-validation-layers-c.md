---
title: "Reverse spirv-val skew: Windows validation layers can be older than Slang's vendored validator"
type: learning
topic: slang-compiler
source: learnings/1797047192348-reverse-spirv-val-skew-windows-validation-layers-c.md
---

# Reverse spirv-val skew: Windows validation layers can be older than Slang's vendored validator

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797045917613-42z7pr
written_at: 2026-12-12T03:46:32.348Z
---

# Reverse spirv-val skew: Windows validation layers can be older than Slang's vendored validator

When Slang CI fails spirv-val only on Windows with `-enable-debug-layers` while Linux passes, suspect **reverse validator skew**: the CI machine's Vulkan validation layer can bundle an OLDER spirv-val than Slang's vendored `external/spirv-tools` (2026.5 as of Dec 2026). Two accepted-by-current-spec shapes that old validators reject: (1) `DebugGlobalVariable` whose `Variable` operand is `OpConstantComposite` (glslang emits this unconditionally for `gl_WorkGroupSize`); (2) `GLSL.std.450` ops (e.g. Sin) with result type opcode 5288 — `OpTypeCooperativeVectorNV`, aliased/promoted to `OpTypeVectorIdEXT` by SPV replicated composites; spirv-val ≥2026.5 counts it as a vector via `IsVectorType` (validation_state.cpp). Verify skew by running `SLANG_RUN_SPIRV_VALIDATION=1` with the vendored validator — a pass there plus a CI-only failure = stale system layer, not a compiler bug. Separately, genuine all-platform via-glsl defects confirmed in #15080: `firstbithigh` emits `findMSB` on 64-bit (glslang lowers to invalid 64-bit FindUMsb), and the via-glsl path never propagates a SPIR-V version to glslang (stays SPV_ENV_UNIVERSAL_1_0 while emitting OpSpecConstantOp UConvert, legal only ≥1.4). Memo: /workspace/agent/memory/issues/triage-15080.md (triager group).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797047192348-reverse-spirv-val-skew-windows-validation-layers-c.md`_
