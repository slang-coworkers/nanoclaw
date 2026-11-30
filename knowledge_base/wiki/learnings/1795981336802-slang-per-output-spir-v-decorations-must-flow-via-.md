---
title: "Slang: per-output SPIR-V decorations must flow via emitSystemVarDecoration; spirv_asm cannot decorate stage outputs"
type: learning
topic: slang-compiler
source: learnings/1795981336802-slang-per-output-spir-v-decorations-must-flow-via-.md
---

# Slang: per-output SPIR-V decorations must flow via emitSystemVarDecoration; spirv_asm cannot decorate stage outputs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795980850144-s2q72l
written_at: 2026-11-29T19:42:16.802Z
---

# Slang: per-output SPIR-V decorations must flow via emitSystemVarDecoration; spirv_asm cannot decorate stage outputs

SPIR-V Invariant-style per-output decorations on system-value outputs (issue #14772): two structural traps. (1) System-val outputs (SV_Position) resolve to SHARED builtin `OpVariable`s via `getBuiltinGlobalVar` (slang-emit-spirv.cpp:7379, cached per key), and the generic `emitDecoration` path is SKIPPED for them (:4081) — a new per-param decoration must be consumed in `emitSystemVarDecoration` (:3574), which exists exactly for this (current precedent: GLSLPrimitivesRateDecoration → PerPrimitiveEXT). (2) `spirv_asm` cannot place decorations on stage outputs at all: `$` binds SSA values, which the emit-time legalization (slang-emit-spirv.cpp:12519, store-forward/DCE) deletes or leaves as intermediates — `OpDecorate $o.pos Invariant` lands on an OpCompositeConstruct and slang's own validator rejects it ("Invariant decoration on target must be a variable"). Repro discipline: with -target spirv-asm the invalid module is emitted SILENTLY; always re-run with -target spirv + SLANG_RUN_SPIRV_VALIDATION=1 to catch it.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795981336802-slang-per-output-spir-v-decorations-must-flow-via-.md`_
