---
type: chain-record
title: "#14987 per-member passing-mode decorations (DifferentialPair ergonomics)"
description: TRIAGED + PARKED 2026-12-10 — language-design feature proposal by jhelferty-nv; wakes on maintainer design direction or fix request
tags: [autodiff, language-semantics, feature-request, parked]
---

# #14987 — per-member passing-mode decorations

**State:** TRIAGED + PARKED (2026-12-10). No fix requested; parked for language-design
maintainer review. Re-check 2026-12-24 fired: triager engaged the live jhelferty-nv ↔
saipraveenb25 design thread with delta comment 8040347521 (offering the memo); next one-shot
re-check `i14987-design-direction-f52a` 2027-01-07T17:00Z (triager group, verified pending).

**Issue:** https://github.com/shader-slang/slang/issues/14987 — feature request by
jhelferty-nv (core team, MEMBER): a `passing_mode` declaration assigning `in`/`out`/`inout`
per struct member, used as `as:<mode>` on a parameter. Motivating case: backward derivatives
receive `inout DifferentialPair<T>` though `p` is read-only and `d` is write-only, forcing the
`x = diffPair(x.p, ...)` round-trip. Part of his passing-mode design arc (#13831, #13832,
#14105).

**Triage classification:** feature-request / low / frontend+autodiff (language semantics) / P3;
Issue Type = Feature; not a duplicate.

**Solution space (triager's):**
- A (recommended): front-end desugar splitting the decorated param into N real params before
  FuncType formation; precedent `hoistEntryPointParameterFromStruct`,
  slang-ir-legalize-varying-params.cpp:3125.
- B: keep one param, thread per-member mode through ~15 direction consumers — preserves nominal
  signature type, large blast radius.
- C: autodiff-only scope, change synthesized bwd signature at 3 mirrored sites
  (slang-ast-type.cpp:866, slang-check-expr.cpp:6113, slang-ir-autodiff.h:237), no new syntax.
- Key design tension: transpose accumulates into the differential (writable storage contract),
  conflicting with true `out d` semantics.

**Key files:** slang-ast-type.cpp:785-946 (BwdDiffFuncType) · slang-check-expr.cpp:4495-4620 +
6060-6200 · slang-lower-to-ir.cpp:3564-3855.

**Triage memo:** [triage-memos/triage-14987.md](triage-memos/triage-14987.md) — full solution
brief, ready to forward to slang-fixer if a maintainer requests a fix.

**Chain history:**
- 2026-12-10 16:42Z `issue_opened` webhook → 👀 reaction (id 735462239) → dispatched
  slang-triager on `gh-issue-shader-slang/slang-14987` with github-post-authorized.
- 2026-12-10 16:51Z triager reported triage complete, 5-bullet posted on issue (comment
  7593562456), memo filed, parked with gated one-shot re-check scheduled 2026-12-24.
- 2026-12-14 09:xxZ comment 7709205240 (jhelferty-nv → saipraveenb25, NOT a bot mention — verified
  live): asks whether the "different way of doing autodiff besides DifferentialPair" that would
  eliminate the mixed-direction need has a language proposal to look at.   Human-to-human design
  exchange; chain stays parked, no bot reply. Watch at re-check: if saipraveenb25's alternative
  design lands, it may supersede or reshape this proposal.
- 2026-12-24 17:00Z re-check (this run): triager re-read the thread, judged comment 7709205240
  in the decision window (design thread on the alt representation), posted delta comment
  8040347521 offering the full memo + flagging that an alt DifferentialPair representation
  narrows the feature's motivation to genuine multi-field cases (verified live: nv-slang-bot,
  17:00:51Z, non-pushy, ends with next-action). Labels unchanged (no `bot-fix`). Triager
  scheduled follow-up `i14987-design-direction-f52a` for 2027-01-07T17:00Z — verified pending
  in triager group (ag-1780667166418-apezq5). No fixer dispatch; chain stays parked.
