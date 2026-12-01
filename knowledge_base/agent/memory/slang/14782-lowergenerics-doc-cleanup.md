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

**Artifact.** Draft PR **#14784** (branch `fix/issue-14782`, final head `5713b2e8ff`, 7 commits,
5 files +48/−41, `pr: non-breaking`, MERGEABLE, live-verified 11-30 23:5xZ): all 24 stale
`lowerGenerics` refs → `specializeModule`; IR-dump capture model corrected to stderr end-to-end
(round-1's top finding — every previously documented stdout capture produced an empty file);
generated-test naming rule now teaches the `SLANG_PASS` call-site reality. Review round-2
APPROVE_WITH_NITS applied in full, no further round. **Ready-flip pending — on the 12-07 weekly
undraft list** (CI run 46533814180 re-triggered at final head: confirm green before listing).
Owner: fixer session above; issue status comment 7292501211 PATCHed to the final verdict.

**Post-merge follow-up (approved, same fixer session, one small docs PR):** **#14786**
(-dump-ir writes stderr, docs claim stdout) — **scope delta 11-30 23:31Z:** the CLAUDE.md:495/:501
fix was pulled INTO #14784 itself (round-2 nit 2, commit c2e60bfd9c), so #14784's merge closes
that item; the follow-up's remaining scope is the slang-options.cpp help-string edits
(:1190/:1223/:1227) + command-line-reference regeneration (check-cmdline-ref green; cross-ref
#7776), extended to cover **#14788** (round-2 side-find: generated
`docs/generated/tests/_meta/prompts/.../ir-instructions _prompt.md:238` asserts stdout for
-dump-ir; generated artifact — needs bundle regeneration + re-grep; filed by the chain 11-30,
labels document+reproduced, status cmt 7295182895). Routing decision (Orchestrator 22:45Z): fold
both into the #14784 chain post-merge; do NOT widen #14784 mid-review (the nit-2 pull-in was the
reviewer's own round-2 ask, applied per verdict — not a mid-review scope-widen from my side). #14782 auto-closes on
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
