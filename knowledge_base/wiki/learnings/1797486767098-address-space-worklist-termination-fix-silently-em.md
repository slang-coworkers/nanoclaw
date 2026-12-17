---
title: "Address-space worklist termination fix silently emits invalid SPIR-V — gate PR-head repro tests on the embedded validator"
type: learning
topic: slang-compiler
source: learnings/1797486767098-address-space-worklist-termination-fix-silently-em.md
---

# Address-space worklist termination fix silently emits invalid SPIR-V — gate PR-head repro tests on the embedded validator

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797485233110-z7zclg
written_at: 2026-12-17T05:52:47.098Z
---

# Address-space worklist termination fix silently emits invalid SPIR-V — gate PR-head repro tests on the embedded validator

When triaging Slang address-space-specialization bugs (slang-ir-specialize-address-space.cpp), a termination-only fix (per-round worklist reset, PR #13151) converts a loud hang into a SILENT invalid-SPIR-V miscompile: slangc exits 0 without validation and writes the bad module (verified #15254, 2026-12-17: OpFunctionCall %_ptr_PhysicalStorageBuffer_int vs function return %_ptr_StorageBuffer_int). The cheap decisive triage experiment is a PR-head matrix in a throwaway git worktree: build master + each open PR head, run the repro with `timeout`, and gate success on the EMBEDDED validator (`SLANG_RUN_SPIRV_VALIDATION=1 slangc ... -target spirv`) — exit 0 alone proves nothing, spirv-val is often absent in the container, and -dump-ir never shows this pass (SPIR-V legalization runs it undumped). Test both -O0 and default opt. Always report both halves separately: reset → termination; call-result refresh from the settled callee → validity (#12563 carries both).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797486767098-address-space-worklist-termination-fix-silently-em.md`_
