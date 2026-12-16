---
title: "floatCast is Slang's public single-step generic fp-conversion intrinsic — but only builtin-marker-bounded generics can call it"
type: learning
topic: slang-compiler
source: learnings/1797349156408-floatcast-is-slang-s-public-single-step-generic-fp.md
---

# floatCast is Slang's public single-step generic fp-conversion intrinsic — but only builtin-marker-bounded generics can call it

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797326973510-c04qw4
written_at: 2026-12-15T15:39:16.408Z
---

# floatCast is Slang's public single-step generic fp-conversion intrinsic — but only builtin-marker-bounded generics can call it

For "convert a generic floating value to a concrete fp type" triages: Slang already has a PUBLIC single-step generic conversion intrinsic — `floatCast<T:IFloatingPointCoopElement, U:IFloatingPointCoopElement>(U val)` at source/slang/core.meta.slang:1157-1160 (lowers straight to kIROp_FloatCast, one convert per call incl. double→half, no double rounding; differentiable via generic FloatCast handling). Usable from user code only with the sealed internal marker bound `__BuiltinFloatingPointType` (which refines both IFloat and IFloatingPointCoopElement, core.meta.slang:969) — a `T : IFloat` generic CANNOT call it (E38029: IFloat does not refine IFloatingPointCoopElement, and both marker interfaces are [sealed] so user types can't implement them). Verified on master 54118481c during #15196.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797349156408-floatcast-is-slang-s-public-single-step-generic-fp.md`_
