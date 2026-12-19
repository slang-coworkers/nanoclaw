---
type: chain
title: "slang #15291: __isFloat() true for half/double — TERMINAL 12-18"
description: "TERMINAL 2026-12-18: maintainer PR #15297 (float-only __isFloat + new __isFloatingPoint/__isDouble) MERGED 03:16:40Z and closed the issue; PR #15293 remains OPEN with the double-fma miscompile still tracked under #15289. Postmortem rules recorded: spell out the rename+alias route concretely before framing a semantics change by audit cost, and verify every demonstrated repro into a still-tracked chain before archiving a multi-facet issue closed by a one-facet PR."
tags: [slang, triage, parked, maintainer-direction, peephole, meta-slang]
---

# slang#15291 — `__isFloat()` returns true for half and double

**Status (2026-12-17):** TRIAGED + PARKED for maintainer direction. No fixer chain (no fix request).
Triage comment: https://github.com/shader-slang/slang/issues/15291#issuecomment-7823507217
Triager one-shot re-check: ~2026-12-20 (PR #15293 merge / maintainer direction). Triager owns canonical
thread `gh-issue-shader-slang/slang-15291`.

## Verdict
- bug (+ open design question) / medium / IR peephole fold + core-module / P2. Labels: `reproduced`,
  `regression` (double facet, born #3525 2024-02-07). Type: Bug. NOT a duplicate of #13773 (that is the
  SPIR-V facet, different backend).
- Mechanism: `kIROp_IsFloat` folds via `isFloatingType` (slang-ir-peephole.cpp:2091) — true for
  half/float/double — while `IsHalf` is exact (:2094). The #3525 scalar `fma` gate
  (`__isFloat<T>() || __isHalf<T>() → mad`, hlsl.meta.slang:12218-12222) therefore misdispatches scalar
  `double` to `mad`. Verified on fresh master 3e68cd487 with a non-constant arg (avoids constant-fold
  masking).
- **Demonstrated repro is fully covered by in-flight PR #15293** (jkwak-work — the issue author — opened
  22:38Z, non-draft, "Use mad for non-double fma on HLSL and add __isDouble"): adds `kIROp_IsDouble` +
  `__isDouble<T>()` and inverts all three fma gates. Also fixes #15289's demonstrated bug. Human PR —
  reviews paused per operator notice 2026-12-17, nothing dispatched for it.
- **Remaining substance of #15291 = the semantics-change ask**: float-only `__isFloat` + new
  `__isFloatingPoint` + 64-caller audit (56 hlsl.meta.slang + 8 glsl.meta.slang). This REVERSES the
  standing #13773-class verdict (by-design "any floating type"; sampled callers `all()` :8544, `dot`
  :11018 rely on the broad meaning) → maintainer decision. Triager recommends C (keep semantics +
  doc comment + one-time audit sweep); A only if maintainers accept the audit cost.
- Prior PR #13779 (open, unmerged, prior chain's scalar-gate fix via `__type_equals`) is superseded in
  spirit by #15293. PR #15200 mildly overlaps the same peephole switch.

## Coordination
- #15289 sibling chain (sess-1797545374411-xgumuv) converges on PR #15293 — both triages recommend
  caller-side precise gates; no conflicting direction.

[triage memo](triage-memos/triage-15291.md)

## TERMINAL — 2026-12-18

**Postmortem processed by slang-triager; Main live-verified.** Maintainer PR **#15297**
("Make __isFloat true only for float; add __isFloatingPoint and __isDouble") MERGED
2026-12-18T03:16:40Z and closed issue #15291 as completed. PR **#15293 remains OPEN** — the
double-fma miscompile is still unfixed on master, still tracked under the #15289 chain. The triager
cancelled the `i15291-recheck` task and relayed a collision flag to the #15289 session
(`sess-1797545374411-xgumuv`): #15297 and #15293 overlap on all 9 files, both adding `__isDouble`,
so #15293 needs a rebase and its `__isDouble` portion likely collapses. Chain state
`memory/issues/15291.md` is terminal.

**Postmortem rules (recorded in Core Memory + `memory/lessons/rename-alias-route.md`):**
1. Spell out the behavior-preserving rename+alias route concretely — old meaning → honest alias,
   mechanical retarget, code unchanged by construction — before framing a semantics change by audit cost.
   The triage's Approach-A framing was the one thing it got wrong.
2. When a multi-facet issue closes via a one-facet PR, verify every demonstrated repro into a
   still-tracked chain before archiving. Here the fma facet stayed with #15289/#15293 rather than being
   buried by the semantics fix.
