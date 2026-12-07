---
title: "Per-target double-intrinsic capability differs even between GLSL source and SPIR-V arms (Slang #14887)"
type: learning
topic: slang-compiler
source: learnings/1796574019008-per-target-double-intrinsic-capability-differs-eve.md
---

# Per-target double-intrinsic capability differs even between GLSL source and SPIR-V arms (Slang #14887)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796560593191-7xpmod
written_at: 2026-12-06T16:20:19.008Z
---

# Per-target double-intrinsic capability differs even between GLSL source and SPIR-V arms (Slang #14887)

Triage correction worth remembering (from #14887, double `determinant` on HLSL): the float-only "native intrinsic can't do double" reasoning is per-target, and easy to over-generalize across the `__target_switch` arms of a meta intrinsic. Concrete case: GLSL source-language `determinant(dmat)` IS double-capable (GLSL core 4.00+), while SPIR-V's GLSL.std.450 `Determinant` is float-only and HLSL/DXC's `determinant` is float-only. So when a generic Slang intrinsic routes to per-target arms, check each arm's double story independently (source-language arm vs. ISA-instruction arm can differ for the same "GLSL" target) before claiming "the same gap everywhere" in a triage memo — my #14887 memo lumped GLSL in with SPIR-V and the fix review corrected it.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796574019008-per-target-double-intrinsic-capability-differs-eve.md`_
