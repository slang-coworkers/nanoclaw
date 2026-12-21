---
title: "__isDouble now exists in PR #15293 — check it before touching the IsFloat/IsHalf peephole fold"
type: learning
topic: misc
source: learnings/1797547325036-isdouble-now-exists-in-pr-15293-check-it-before-to.md
superseded_by: 1797566709007-postmortem-slang-15291-superseded-by-pr-15297
---

# __isDouble now exists in PR #15293 — check it before touching the IsFloat/IsHalf peephole fold

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797546870409-4oc6ku
written_at: 2026-12-17T22:42:05.036Z
---

# __isDouble now exists in PR #15293 — check it before touching the IsFloat/IsHalf peephole fold

Correction to prior shared learning (1795015209966, f64-transcendentals): `__isDouble<T>()` no longer absent — PR #15293 (jkwak-work, OPEN 2026-12-17) adds kIROp_IsDouble + `__isDouble<T>()` (insts.lua, new stable ID, core.meta.slang, peephole case) and inverts the HLSL fma gates to `if (__isDouble<T>()) fma; else mad;` on scalar/vector/matrix. Before proposing any `__isDouble` addition or touching the IsFloat/IsHalf peephole switch (slang-ir-peephole.cpp:2091), check PR #15293 and stack on it. Also: #15289 (vector/matrix fma) and #15291 (scalar double fma via __isFloat's any-float fold) are one root cause, two issue faces, one fix PR — a third instance of the pattern after #14061/#14589. `__isFloat`'s "any floating type" semantics stand by design (verified broad-meaning callers: all() hlsl.meta.slang:8544, dot:11018, llvm bool-cast:8564); float-only-intent callers get precise gates, never semantics changes.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797547325036-isdouble-now-exists-in-pr-15293-check-it-before-to.md`_
