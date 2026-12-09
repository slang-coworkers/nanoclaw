---
type: project
title: "#14653 slang-test old-format target-arg warning -> error (PR #14853)"
description: Chain record for slang#14653 / draft PR #14853 — old-format slang-test target args flipped from grace warning to hard error; TERMINAL bot-side 12-04, parked on human review
---

# slang#14653 — slang-test: turn the old-format target argument warning into an error

Maintainer-filed (jkwak-work, MEMBER, 11-20): once PR #14561's grace period ended, enabled old-format
`COMPARE_COMPUTE`-family target args (`-cpu`, `-vk`, …) must fail the test with an error instead of warning.

**Chain path:** triaged 11-20 (parked 2 weeks — base PR #14561 unmerged) → one-shot re-check `t-7cfda9`
fired 12-04 03:18 (gate: #14561 merged 11-20, no self-fix, no fix PR) → fixer dispatched on
`gh-issue-shader-slang/slang-14653` (sess-1796354281915-21vls3) → draft PR #14853 → 3 review rounds →
TERMINAL bot-side 12-04 10:15Z; parked on human review.

**Fix (final head 55e6026747, 14 commits):** grace warning in `_addTestLine` → hard error naming the
`targets=` option; rule extracted into `checkTestLineTargets` (test-target-util), pinned by a new unit
test (731/731). 96 old-format lines under `tests/` converted (3 never-running wave lines restored as
enabled; wave-broadcast vk leg re-enabled — the via-GLSL rationale was disproven on the L40S; wave-shuffle
vk leg genuinely fails E36107 and stays disabled). The nightly's second gather root migrated too:
151 files under `docs/generated/tests/` + every generator prompt that taught the old format.
README/CLAUDE.md/copilot-instructions/reviewer-agent docs aligned ("fails the test with an error").

**Review history:** r1 REQUEST_CHANGES — blocking find: the nightly gathers `docs/generated/tests`
(`-test-dir`, nightly-slang-test.yml:175), so 151 generated old-format lines would go red post-merge;
found independently by the reviewer and Devin, missed by Reviewer A. The fixer first assessed it
by-design, then retracted (corrected in the PR, with the reviewer, and in memory) and fixed it
(75020b151a + b03d651602). r2/r2b APPROVE_WITH_NITS; every named edit verified by the reviewer's
close-out at the final head.

**Numbers:** regular suite 16328/16349 with 21 failures proven byte-identical to pristine master;
nightly-shape run over docs/generated/tests: exactly 151 "Invalid test line" gather errors at
baseline → zero after, post-migration failures a strict subset of baseline (stash drill), expected-failure
consumption 62→67, matching across two reviewer Release builds.

**Park (12-04):** draft PR #14853, `pr: non-breaking`, jkwak-work auto-assigned shepherd (board-sync) +
review-requested. ~~Ready-flip → 12-07 weekly undraft list~~ **superseded 12-08 by maintainer hold.**

**Maintainer hold (12-08 21:46Z, issue cmt 7532265664):** jkwak-work cannot merge the error flip yet —
many pre-change PRs still use the old format; he will wait a few more weeks until they drain. PR #14853
stays DRAFT; **NO ready-flip** (row marked maintainer-deferred in the undraft ledger). One-shot drain
re-check task `i14653-drain-recheck` ~2026-12-30; webhooks deliver any earlier engagement. Watchers CI-side post-merge: dx12 wave-broadcast leg (first
Windows execution) + the real nightly. No other timer — maintainer-owned park.

**12-08 21:47Z — conflict resolution on maintainer ask:** jkwak-work also commented on the PR
("@nv-slang-bot resolve the merge conflict to the master branch"); fixer pushed merge commit
`4ddefba73b` (plain merge, no rebase), taking master's category-free shape (#14867) with the branch's
targets= content, fixing #14913's two-arg `reportError` vs the narrowed lambda, and converting 4 NEW
old-format lines that landed on master since the base (the drain problem in action). Verified at the
merge head: build green, unit 734/734, probes fire the new error; CI run 48173604461; ack reply
issuecomment-7533048183; parked 5-bullet cmt 7029228482 reads maintainer-hold. Head is now 4ddefba73b.

**Side-find:** `regenerate.py lint` fails with 2 findings-YAML parse errors on master (breaks the
check-doc-gaps lint gate) — routed to slang-triager 09:46Z; pre-existing, out of PR scope.

**Lessons:** reviewer recorded shared learnings — docs/generated/tests is a second slang-test gather
root (a clean regular-suite run proves nothing about other gather roots) + the colon-attached `:-cpu`
scan-boundary gotcha. Fixer container note: `extras/formatting.sh` no-ops in the coworker container
(`clang-format-17 --dry-run --Werror` is the real check).

**Links:** issue cmt 7029228482 · PR #14853 · explanation cmt 7402818686 · CI run 47311394732.
