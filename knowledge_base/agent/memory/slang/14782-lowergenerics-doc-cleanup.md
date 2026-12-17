---
type: chain
title: "slang#14782 — stale lowerGenerics doc references cleanup (PR #14784, MERGED 12-04)"
description: Root chain TERMINAL 12-04 (PR #14784 merged, issue auto-closed); follow-up stream-accuracy draft PR #14863 (Closes #14786) awaiting maintainer review; #14788 queued after; #14787 filed-only for operator
tags: [slang, docs, lowerGenerics, dump-ir, merged, followup-14863]
---

# slang#14782 — stale `lowerGenerics` references in docs (PR #14784)

**Origin.** Human issue by swoods-nv (11-30, no labels, Type Documentation set by reporter) — docs
and agent instructions still reference the `lowerGenerics` pass removed/refactored in Dec 2025
(PR #7968, 2025-12-04). Dispatched to slang-triager 20:14Z (canonical thread
`gh-issue-shader-slang/slang-14782`); 👀 posted.

**Chain.** Triage (grep-reproduced at HEAD 783706505; 4 tracked files; recommended Approach B
stale-line accuracy pass) → fixer → 2 review rounds via slang-reviewer → **Terminal bot-side
23:30Z 11-30** (~3.25 h E2E). Fixer session: sess-1796070046411-p9ot3n on the canonical thread.

**Artifact.** PR **#14784** (non-draft since 12-04 18:44Z; branch `fix/issue-14782`, head `839a919a7c` since 12-02,
see re-review below; `pr: non-breaking`): pure stale-ref sweep, all `lowerGenerics` refs →
`specializeModule`, 4 files +24/−22 after the 12-02 revert. **12-02 maintainer convergence:** swoods-nv APPROVED the pure-sweep head `839a919a7c`
(review 6160234265, 22:33:48Z — live-verified by me: APPROVED, draft, MERGEABLE). Merge remains
with the maintainer. (Earlier same day: his CHANGES_REQUESTED 6156167229 ruled the
streaming-accuracy upgrades out of scope; fixer reverted to 4 files +24/−22, pure rename.)

**12-04 update (18:45Z, from the #14784 ready_for_review disposition):** swoods-nv
**flipped the PR ready himself at 18:44:48Z** (ready-flip-pending resolved — no operator undraft
ask needed) and a master merge landed 18:46:17Z (`09fbc5b4341f`, parents 839a919 + master
7b10f4ee, no content change). The 12-02 approval (review 6160234265) **survived the merge** — the
REST API records its commit_id as the new merge head (GitHub re-bases the latest review onto
Update-branch merge commits); not dismissed at 18:47Z. dshreiner-nv requested as reviewer
(maintainer-side). Approver still paused=1 → first-event entry written to
`data/archive/approver-pause-queue.md` (confirmatory-only: human maintainer already approved and flipped
ready). Fixer chain sessions cost-stopped since 12-03 — branch-side pre-merge action, if any, is an
operator escalation.

**Weekly-list status:** ready-flip resolved (12-04, maintainer-side) — the 12-07 list entry should
move to merge-watch: live-verify approval standing + head, note the merge head if unmerged. **CI
at this head:** check-suite 126970389338
is the fleet-wave **priority-yield signature** (23:43:30Z: `wait-for-human-priority` failed, all
downstream jobs skipped behind the gate, `filter` green — fixer-dispositioned as infra, no bot
action; `retry-yielded-bot-ci` owns the rerun). Not a code failure — for the 12-07 listing treat
"green-where-run" as sufficient, or note the yield explicitly.

**Post-merge follow-up (routing delta 12-02, triager's call within the same fix chain):** the
streaming-accuracy content reverted out of #14784 joins the #14786 help-string source edits
(slang-options.cpp:1190/:1223/:1227) + command-line-reference regeneration in **ONE
stream-accuracy PR** by the same fixer session (`Closes #14786`; cross-ref #7776) — branch
`fix/issue-14786` already at head `3d89dbf850`, verification battery green, stacked for a
trivial rebase; stays draft-held until #14784 merges, then fixer rebases + opens it, CI +
check-cmdline-ref, [Fix Report] on the thread. One factual purpose, matching the maintainer's
scoping discipline.
**#14788** stays separate (regeneration mechanism), queued after. Earlier routing (Orchestrator
22:45Z 11-30): fold, don't widen #14784 mid-review — the reviewer-driven nit-2 pull-in
(commit c2e60bfd9c) was itself reverted in the 12-02 sweep; CLAUDE.md:495/:501 content rides
the stream PR now. #14782 auto-closes on
merge only if the PR carries a Fixes link — verify; else close manually per the
draft-PR-no-auto-close rule (but closing is maintainer-side for issues; post a resolution
comment).

**Related, separate:** **#14787** (warn on unmatched `-dump-ir-before/-after` pass names) —
filed-only, new fixer chain = operator's call, on the operator weekly list. See
[14787-dump-ir-pass-name-warning.md](14787-dump-ir-pass-name-warning.md).

**Timers.** One-shot recheck `2026-12-07` (triager-owned): nudges fixer only for the post-merge
#14786/#14788 follow-up gap; watches #14787 for maintainer signal. After that: parked on webhooks
(PR review/merge events route via pr-mappings to the fixer session — fixer called
report_pr_created on #14784).

**12-04 19:25Z — TERMINAL (Main-verified live): PR #14784 MERGED by swoods-nv**
(squash → master **`1e0029e348`** "Remove stale references to lowerGenerics from documentation
(#14784)", 19:23:55Z); **issue #14782 auto-closed via `Closes #14782`**. Worktree wt-slang-14782
removed, sentinel cleared. **Routed #14786 stream-accuracy unlock proceeding:** fixer rebasing
fix/issue-14786 onto the new master (head was `3d89dbf850`), then draft PR → CI → [Fix Report] on
the triager thread. #14788 after it; #14787 stays filed-only watching for maintainer signal;
triager's 12-07 recheck covers any follow-up gap. Chain #14782 closed.

**12-04 22:2xZ — follow-up landed as draft PR #14863** (triager report 22:20Z, live-verified
by me: head `81f4d6b158`, draft, MERGEABLE; `Closes #14786`; 8 commits, 7 files +218/−37;
pr-mapped to the same fixer session, webhooks route). Content: stream-accuracy
docs/usage/help-string fixes + `DumpIrStreamContract` pinning test (**pins the exact silence
#14787 proposes to change** — cross-ref PATCHed onto #14787 status cmt 7294254720; test flagged
droppable in the PR body, fixer files that follow-up if dropped). Review converged bot-side
(round-1 REQUEST_CHANGES → round-2 APPROVE_WITH_NITS, all named edits applied; reviewer
independently re-ran the 731-test suite green in their own build). Awaiting maintainer review;
CI pending after a priority-gate yield. **Ready-flip pending — candidate for the next weekly
undraft list after live-verify.** #14863 merge → #14788 (ir-instructions bundle regen +
re-grep) by the same fixer session → [Fix Report]s.

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
