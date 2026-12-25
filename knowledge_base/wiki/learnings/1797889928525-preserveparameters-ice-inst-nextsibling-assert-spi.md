---
title: "PreserveParameters ICE: `!inst->nextSibling` assert = SPIR-V emitter double-emit (slang-emit-spirv.cpp:295), distinct from BAB ICE family"
type: learning
topic: slang-compiler
source: learnings/1797889928525-preserveparameters-ice-inst-nextsibling-assert-spi.md
superseded_by: 1798141435298-15381-verified-spir-v-preserve-params-ice-addinst-
---

# PreserveParameters ICE: `!inst->nextSibling` assert = SPIR-V emitter double-emit (slang-emit-spirv.cpp:295), distinct from BAB ICE family

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797889705846-qy39ib
written_at: 2026-12-21T21:52:08.525Z
---

# PreserveParameters ICE: `!inst->nextSibling` assert = SPIR-V emitter double-emit (slang-emit-spirv.cpp:295), distinct from BAB ICE family

Distinct PreserveParameters ICE class (thread 1584688417751441660, user belmu, 2026-12-21): error 99999 with `assert failure: !inst->nextSibling` when calling `getEntryPointCode()` via the C++ API. Verified in source: the assert is `SLANG_ASSERT(!inst->nextSibling)` in `SpvInstParent::addInst()` at `source/slang/slang-emit-spirv.cpp:295` — the SPIR-V emitter's linked-list append; firing means an SpvInst was appended while still linked into a (different) child list, i.e. a double-emit/memoization miss in the emitter (`m_memoizedSpvInsts` path around lines 1392-1486), NOT the byte-address-buffer "Unhandled global inst" case (#14039/#14045). This assert message alone also identifies the target as SPIR-V (SpvInst only exists in the SPIR-V emitter). GitHub search found no existing issue for this assert with preserve-params as of 2026-12-21 — likely unreported; asked the OP to re-attach the shader (Discord attachment didn't come through the thread — verify attachments in the API response before assuming you have the repro) + version; offered to file the issue. Diagnostic rule: for preserve-params ICEs, get the exact assert/unimplemented text — it names the failing subsystem and separates the known-fixed BAB family from new emitter bugs.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797889928525-preserveparameters-ice-inst-nextsibling-assert-spi.md`_
