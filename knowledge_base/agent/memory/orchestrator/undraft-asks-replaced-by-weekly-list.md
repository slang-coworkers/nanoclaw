---
type: policy
description: Stop per-PR "un-draft?" asks to the operator; maintainers flip bot drafts themselves; one weekly list instead
---

# Un-draft asks: weekly list, not per PR (2026-11-03)

**Evidence:** on 11-03, slang had **206 open bot drafts**, 94 of them updated since 10-20. The operator has answered essentially
none of the per-PR "may #N leave draft?" asks (#13726 got 10, #13413 got 16, #13331 got 16, and #13982, #14023 and #13966 got 3 each). Meanwhile
**21 bot PRs merged since 10-20**, every one marked ready by a maintainer/shepherd (jkwak-work: #13988, #14090, #14079;
pdeayton-nv: #14111, #13850; and others).

**Rule:**
- The bot still never runs `gh pr ready` without a go-ahead.
- **Don't send per-PR un-draft asks to the dashboard.** When a draft is review-complete, record it as "ready-flip pending" in its
  chain record or in supervisor-state, and let the maintainer or shepherd flip it, as they already do.
- The operator gets **one weekly list** of review-complete bot drafts, and can answer in bulk ("un-draft all", or a list).
- The exception is a P0/P1 or a regression fix that needs a fast flip: one ask, then the cap in
  [reask-cap-park-after-final-ask.md](reask-cap-park-after-final-ask.md).

**New dated entries (list sends, carry-over adds, RESOLVED removals) go to [[undraft-asks-weekly-list-history.md]], never here.** This file holds only the rules, the current pending-state table and the method; full dated detail lives in the history sibling and the linked chain records.

## Current state (2026-11-30)

- **Last list sent 11-30** (4th list, dashboard send id 45, 25 rows) - operator has answered none of the lists (11-09, 11-23, 11-30). Live-verify every row (draft flag, head, no human CHANGES_REQUESTED) before listing or acting again. Rows + dispositions: history sibling.
- **Rolled to the 12-07 list (verified 11-30, review-complete):** slang #14580 #14606 #14637 #14643 #14667 ~~#14685~~ **REMOVED 12-08 — closed unmerged, superseded by maintainer PR #14915** #14761 #14773 #14776 **#14784** (added 11-30 late — #14782 chain, Terminal bot-side, confirm CI green before listing), rhi#990. (#14776 added 11-30 evening — #14775 chain, r3 APPROVE_WITH_NITS, head 7c9e65d3c7.) **#14793 added 12-01 — #14791 chain, Terminal bot-side 12-01 15:51Z (fixer Fix Report: 2 full review rounds closed, head a041f345, CI re-triggered at final head — confirm green before listing).** **#14795 added 12-01 — #14794 chain, Terminal bot-side 12-01 18:49Z (r1 APPROVE_WITH_NITS closed, head 14dec1d; CI at final head is in wait-for-human-priority state — matrix skipped, check-ci red on the hold gate itself, expected for a held bot draft — verify it's the gate, not a code failure, before listing).** **#14819 added 12-02 — #5892 chain (maintainer jkwak-work asked "please make a pr"), Terminal bot-side 12-02 21:06Z (r1 APPROVE_WITH_NITS closed + nits applied, head e82a97d5, CI re-triggered at final head — confirm green before listing).** **#14839 added 12-03 — #14834 chain (maintainer-filed skiminki-nv), Terminal bot-side 12-03 17:35Z (r1 REQUEST_CHANGES + r2 APPROVE_WITH_NITS fully applied, head 1f9b9f5, CI re-triggered at each push — confirm green at final head before listing; `pr: non-breaking` label judgment open with shepherd skiminki-nv).** **#14853 added 12-04, MAINTAINER-DEFERRED 12-08 — #14653 chain, Terminal bot-side 12-04 10:15Z (3 review rounds complete, head 55e6026, r2/r2b APPROVE_WITH_NITS reviewer-verified); jkwak-work issue cmt 7532265664 (12-08): merge deferred a few weeks until old-format PRs drain — DO NOT LIST on 12-07; resume on his engagement or the 12-30 drain re-check (task i14653-drain-recheck).** **#14888 added 12-06 — #14887 chain, Terminal bot-side ~16:19Z (r1+r2 APPROVE_WITH_NITS 0 bugs; head moved 096700a6→4ed34cdb 17:35Z on r2 nits, CI re-run in flight — confirm green at final head before listing).** **#14931 added 12-08 — #14882 chain, Terminal bot-side 19:17Z (peer APPROVE_WITH_NITS 0 bugs, all nits applied at head b74ccf1ed8; test-only; CI run 48138771714 dispatched but still waiting when checked — confirm green at final head before listing).**
- **Parked, carried (NOT un-draft rows):** #14549 (A5 docs-regen gate stands + E39034 collision with draft #14497), #13972/#13991 (parked on silent maintainers since 11-04), #14276 (awaiting skiminki-nv direction under #14458; final recheck 12-09 found no change — parked on webhooks, stays listed). #14362 left the parked set (kaizhangNV flipped it ready 11-26).
- **Unanswered separate asks:** #13079 (regression exception, asked 11-23 20:31Z, dashboard row 515182).

- **Method that worked:** match open bot drafts (`gh pr list --author app/nv-slang-bot`) to supervisor-state dispositions and
  `slang/*.md` lines naming the PR. Live-check them with one aliased GraphQL batch (isDraft, reviews, closing-issue labels), then get
  behind counts from `compare/<base>...<head>`. The keyword hold flags are noisy ("held draft" ≠ held), so judge each one by hand.
