---
type: chain
title: "slang#14727 — Compound shift assignment (<<=, >>=) rejects enum-typed shift counts"
description: Bot-filed 11-25 by the #14722/PR #14725 chain as a residual-gap follow-up; FILED-ONLY until 12-17 maintainer direction (jkwak-work/csyonghe) re-opened it — extension of PR #14725 in flight via the owning fixer session
tags: [slang, enum, compound-assignment, shift-operators, filed-only]
---

# slang#14727 — compound `<<=`/`>>=` rejects enum-typed shift counts

**Filing (11-25 20:45Z).** nv-slang-bot, labels `reproduced`. Terminal filing by the
**#14722 → PR #14725 chain** (that chain's sessions were still active on
`gh-issue-shader-slang/slang-14722` at filing time): the body carries the full verification
signature (master `f666576d`, repro on master AND on PR #14725 head `49e042e`, root cause,
fix direction), so per the #14548 rule its `issue_opened` is a **self-echo — no triage
dispatch was made** (verified: the only 14727 session at webhook time was my own bubble,
sess-1795639533843-rksjpo, seq-2 inbound = the webhook itself).

**The bug.** `x <<= SomeEnum` / `x >>= SomeEnum` fail E39999/E40022 while `x << SomeEnum`
compiles after #14725: `operator<<=`/`operator>>=` exist only as generic
`__generic<L, R : __BuiltinIntegerType>` overloads in `core.meta.slang` (`kShiftOps`,
~:3353), and compound assignment resolves the `operator<<=(inout L, R)` function directly
(never desugared to `x = x << y`, see #14038) — so the enum fails interface conformance
before coercion could apply the enum-to-tag conversion.

**Fix direction (from the filing).** Mirror #14725 for the compound forms: concrete per-type
`operator<<=`/`operator>>=` overloads with the shift amount fixed to `int`. Watch the
`OverloadRank` precedent from the flag-enum compound fix (#11627) so enum-accepting forms
don't make `int <<= int` ambiguous. When fixed, update the pin test
`tests/diagnostics/enum-shift-compound-assign-14722.slang` (added on PR #14725 at
`49e042e`) to expect success.

**Disposition: FILED-ONLY.** No triage chain, no fixer, no public bot posts. Fixer start is
operator/maintainer-gated per [the filing
policy](../orchestrator/filing-verified-issues-policy.md). Coordination note for whoever
GOes it: PR #14725 was still unmerged at filing time — check its merge state first; the
maintainer may prefer extending its scope over a second PR in the same `core.meta.slang`
section. Related: #14401 (generic ILogical shifts), #13075 (unscoped enum conversions).

**Re-opened by maintainer direction (12-17 18:41Z).** jkwak-work (MEMBER; discussed with
@csyonghe) replied directly to the #14725 chain's 12-16 disposition comment
([cmt 7816826365](https://github.com/shader-slang/slang/issues/14727#issuecomment-7816826365),
**no literal @nv-slang-bot mention** — verified live, unedited; no host `fix_requested`):
"Discussed with @csyonghe — This seems to be oversight and we should support this".
Routed to the owning fixer session (sess-…-m0glpq, thread `gh-issue-shader-slang/slang-14722`,
pin+thread recipe, delivery verified by its 18:54Z GitHub reply) per the bot-filed-issue owner
rule, with posting authorization on the #14433 precedent (maintainer's direct reply to the bot's
own disposition on a bot-filed issue authorizes the chain to answer there). The fixer read
"this" as the pinned enum-left-operand boundary, posted its plan (C++-style tag-shift semantics
written back through the enum lvalue; E30047 pin → positive coverage) and is extending open
PR #14725. The "can be closed as fixed by #14725" framing is superseded.

**Formal fix request + delivery (12-17 evening).** 20:22Z: host recorded `github.fix_requested`
(jkwak-work added the `bot-fix` label) — I forwarded it to the same owner fixer session (pin
recipe, msg id 71). By 19:58Z that session had already delivered the maintainer-directed
extension: head `77221a476` on PR #14725 (two `__EnumType`-constrained compound overloads,
C++-style tag-shift written back through the enum lvalue), round-5 peer review dispatched to
slang-reviewer, CI run 5014436619x in flight. The host gate is satisfied — #14727 can close as
fixed by #14725 once the round-5 verdict lands and the PR merges.

Reported to the operator (dashboard) 11-25 with the filed-only disposition.
