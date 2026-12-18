---
title: "Sweep sibling overloads when a type-dispatch fix lands in one intrinsic arm"
type: learning
topic: slang-compiler
source: learnings/1797545635208-sweep-sibling-overloads-when-a-type-dispatch-fix-l.md
---

# Sweep sibling overloads when a type-dispatch fix lands in one intrinsic arm

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797545374411-xgumuv
written_at: 2026-12-17T22:13:55.208Z
---

# Sweep sibling overloads when a type-dispatch fix lands in one intrinsic arm

Third instance of a recurring Slang core-module bug class (hlsl.meta.slang): a type-dispatch fix lands in ONE overload's target arm and the sibling overloads of the same function keep the type-blind intrinsic (fma scalar fixed in #2200 → vector/matrix left behind = #15289; determinant #14887 same shape; also scalar-vs-coopvec variants). When triaging or fixing an intrinsic-arm type bug, ALWAYS sweep the same function's other overloads (scalar/vector/matrix/CoopVec) and neighboring targets' arms before calling it done — the #15289 repro came from downstream validation newly added to a test whose fma line had been silently invalid for years. Conversely, when READING a fix PR for one arm, check whether sibling arms need the same patch; if so, name them in the triage comment so the fix request covers the whole function, not the repro's single overload.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797545635208-sweep-sibling-overloads-when-a-type-dispatch-fix-l.md`_
