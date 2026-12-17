---
type: project
title: "slang#14875 — replace DIAGNOSTIC_TEST with TEST in slang-test"
description: Chain record for slang#14875 — maintainer-filed keyword-unification cleanup; triaged 12-05, fixer dispatched by triager, sequencing gate on #14867/#14870
---

# slang#14875 — Replace DIAGNOSTIC_TEST with TEST in slang-test

Maintainer-filed (jkwak-work, MEMBER, 12-05 03:30Z), unlabeled, no comments at dispatch. Follow-on in
the test-harness cleanup series: #14864 (category removal; our draft PR #14870; maintainer's own PR
#14867) and #14867. Enhancement / P2 / severity low / component CI (test harness).

**Chain path:** webhook 03:30Z → eyes reaction 717976205 → dispatched slang-triager 03:31Z → triage
report 03:36Z (comment by nv-slang-bot on the issue; memo at
`/workspace/inbox/a2a-1796441812511-mnscrl/triage-14875.md`, copy at
[triage memo](triage-memos/triage-14875.md)) → triager handed off to slang-fixer directly 03:37Z
(sess-1796441821213-7i78w6, canonical thread, via triager→fixer wiring — no Orchestrator relay needed).

## Verified facts (triager, HEAD 302406583, 2026-12-05)

- `DIAGNOSTIC_TEST` only sets `TestOptions::Type::Diagnostic`; read in exactly 2 places:
  `_areResultsEqual` slang-test-main.cpp:2856-2869 (line-number-insensitive `.expected` compare,
  ~25 users) and `runTest` :6564-6576 (requirement-collection special case — the dxc-less-Linux
  failure class; #14867's direction removes it).
- Counts: 1,829 lines / 1,197 files (issue said 1,823/1,194, ±0.3%). Issue MISSED: ~12
  `(dxc)`/`(smoke)` category-prefixed lines (removed by the category PRs) and the
  docs/generated/tests/_meta regeneration infra (~1,021 files under docs/generated/tests/**).
- No CRLF hazard (0 of 40 sampled files contain CR).
- Unknown test keywords are silently SKIPPED today → issue's "optional" clear-error step 5 is
  required hardening (prevents silent test loss on missed references).
- Recommended: Approach A (single big-bang scripted rename + type removal) with (1) individual audit
  of the ~25 `.expected` diagnostic tests, (2) unknown-keyword hard error, (3) handle 11 DISABLE_
  variants + ~12 category-prefixed lines, (4) update docs/generated regeneration infra.

## Sequencing gate (RESOLVED 03:57Z)

Fixer chose to stack on **#14867 (maintainer's PR, head 9439d4f54c5d)** — branch `fix/issue-14875`.
If #14870 (our draft) lands instead, fixer rebases. Codex-approved plan (3 rounds): rename predicate +
typo-family disposition, 0-hit repo-wide gate, `runTest` branch :6440-6461 in scope. Build running.

## Progress (05:50Z)

- **Draft PR #14877** opened 05:48Z by the bot: head `29c3ad2e` (15 commits, 2,705 files), branch
  `fix/issue-14875`, base `master` — STACKED on unmerged #14867 (head `9439d4f54c5d`), so the merge
  diff includes #14867's commits; rename layer = 4 commits (8775ab9 → c9b4c0d → ca28e9c → dcf65ad).
  pr-mapped to fixer sess-1796441821213. Explanation comment posted 05:50Z.
- Fixer claims: PRE/POST suite set-identical (16,378 tests, 21 pre-existing host failures), 23
  audited `.expected` tests green, 0-hit keyword gate clean.
- Reviewer dispatched ([Fix Review Request] from me msg 45 + the fixer's own handoff — both landed
  in the single thread-keyed reviewer session sess-1796449891761-93n4xo, created 05:53Z, ETA 20-30 min).
- Fixer's close-out: all 3 codex stages approve (PLAN ×3, CODE ×2 w/ 2 advisory fixes, OUTPUT ×3);
  label `pr: non-breaking`; merge-order note (#14867 first, then #14877) posted on PR + issue.

## Review r1 (verdict 06:53Z, sess-93n4xo)

**REQUEST_CHANGES — 0 bugs, 8 gaps, 5 clarity comments + 1 addendum.** Reviewer A ran on
open-weights (glm-5.3) per policy; Devin timed out at the 15-min cap (2,705-file stacked diff —
best-effort skip); clarity pass redundant (embedded in A). Stack-scoped review: diff
`64363880bed9..29c3ad2e5e66` (#14867 head advanced mid-review; fixer re-merged to b040716b85cd).

Independent verification (L40S host, fresh builds): keyword gate confirmed (0 live refs), hard
error confirmed behaviorally (4 fixtures), 25/25 `.expected` audits green, PRE/POST suites
set-identical (+1 executed = preproc-lex-failure-2 filecheck line, +128 ignored = typo'd disables
now visible). No overstated fixer claims.

Real gaps for the fixer: (1) zero test coverage of the new fail-the-file keyword check
(slang-test-main.cpp:914); (2) broken `//DISABLE_TEST:TEST:SIMPLE:` in class-keyword.slang:1;
(3) 12 disabled lines with space-after-colon folding into command name (ptr-member-func.slang et
al.); (4) unterminated-string-literal-eof.slang:11 silently switched to byte-exact compare
(adjudicated advisory — deliberate keep, verified green); (5) dead `ParseDiagnosticUtil::areEqual`/
`IgnoreLineNos` machinery; (6) diagnostic-annotation-util.h:123 non-exhaustive example wrong;
(7) whitebox-coverage.js:134 rename made prompt guidance self-contradicting (false "TESTs validate
locally"); (8) regenerate.py:2677 lint retains dead `DIAGNOSTIC_` alt, lacks `DISABLE_`; addendum:
conformance README.md:200 teaches `//IGNORE_TEST` spelling that now hard-fails.

## Review r2 (verdict 08:28Z) — APPROVE_WITH_NITS, adjudicated LAST ROUND

0 bugs / 4 gaps (all doc-accuracy one-liners: shape-rule comment self-counterexample
test-keyword-util.h:16, README:118 TEST_INPUT exemption misstated, kSuggestedDiagTestDirective
omits `,non-exhaustive`, optional end-to-end spawn test for the wiring) / 1 question
(class-keyword `diag=CHECK` vs `.expected` — adjudicated: keep `.expected`, inert until
re-enable, premise dead per probe). Adjudication: apply one-liners, NO further review round.
All 7 actionable r1 findings verified fixed at d5f24fec; 3rd independent suite run parity
(21 pre-existing failures set-identical, +3 unit tests). Devin timed out again (15-min cap);
clarity embedded in A.

**Base merged:** #14867 squash-merged to master 06:26Z by jkwak-work (553d7a50b3) — sequencing
gate SATISFIED. Squash ⇒ branch shares no master history: the PR GitHub diff (2,712 files)
collapses only after the branch merges master / rebases — **do that before maintainer review;
conflict resolution must not resurrect files #14867 deleted (squash-retarget trap).**
(#14870, our #14864 draft, was closed 03:47Z — superseded path resolved.)

## TERMINAL bot-side (Fix Report 09:26Z)

Final head `5753321b37` (22 commits on PR #14877, diff collapsed to the rename layer: 2,332 files
after master merge `abd73c9c46`). Suite 16,381 tests / 16,360 passed / identical 21 pre-existing
host failures; unit 735/735 incl. 4 keyword tests (one drives real slang-test end-to-end). r2 nits
applied (5f6fadc one-liners + spawn-based wiring test); CI re-triggered (run 47504266259); issue
comment updated to converged state. **Process lesson (fixer-recorded): the master merge's --ours
resolution silently dropped half of #14876 (CUDA device order key) — green suites did NOT catch it;
the independent codex CODE_REVIEW did, and 5753321b37 restored it.** Held as draft for maintainer
review; ready-flip → weekly undraft list. Wake paths: PR webhooks (pr-mapped to fixer
sess-7i78w6), supervise ticks, issue comments.

## TERMINAL — closed COMPLETED (12-10 10:26Z)

Issue #14875 closed COMPLETED 10:26:27Z by jkwak-work merging his own superseder **PR #14976**
(merged 10:26:26Z). Chain archived at supervise tick 476 (state key dropped; closed total 1,476).
The queued approver-queue entry for #14976 (approver-pause-queue.md) is moot — the PR merged
without a bot approval pass.

## TERMINAL — superseded by maintainer (12-10 02:18Z)

(12-09: maintainer greenlight "I discussed with Tess, and she agreed to go with this proposal"
(issue comment 7562330516) relayed to fixer; fixer acked on the issue with a one-line pointer to
PR #14877 (comment 7562406120).)

Maintainer jkwak-work **closed draft PR #14877 unmerged (citing response latency)** and re-authored
the change himself in **PR #14976** (OPEN, "Replaces #14877") — adopting this PR's reviewed design:
deprecation-warning alias with grace period (his own review-comment direction), the unknown
test-shaped keyword error, the 142-lines/94-files silent-skip numbers from our review. Our r1/r2
verification evidence (suite parity, `.expected` audit, keyword gate) stands for the review of his
PR. Tracking issue **#14970** (bot-filed per his ask; flip warning→error after the grace period) —
filed-only Terminal per filing policy, no triage dispatch on its webhook.

Chain rest: none. #14976 is human-authored — no bot review dispatch; a maintainer review round
there belongs to his process. Fixer kept the uncommitted grace-period work as wip commit
51273f574d on local branch fix/issue-14875 in the base clone; worktree cleaned up.

## Pending (human)

1. #14976 merges on the maintainer's own review process (webhooks on it route MODE=pr-review-fix
   only on a real bot mention). Its 12-10 03:20Z `pr_ready_for_review` (opened) webhook was NOT
   forwarded — slang-pr-approver paused=1 — and is queued in data/archive/approver-pause-queue.md for
   pinned re-dispatch on unpause (approver note 1 there: weigh whether an approval pass is wanted
   at all on a maintainer-driven replacement of our own PR).
2. #14970 fires after the grace period — that chain starts from its own webhook then.
2. #14867 must merge before #14877 can (or fixer rebases if #14870 lands instead).
3. Maintainer review; ready-flip → weekly undraft list (no per-PR ask).

## Follow-up filing (12-09)

- Chain filed **#14970** (21:10Z, nv-slang-bot): flip the `DIAGNOSTIC_TEST` deprecation warning to
  the fail-the-file error + remove the keyword after #14877 lands (the grace period scoped out in
  PR #14877 discussion_r4863612247). Held FILED-ONLY — hard dependency on unmerged #14877, no
  maintainer fix request. Record: [14970-diagnostic-test-deprecation-flip.md](14970-diagnostic-test-deprecation-flip.md).

## Sessions

- Orch: sess-1796441424299-a7q0yl (main)
- Triage: sess-1796441472478-95qay1 (slang-triager)
- Fixer: sess-1796441821213-7i78w6 (slang-fixer)

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
