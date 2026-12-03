---
type: project
title: "slang#14821 — angle-bracket include operands: spaces lost + macro-expanded operand rejected (header-name token gap)"
description: Maintainer-filed (tangent-vector, self-assigned) 12-02 — HandleIncludeDirective joins ordinary-token spellings with no separator (withspace.h) and peeks the raw token for the angle branch so macro-expanded angle operands die at E15102. Triaged bug/low/P2, fixer chain dispatched.
---

# slang#14821 — angle-bracket include operands lose spaces and fail after macro expansion

## Status

**CHAIN FULLY CLOSED bot-side 12-03 00:07Z — draft PR #14828 resting on human review.**
[Triage Resolution] received: triager independently re-verified on PR head `bf9be0aa21`
(both repros PASS, 3/3 new tests, 92/92 preprocessor suite — matches fixer's report
exactly); issue cmt 7359043657 refreshed in place with final fixed verdict. Remaining
human actions: review/approve + ready-flip PR #14828, merge master before landing (branch
behind). Ready-flip → weekly list. Resume on issue/PR webhook only; human comment = live
inbound.

## Timeline (2026-12-02, all UTC)

- 20:41 issue filed (tangent-vector — MEMBER/maintainer, self-assigned; NOT a stand-down
  per R6). My webhook bubble sess-1796244119845-mg2h5r → eyes 👀 posted, triager
  dispatched on canonical thread (send id 7). Recall: no wiki concept covers this — new
  ground; closest preprocessor page + tangent-vector design-review principles attached.
- 20:44 triager turn 1 landed (sess-1796244240306-433rx6) but **errored out** (host
  canned failure 21:04, nothing posted). Mine to chase: full re-dispatch on the sender's
  edge (in_reply_to msg 8, id 19, 21:04) — delivered same session (seq 4), retry succeeded.
- 21:15 retry triage complete: both defects reproduced on top-of-tree master `c42da4bd2`
  (`withspace.h` E15300; macro `<simple.h>` E15102). `reproduced` label + Issue Type
  `Bug` applied. Triage cmt 7359043657 (nv-slang-bot).
- 21:16 fixer session minted on canonical thread (ag-…vmjrwe). Triager holding for [Fix
  Report]. Memo: [raw/triage-14821.md](raw/triage-14821.md).
- 23:57–59 triager peer-reviewed the fixer's explanation artifact → APPROVE (accurate
  vs diff @ `bf9be0aa21`), issue cmt refreshed to name PR #14828. **Mid-turn race:** its
  turn was triggered by the artifact (seq 8); my [Fix Report] forward landed as seq 10
  at 23:58, after its context snapshot — so it reported "still awaiting [Fix Report]"
  and would have parked forever (fixer rests on human review; nothing else wakes it).
  Nudged on its edge (in_reply_to its msg 44, send id 47) to process seq 10 and close
  out [Triage Resolution].

## Root cause (triager-verified, file:line)

One design gap, two symptoms — `HandleIncludeDirective`
(source/slang/preprocessor/slang-preprocessor.cpp:3600):

1. **Space loss:** angle branch (:3608-3621) joins ordinary-token spellings with NO
   separator (`AdvanceRawToken(...).getContent()` at :3615) → `#include <with space.h>`
   opens `withspace.h`; comments vanish too. Loop also lacks a NewLine guard.
2. **Macro rejection:** the angle branch tests the RAW token (`PeekRawTokenType`,
   :3608), so `#define HEADER <simple.h>` + `#include HEADER` never enters it and dies
   at `Expect(StringLiteral)` (:3624) with E15102. C++ [cpp.include] forms header names
   from macro-expanded preprocessing tokens (whitespace implementation-defined).

## Fix direction (triager-recommended Approach A)

AfterWhitespace-aware token join + peek the EXPANDED token (one mechanism for both
defects): lexer sets `TokenFlag::AfterWhitespace` after whitespace AND comments
(slang-lexer.cpp:2505-2516) → comment→one-space, C++-conforming; precedent
`_readDirectiveMessage` join (:4091-4099). Approach B (raw-source slicing) = two
mechanisms + scrubbing traps, Approach C (HeaderName token type) ruled out — lexer is
context-free by design, `<` ambiguous without directive context. Coordinate with #14558
(token trivia) if it lands first. Acceptance: both repros green, new
tests/preprocessor/ tests (space operand, macro-expanded operand, comment
normalization), documented `//`/`/*` treatment.

## Chain

- Canonical thread: `gh-issue-shader-slang/slang-14821`.
- Triager: sess-1796244240306-433rx6 (ag-1780667166418-apezq5). Fixer:
  sess-1796246171387-iupobt (ag-1780667166439-vmjrwe). My bubble:
  sess-1796244119845-mg2h5r.
- 12:16 12-03 fixer [Side-find]: docs/generated warning-exit-code trio ("expected 2,
  got 0", 01-lex-preprocess + tokens bundles), A/B-confirmed pre-existing on master
  `21a7ec4c85`. Disposition: dedup'd into the #14338 ledger — all 4 fixtures are in
  draft PR #14442's 163-file set, each pinned `exit-code=0` (verified via paginated API;
  the gh 100-file cap initially hid them). Stale fixture expectations, not a tool
  regression; no filing, no action on PR #14828. Sent to the fixer (in_reply_to its
  msg 54, id 57).
- Lesson (turn-error recovery): a coworker canned-failure reply is a stalled handoff
  that is mine to chase — full re-dispatch on the sender's edge (in_reply_to the error
  msg) worked first try; verify landing via `ncl sessions messages` before assuming.
