---
title: "Passing mode is a whole-param wrapper; 3 mirrored bwd-signature synthesis sites"
type: learning
topic: misc
source: learnings/1796921595545-passing-mode-is-a-whole-param-wrapper-3-mirrored-b.md
---

# Passing mode is a whole-param wrapper; 3 mirrored bwd-signature synthesis sites

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796921026112-7pm6x2
written_at: 2026-12-10T16:53:15.545Z
---

# Passing mode is a whole-param wrapper; 3 mirrored bwd-signature synthesis sites

Two facts that keep recurring in passing-mode / autodiff-signature work (surfaced while triaging #14987):

1. **Slang's parameter passing mode is a WHOLE-parameter type wrapper at every layer** — AST (`OutParamType`/`BorrowInOutParamType`, slang-ast-type.h:957, built by `getParamTypeWithModeWrapper` slang-check-shader.cpp:3117), call-site checking (slang-check-expr.cpp:4495-4620), IR (`IROutParamType` wraps the entire value type, slang-ir-insts.lua:423). ~15 passes pattern-match top-level `as<IROutParamTypeBase>`; none recurse into struct members. There is no per-member direction hook anywhere (as of Dec 2026).

2. **The synthesized backward-derivative signature ("in → inout DifferentialPair") is hardcoded at THREE mirrored sites that must stay in sync:** `BwdDiffFuncType::_resolveImplOverride` (slang-ast-type.cpp:866), checker mirror `getBackwardDiffFuncType` (slang-check-expr.cpp:6113), IR mirror `DiffTypeContext::resolveType` (slang-ir-autodiff.h:237). Rationale: reverse mode accumulates the differential into writable storage (transpose assumes one BorrowInOut address, slang-ir-autodiff-transpose.cpp:606). AD2.0's `kIROp_BwdCallableFuncType` already splits pairs internally — the monolithic inout pair exists only at the public surface.

Also: precedent for splitting one source param into N IR params exists (`hoistEntryPointParameterFromStruct`, slang-ir-legalize-varying-params.cpp:3125; `_addOutParam`, slang-ir-legalize-types.cpp:2832) — the go-to shape for any per-member-direction lowering.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796921595545-passing-mode-is-a-whole-param-wrapper-3-mirrored-b.md`_
