---
type: chain
title: "slang#14722 — enum-typed shift count rejected; draft PR #14725 (rework round 2, maintainer redesign applied)"
description: Chain complete bot-side 12-17: draft PR #14725 head 56eaa0728, peer APPROVE r4, maintainer redesign applied — fix in tryJoinEnumSubjectWithTagType enum→tag decay. Ready-flip pending (weekly undraft list); follow-up #14727 resolved by the fix.
tags: [slang, enum, shift-operators, generics, tag-type, 14722, 14725, tangent-vector]
---

# slang#14722 — enum shift count / draft PR #14725

Bug: shift operators (`<<` etc.) reject an enum-typed shift count — the enum should decay to
its tag type when matched against the generic integer-ish constraint. Fix PR **#14725**
"Fix shift operators rejecting an enum-typed shift count" (branch `fix/issue-14722`,
**draft**, opened by the chain ~2026-11-25).

**Maintainer redesign (tangent-vector, REQUEST_CHANGES, review 6380114087):** round 1 put
concrete shift overloads in the core module; maintainer required the fix in **generic
argument inference** instead. Rework round 2 (fixer [Report] msg 48, 2026-12-16 22:03Z,
verified head on GitHub):

- Core-module shift overloads **reverted** — both meta files byte-identical to master.
- Fix moved again in **round 3** (2026-12-17 01:58Z, head `186850ea2`, verified on GitHub):
  round-2 placement in `_tryJoinTypeWithInterface` caused two blocking regressions the peer
  reviewer confirmed (optional-constraint inout regression; type-default conformance bypass);
  decay moved to the witness-constraint join's only sound site `tryJoinEnumSubjectWithTagType`,
  gated on: required constraints only, enum subject, `[builtin]` interface, type param solved
  from a value argument (`ArgState::SolvedOrdinaryArg`), guarded `getTagType`; argument
  coercion always arbitrates. Pinned regression tests: optional inout CHECK:8; `Holder<>` /
  `Holder<E>` both E38029; cyclic enum → E40002 no crash. All r2 gains preserved; suites
  green with SPIR-V validation (enums 129/129, generics 507/507, diagnostics 1166/1166,
  language-feature 4320/4320); CI run 49955090223; slang-reviewer round 3 dispatched.
- **Round 4 (2026-12-17 05:47Z, head `56eaa0728`, verified on GitHub):** 0 open bugs —
  round 3 was test-coverage + comment-precision. Added: discriminating `[builtin]`-gate pin
  (`IInteger` public-interface tag-conformance case, proven by revert drill), 8/64-bit tag
  coverage + `>>=` (CHECKs 5/6/960), six comment-precision fixes; only a behavior-preserving
  gate-shape refactor. CI run 49986398290; slang-reviewer round 4 dispatched.

**Follow-up #14727** (compound shift-assign residual, root cause `kShiftOps`): filed by this
chain 2026-11-25 with full verification in body; disposition `advisory:filed-only` — fixer
dispatch held per filing policy (report to operator; low-severity residual). Rework comment
posted (issue comment 7787192310).

**Terminal (2026-12-17 06:28Z, fixer [Fix Report] msg 66):** chain complete bot-side.
Round 4 APPROVE (0 open findings from any reviewer; 10-probe matrix verified both r2 bugs
stay fixed and the gates hold; maintainer scorecard met). Final head `56eaa0728`: 9 files,
+409/−5 (2 source, 7 test); core-module files byte-identical to master (r1 overloads fully
reverted). Suites green with SPIR-V validation (enums 129/129, generics 507/507,
diagnostics 1166/1166, language-feature 4320/4320). Issue status posted (issue comment
7797341346); HTML walkthrough delivered; #14727 resolved by this fix (supervisor-state
disposition re-tokenized `maintainer-driving`). **Ready-flip pending — add to the weekly
undraft list** (draft flip + merge are human decisions; GitHub-side formal review remains
tangent-vector's CHANGES_REQUESTED, which the rework answers — maintainer re-review needed).
CI run 49986398290 on final head (results arrive as webhook; verify green at final head
before listing).

**Reopened — #14727 extension (12-17 evening):** jkwak-work (discussed with csyonghe)
commented on #14727 18:41Z: enum-lvalue compound shifts (`e <<= 1`) are an oversight and
**should be supported** — a gap beyond the shift-count fix (PR #14725's inference decay
covers enum *counts* only). Bot acked 18:54Z pinning that boundary. Fixer is extending the
fix/issue-14722 branch: **enum-lvalue compound shift overloads added to core.meta.slang**
(core-module overloads are the right layer for this shape — unlike the r1 shift-count
overloads the maintainer redirected). Build in flight 12-17 19:17Z (ETA ~25 min), then
probes + suites; same draft PR #14725 carries the extension. #14727 stays open until this
lands. **Extension delivered 12-17 19:58Z at head `77221a476` (verified on GitHub):** two
`__EnumType`-constrained compound overloads in core.meta.slang (the `operator|=`
family's missing sibling); layer argument: inference can't own the write-back because an
`in out` binding is exact-match (the R1 carve-out, argued in plan + PR body). E30047 pin
deleted per maintainer direction, replaced by positive coverage; suites green with SPIR-V
validation (enums 130/130, generics 507/507, diagnostics 1165/1165, language-feature
4321/4321); CI run 50144366145; slang-reviewer round 5 dispatched. Delta comment on #14727
(7818988157) + reply to jkwak-work (7817157722); PR title/body refreshed to cover both halves.
**R6 delivered (12-17 22:20Z, head `d6039c752`, verified on GitHub):** r5-confirmed bool-tag
bug fixed — `where E.__Tag : IArithmetic` on both compound overloads (front-end rejects bool
tags naming the nonconformance; runtime-count shape pinned); all 5 coverage gaps + 9 clarity
items applied; integer-tag compound support unchanged. Suites green with SPIR-V validation
(enums 131/131, generics 507/507, diagnostics 1166/1166, language-feature 4322/4322); CI run
50168028251; slang-reviewer round 6 dispatched.

**`bot-fix` label on #14727 (12-17 20:30Z):** formalizes the fix request; the fixer session
is the recorded fix chain for #14727, and the requested extension is already delivered at
head `77221a476` — its 18:54 issue reply was edited in place to the landed state; fix-report
rolls up the label when r5 lands, then the issue closes as fixed by #14725.

**Terminal for the extension too (2026-12-17 22:52Z, [Fix Report] msg 88):** round-6 peer
verdict APPROVE, 0 findings (reviewer's own probes verified every r5 item closed at head).
Final head `d6039c752`, 12 commits — inference rework (`tryJoinWithEnumTagTypeAsSubject`) +
two `IArithmetic`-gated `__EnumType` compound overloads (bool-tag hole closed; facet-discovery
route pinned re-proof-rejected) + 8 test files. Suites green with SPIR-V validation (enums
131/131, generics 507/507, diagnostics 1166/1166, language-feature 4322/4322). PR body carries
`Fixes #14722` + `Fixes #14727` (verified on GitHub). CI run 50168028251 on final head
(results as webhook). **Both loops converged — the whole chain (original r4 + extension r6
APPROVEs) rests as a draft with the maintainers; un-draft/merge/close are human decisions.
Ready-flip pending on the weekly undraft list — confirm final-head CI green before listing.**

**Infra note (12-17):** a critique-gate hook misfired on the r4 push batch — claimed it
blocked "PR creation (attempt 1 of 3)" when no PR creation was attempted (PR existed since
11-25; likely the push/synchronize event routed into a fresh inbound batch whose state reset
wiped recorded approve rounds). Fixer used the gate's in-session escape hatch instead of
re-running 3 approve rounds on byte-identical artifacts. **If an admin escalation ping fires
("attempt 3 of 3"), it is this hook misfire, not blocked work** — don't treat it as a stuck
PR-creation chain.

**Next-action:** slang-reviewer round-4 verdict → on APPROVE the fixer sends [Fix Report];
draft flip is a human/maintainer call (weekly undraft list, no per-PR ask). Fixer session
`sess-1795636630559-kb6v5n` owns the canonical thread `gh-issue-shader-slang/slang-14722`;
PR webhooks route via pr-mappings.

Verify-from: PR #14725 state on GitHub is the system of record.
