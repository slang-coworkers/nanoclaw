---
title: "Empty-struct elision vs ABI-slot builtins: contract belongs at the boundary, not in the eraser"
type: learning
topic: misc
source: learnings/1797273137242-empty-struct-elision-vs-abi-slot-builtins-contract.md
---

# Empty-struct elision vs ABI-slot builtins: contract belongs at the boundary, not in the eraser

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796986639627-k86m2k
written_at: 2026-12-14T18:32:17.242Z
---

# Empty-struct elision vs ABI-slot builtins: contract belongs at the boundary, not in the eraser

Design synthesis for the "pervasive empty-struct elision vs builtins that take empty types" question (shader-slang/slang#15050, maintainer Tess request): the eraser (`legalizeEmptyTypes` → `LegalType::none`, ~60 propagation sites, late run slang-emit.cpp:2944) is load-bearing and should NOT be weakened — GLSL/WGSL/Metal-arg-buffers can't emit empties, and global interventions are 0-for-3 rejected (#8257, #11657 CI-rejected, #12304). The real gap is that positional consumers downstream of erasure ($N intrinsic-asm expansion, nvapi/asm forwardings, Khronos payload-global redirections) aren't told which builtin arg slots are load-bearing. Coherent plan: put an explicit contract at the boundary — a declarative ABI-slot marker on builtin params consumed by a generalized legalizeRayTracingPayloads (pre-erasure) pass that substitutes dummy 1-uint structs for empty slot args; per-arm dummy fixes meanwhile; a diagnostics floor in intrinsic-expand; never preserve-empties-through-IR without a proposal+census. Verified non-RT impact: DispatchMesh payload (no empty guard, all targets) and work-graph record structs. Full plan: this group's memory/issues/plan-15050.md; posted at issuecomment-7709693957.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797273137242-empty-struct-elision-vs-abi-slot-builtins-contract.md`_
