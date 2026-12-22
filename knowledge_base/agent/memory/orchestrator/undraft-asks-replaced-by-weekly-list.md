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

## Current state (2026-12-21)

- **Last list sent 12-21** (6th list, dashboard send id 125, 25 rows = 7 P1 + 12 never-listed backlog + 6 fresh December rows, all live-verified). **Operator has answered none of the lists** (11-09, 11-23, 11-30, 12-14, 12-21). Full rows + dispositions: history sibling.
- **Rolled to the next list:** the 22 previously-listed rows (#12697 #12722 #12759 #12780 #12806 #12813 #12932 #12967 #12980 #13027 #13038 slangpy#1158 rhi#869 #14221 #14446 #14520 slangpy#1281 #14580 #14606 #14637 #14643 #14667) + never-listed #14197 #14209 #14273 #14275 #14284 #14532. **Pending human re-review before re-listing:** #14725 (tangent-vector CR 12-16, rework pushed), #14293 (jkwak-work CR 12-19). **Resolved/removed:** #15277 flipped+approved by jkwak-work 12-19. **Held out:** #14853 (drain re-check ~12-30), #14549 (A5 gate), #13972/#13991, #14276.
- **Unanswered separate ask:** #13079 (regression exception, asked 11-23 20:31Z, dashboard row 515182).
- **Parked, carried (NOT un-draft rows):** #14549 (A5 docs-regen gate stands + E39034 collision with draft #14497), #13972/#13991 (parked on silent maintainers since 11-04), #14276 (awaiting skiminki-nv direction under #14458; final recheck 12-09 found no change — parked on webhooks). #14362 left the parked set (kaizhangNV flipped it ready 11-26).
- The 12-17/12-19/12-20 ready-flip-pending entries (#14534 #14725 #13953 #15330 #14930 #15332 #15335-37) were all consumed by the 12-21 list; their CI-green caveats were confirmed satisfied at final heads. Detail: history sibling + linked chain records.

- **Method that worked:** match open bot drafts (`gh pr list --author app/nv-slang-bot`) to supervisor-state dispositions and
  `slang/*.md` lines naming the PR. Live-check them with one aliased GraphQL batch (isDraft, reviews, closing-issue labels), then get
  behind counts from `compare/<base>...<head>`. The keyword hold flags are noisy ("held draft" ≠ held), so judge each one by hand.
