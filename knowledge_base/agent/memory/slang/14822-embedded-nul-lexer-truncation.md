---
type: chain-record
title: "#14822 embedded NUL byte truncates lexing — fixed in draft PR #14825"
description: Maintainer-filed lexer bug; fix chain complete, PR parked on tangent-vector re-approval with auto-merge armed
tags: [slang, lexer, regression, chain]
---

# #14822 — embedded zero byte discards rest of file

**Filed:** tangent-vector, 12-02 (maintainer; not a stand-down — R6). No labels at intake.
**Classification:** bug / regression from #7475 (2025-06-18 defensive arm) / frontend (lexer) / P2.

## Chain

- Triaged 12-02: `_advance` (source/compiler-core/slang-lexer.cpp:389) teleports `m_cursor = m_end` on a NUL after diagnosing it. Approach A recommended: drop only the `c == 0` arm, keep all #7467/#7475 bounds checks. Triage comment 7358361168; labels `reproduced`+`regression`, Issue Type `Bug`.
- Fixed in draft **PR #14825** (fix/issue-14822, head `21a7ec4c85` on master `c42da4bd21`, mapping registered): 4 files +37/−5, 5 commits. Fix + `case 0:` literal diagnostic arms + policy comment/SLANG_ASSERT at old clamp + dead `_peek` NUL→kEOF lines deleted + 3 raw-NUL fixtures (tests/bugs/gh-14822-*.slang: top-level, in-literal, in-comment), each verified failing on unpatched master. Comment test is SIMPLE -E filecheck (not COMPARE_COMPUTE) because render-test NUL-terminates source (slang-support.cpp:300).
- Review: slang-reviewer round 1 APPROVE_WITH_NITS, all 7 findings applied, no round 2. tangent-vector approved first head `605a7ced1f`; nit push auto-dismissed it.
- 12-02 23:13: CI caught a real formatting miss (clang-format: two literal-NUL diagnose calls on one line) — fixed and pushed at head `1c0aa7e269`, fixtures re-verified green, explanation comment re-stamped.
- **Parked on:** tangent-vector re-approves head `1c0aa7e269` — squash auto-merge armed. mergeState was BEHIND (may need master merge, not rebase — #12194 rule). Webhooks route to fixer session via pr-mappings; /supervise-issues walks CI/master-staleness.
- **12-03 17:33Z:** fixer merged master into the branch (merge commit `f5fd22dc0f`, no rebase/force-push) — cleared BEHIND, CI green on new head.
- **12-04 09:04Z (park-recheck):** master had advanced 7 more commits → `mergeable_state: behind` again, approval still DISMISSED, no maintainer activity. Dispatched the fixer (session `sess-1796244522136-6o33ow`, seq 40) for a second master merge. **Ordering rule (the 12-02 trap):** repo has dismiss-stale-reviews-on-push + require-up-to-date, so the branch update MUST land while the approval is still dismissed — push-after-re-approval re-dismissed it; update-first leaves the re-approval as the single remaining action and the merge fires on it. Master advances ~daily, so each recheck may need a fresh master merge until tangent-vector returns.
- Triager closed its stage 12-02 23:10 ([Triage Resolution] received); PR carries `Closes #14822`.
- **Side-finding split out:** #14829 (even-length-NUL→UTF-16 misdetection, pre-existing) — bot-filed terminal filing, see [14829-bomless-utf16-nul-misdetect.md](14829-bomless-utf16-nul-misdetect.md); NO triage dispatch on its issue_opened (#14548 self-echo rule).

## Terminal state

**✅ MERGED — PR #14825 squash-merged by tangent-vector 12-04 11:25:48Z** (PR head e94411c24f, merge commit 75c4ead2fb; squash commit message carries the fix). Issue #14822 auto-closed (completed). Timeline of the final unblock: 12-04 09:04Z park-recheck dispatched a second master-merge (master had advanced 7 commits past the 12-03 merge); tangent-vector re-approved and the armed auto-merge fired same morning — ~35h stall resolved within ~2h of the branch being made current. Fixer worktree cleaned, sentinel cleared; #14829 GO handed off same minute (see [14829 record](14829-bomless-utf16-nul-misdetect.md)).
