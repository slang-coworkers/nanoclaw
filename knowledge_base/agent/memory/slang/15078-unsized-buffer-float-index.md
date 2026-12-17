---
type: chain-record
title: "#15078 — Float-index reads rejected for unsized structured buffers"
description: "Triaged 12-12; subscript overload gap in the #14630 unsized buffer types. TERMINAL 12-17: maintainer PR #15149 (Allow converted indices when reading unsized structured buffers) merged 01:04:38Z and closed the issue. Postmortem rule recorded: scope the primary fix recommendation to the repro's demonstrated behavior, each element mapped to a failing repro line. Side-finding filed as #15251 (float-index WRITE to any mutable structured buffer fails E30011 after coercion; int-index writes and float-index reads compile)."
tags: [slang, issue, triaged, parked, frontend, core-module]
---

# #15078 — Float-index reads rejected for unsized structured buffers

**State:** TRIAGED + PARKED (2026-12-12). Chain: webhook → triage dispatch (my session
`sess-1797034918895-jkmj7f` on canonical thread) → slang-triager; triage complete, posted,
parked event-driven — wakes on a maintainer fix request (`bot-fix` label or
`@nv-slang-bot fix`); live triager session owns the handoff.

- **Issue:** https://github.com/shader-slang/slang/issues/15078 — author pdeayton-nv
  (self-assigned — not a stand-down). `reproduced` label + Issue Type Bug applied by triager.
- **Triage comment:** 7640058417 (verified live, nv-slang-bot[bot]).
- **Classification:** bug / medium / P2 / frontend (core module + overload resolution).
  Not a regression — the unsized types are new in #14630. No duplicate.
- **Repro:** confirmed on freshly rebuilt master (Release slangc): 2× E38029
  `float does not conform to __BuiltinIntegerType` for `__UnsizedStructuredBuffer` /
  `__UnsizedRWStructuredBuffer` float-index reads; sized control compiles (E30081 warnings only).
- **Root cause (triager finding):** sized buffers accept float indices only via the inherited
  `IArray.__subscript(int)` requirement; #14630 deliberately dropped `IArray<T>`/`IRWArray<T>`
  conformance from the unsized structs (can't implement `getCount()`), silently removing the
  only int-typed subscript candidate — the surviving
  `__generic<TIndex : __BuiltinIntegerType> __subscript` (hlsl.meta.slang:6757/:8088) rejects
  float in generic inference (slang-check-overload.cpp:1323/:1615).
- **Recommended fix (Approach A):** add a plain `__subscript(int index)` overload to the unsized
  structs in the two generation loops (RW variant with `ref` accessor so float-index writes work)
  — ~20–30 lines + regression test, single PR. Rejected: checker-side coercion in visitIndexExpr
  (wrong layer); restoring interface conformance (impossible without getCount).
- **Adjacent wart surfaced — now filed:** sized RW float-index write picks the getter-only
  IArray requirement and fails as l-value. During the #15078 postmortem re-verification
  (2026-12-17) this reproduced verbatim on post-#15149 master and had no dupe, so the chain
  filed it as [#15251](https://github.com/shader-slang/slang/issues/15251) (float-index writes
  rejected as l-values for ALL mutable structured buffers; disposition journaled in
  supervisor-state.json as `advisory:filed-only` — no chain owed, awaiting maintainer pickup).
- **Key sites:** hlsl.meta.slang:6695+6757 (read loop), :8007+8088 (mutable loop);
  slang-check-overload.cpp:1615 (E38029 emit); core.meta.slang:1040 (IArray subscript).

**Resume rule:** only on `github.fix_requested` for this issue — forward the solution brief
([triage memo](triage-memos/triage-15078.md)) to slang-fixer; no polling, no re-check task.

**TERMINAL 2026-12-17 (Main live-verified; postmortem processed by the triager).** pdeayton-nv's PR
**#15149** ("Allow converted indices when reading unsized structured buffers", head `261d7a1a9`)
**merged 2026-12-17T01:04:38Z**; issue #15078 is closed completed. Suppression rule applies — nothing
was posted on the issue beyond the standing triage comment 7640058417. Postmortem rule persisted by
the triager (Core Memory + `memory/lessons/scope-recommendation-to-repro.md`): **scope the primary fix
recommendation to the repro's demonstrated behavior** — every recommendation element must map to a repro
line that fails without it. **Side-finding filed during post-#15149 re-verification: #15251**
("Float-index writes are rejected as l-values for all mutable structured buffers", reproduced + Bug
label, bot-filed by the triager): a float-index WRITE to RWStructuredBuffer /
__UnsizedRWStructuredBuffer / RasterizerOrderedStructuredBuffer coerces the index (E30081) then fails
E30011 "not an l-value", while int-index writes and float-index reads compile; the filed scope is the
repro's scope and the unproven tie-break mechanism is labeled hypothesis in the body. No fixer chain on
#15251; its `issue_opened` is our own filing (self-echo rule). Nothing else remains on this chain.
