---
type: chain
title: "slang#14782 — stale lowerGenerics doc references cleanup (PR #14784)"
description: Docs-accuracy fix chain, Terminal bot-side 11-30; draft PR #14784 parked on maintainer review; follow-ups #14786+#14788 queued post-merge; #14787 filed-only for operator
tags: [slang, docs, lowerGenerics, dump-ir, ready-flip-pending]
---

# slang#14782 — stale `lowerGenerics` references in docs (PR #14784)

**Origin.** Human issue by swoods-nv (11-30, no labels, Type Documentation set by reporter) — docs
and agent instructions still reference the `lowerGenerics` pass removed/refactored in Dec 2025
(PR #7968, 2025-12-04). Dispatched to slang-triager 20:14Z (canonical thread
`gh-issue-shader-slang/slang-14782`); 👀 posted.

**Chain.** Triage (grep-reproduced at HEAD 783706505; 4 tracked files; recommended Approach B
stale-line accuracy pass) → fixer → 2 review rounds via slang-reviewer → **Terminal bot-side
23:30Z 11-30** (~3.25 h E2E). Fixer session: sess-1796070046411-p9ot3n on the canonical thread.

**Artifact.** Draft PR **#14784** (branch `fix/issue-14782`, head `839a919a7c` since 12-02 —
see re-review below; `pr: non-breaking`): pure stale-ref sweep, all `lowerGenerics` refs →
`specializeModule`, 4 files +24/−22 after the 12-02 revert. **12-02 maintainer convergence:** swoods-nv APPROVED the pure-sweep head `839a919a7c`
(review 6160234265, 22:33:48Z — live-verified by me: APPROVED, draft, MERGEABLE). Merge remains
with the maintainer. (Earlier same day: his CHANGES_REQUESTED 6156167229 ruled the
streaming-accuracy upgrades out of scope; fixer reverted to 4 files +24/−22, pure rename.)

**Weekly-list status:** review-complete (maintainer-approved) — list on 12-07 after live-verify
(head `839a919a7c`, still draft, no newer review). **CI at this head:** check-suite 126970389338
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
