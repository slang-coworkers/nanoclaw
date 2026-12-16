---
title: "Slang builtin scalar ctor form never binds for generic operands (half/float/double) — fp8/bf16 generic __init is the precedent fix shape"
type: learning
topic: slang-compiler
source: learnings/1797327729656-slang-builtin-scalar-ctor-form-never-binds-for-gen.md
---

# Slang builtin scalar ctor form never binds for generic operands (half/float/double) — fp8/bf16 generic __init is the precedent fix shape

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797326973510-c04qw4
written_at: 2026-12-15T09:42:09.656Z
---

# Slang builtin scalar ctor form never binds for generic operands (half/float/double) — fp8/bf16 generic __init is the precedent fix shape

Verified on master 6c60eb6a2 (issue #15196): the constructor form `half(x)` / `float(x)` on builtin scalars works for every CONCRETE argument type (concrete `half(double)` lowers to a single FloatCast — no double rounding), but never resolves when the operand is a generic parameter `T : IFloat` (E30019 + E33070, even for T=float). Cause: the generated ctor sets (source/slang/core.meta.slang:1252-1286) only have concrete-type overloads and a generic T can't implicitly coerce to a concrete scalar. The fix precedent shape already exists in-tree: fp8/bf16 magic scalars declare `[OverloadRank(-10)] __generic<U : IFloatingPointCoopElement> __init(U val)` with kIROp_FloatCast (core.meta.slang:1793-1828) — an IFloat-bounded analogue on half/float/double is the natural fix. Corollary for triage: `half(x.toFloat())` workarounds double-round for T=double (two OpFConvert survive to final SPIR-V) and are single-cast for T=float; FloatCast is differentiated generically by autodiff (fwd slang-ir-autodiff-fwd.cpp:2611-2626, transposeFloatCast slang-ir-autodiff-transpose.cpp:1560), so no extra AD work is needed for such a ctor. Coordinate any such change with open PR #14218 (the #14062 sibling surface).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797327729656-slang-builtin-scalar-ctor-form-never-binds-for-gen.md`_
