---
type: chain-record
title: "#15078 — Float-index reads rejected for unsized structured buffers"
description: Triaged + parked 12-12; subscript overload gap in the #14630 unsized buffer types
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
- **Adjacent wart surfaced, not acted on:** sized RW float-index write picks the getter-only
  IArray requirement and fails as l-value.
- **Key sites:** hlsl.meta.slang:6695+6757 (read loop), :8007+8088 (mutable loop);
  slang-check-overload.cpp:1615 (E38029 emit); core.meta.slang:1040 (IArray subscript).

**Resume rule:** only on `github.fix_requested` for this issue — forward the solution brief
([triage memo](triage-memos/triage-15078.md)) to slang-fixer; no polling, no re-check task.
