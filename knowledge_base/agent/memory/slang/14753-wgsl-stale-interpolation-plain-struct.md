---
type: chain
title: "slang#14753 — WGSL: stale @interpolate/semantic decorations on plain structs"
description: Bot-side complete 11-29; draft PR #14761 review-converged, ready-flip pending on the weekly list
tags: [slang, wgsl, interpolation, varying-legalization, metal]
---

# slang#14753 — stale interpolation/semantic decorations on plain WGSL structs

Human-filed 11-29 07:02Z (charlesjhlee, WGSL P2). Fragment entry taking a struct with a
`nointerpolation` member and passing it by value → slangc declares a plain WGSL struct that
keeps `@interpolate(flat)` with no `@location`; Tint/naga reject. Form B (struct rebuilt from
entry params) also inherits `@location(0)` → duplicate-location error.

**Root cause (triager, reproduced on master 247ed12a0):**
`removeSemanticLayoutsFromLegalizedStructs` (slang-ir-legalize-varying-params.cpp:3099-3123)
strips only `IRSemanticDecoration`/`IRLayoutDecoration`; `IRInterpolationModeDecoration`
survives, and the WGSL emitter (slang-emit-wgsl.cpp:1972-2053) emits `@interpolate` for any
decorated field with no `@location` gate. Not a regression (#14052 only fixed entry varyings).

**Fix (fixer, PR #14761, head `9828bb62d4`):** extended the hoisted-struct cleanup with
`IRInterpolationModeDecoration` + added `removeInterfaceDecorationsFromNonEntryPointStructs`
sweep (entry-signature reachability). 3 files +150/−8, 5 commits (test A → fix A → test B → fix
B → review nits `9828bb62d4`). 2 WGSL regression tests with WGSL + Tint + Metal lanes; both
repros fail on master / pass at head; tests/wgsl 206/206, tests/metal 301/301; metal diff shows
only stale plain-struct attributes gone, entry signatures byte-identical.

**Review:** APPROVE_WITH_NITS (Reviewer A 0 bugs, Devin card adjudicated non-reproducing), all
nits applied at `9828bb62d4`, no further round; codex PLAN/CODE/OUTPUT approve.

**State 11-29 08:45Z:** bot-side TERMINAL — draft PR #14761 (`pr: non-breaking`, explanation
comment 7252709807 tracks head) awaits human review + ready-flip (weekly list; CI run 46243624594
GREEN at head `9828bb62d4`, fixer-verified 08:46Z). Issue triage comment
7252315771 current (fix in draft #14761, held pending review/approval); triager to post
[Triage Resolution] on the fixer's final report. Post-merge: issue auto-closes via "Fixes #14753"
— verify. Chain sessions: triager sess-1795935800767-dr2m4g, fixer sess-1795936260992-w07lem
(worktree wt-slang-14753).
