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

## Current state (2026-12-14)

- **Last list sent 12-14** (5th list, dashboard send id 89, 25 rows = 8 P1 + 17 never-listed, all live-verified incl. CI SUCCESS at head). **The 12-07 run failed and never sent** — operator's last-seen before 12-14 was 11-30. Operator has answered none of the lists (11-09, 11-23, 11-30, 12-14).
- **Rolled to the next list (previously listed, displaced by the 25-row cap):** #12697 #12722 #12759 #12780 #12806 #12813 #12932 #12967 #12980 #13027 #13038 slangpy#1158 rhi#869 #14221 #14446 #14520 slangpy#1281 #14580 #14606 #14637 #14643 #14667. **Resolved/removed:** #14285 flipped ready, #14981 merged, #14784 merged, #14685 closed unmerged (→ #14915). **Held out:** #14853 (drain re-check ~12-30), #14549 (A5 gate), #13972/#13991, #14276. Rows + dispositions: history sibling.
- **Unanswered separate ask:** #13079 (regression exception, asked 11-23 20:31Z, dashboard row 515182).e-run in flight — confirm green at final head before listing).** **#14931 added 12-08 — #14882 chain, Terminal bot-side 19:17Z (peer APPROVE_WITH_NITS 0 bugs, all nits applied at head b74ccf1ed8; test-only; CI run 48138771714 dispatched but still waiting when checked — confirm green at final head before listing).**
- **Parked, carried (NOT un-draft rows):** #14549 (A5 docs-regen gate stands + E39034 collision with draft #14497), #13972/#13991 (parked on silent maintainers since 11-04), #14276 (awaiting skiminki-nv direction under #14458; final recheck 12-09 found no change — parked on webhooks, stays listed). #14362 left the parked set (kaizhangNV flipped it ready 11-26).
- **Unanswered separate asks:** #13079 (regression exception, asked 11-23 20:31Z, dashboard row 515182).
- **Ready-flip pending (added 12-17):** **#14725** (#14722+#14727 chain — head `d6039c752`, r4+r6 peer APPROVEs, 0 open findings, body carries `Fixes #14722`+`Fixes #14727`; confirm CI run 50168028251 green at final head before listing; GitHub-side formal review is tangent-vector's CHANGES_REQUESTED answered by the rework — row should say "awaiting maintainer re-review").
- **Ready-flip pending (added 12-17, second):** **#14534** (#13996 chain, revived from stale master conflict: merge fd15522de + test-infra 4ef50f5d7, head 4ef50f5d7). **behind_by: 0 CONFIRMED 10:16Z** via compare API (ahead_by 7, status ahead; verified by Orchestrator, not just fixer-reported). Peer review APPROVE_WITH_NITS 11-17 on unchanged fix code (fixer: no new round needed). Verification is local-only — repro 5/5, interfaces 291/291 with SLANG_RUN_SPIRV_VALIDATION=1 on the L40S; the draft-bot CI dispatch (run 50025872651, yielded, not cancelled) will never give build/test signal, so the row's evidence column is the local run, not CI. **#13953** (#13952 chain, 8 review rounds final APPROVE_WITH_NITS applied, head c34fdb9ea, all critique gates approve, CI run 50025750595 in flight — confirm green at final head before listing; row should say "awaiting maintainer review + his call on the non-breaking-vs-breaking label and the gray zones listed on the PR"; on leaving draft: merge master, ~376 behind).

- **Ready-flip pending (added 12-19):** **#15330** (#12620 chain, maintainer-directed test-only: `[noinline]` edge-case tests for CUDA `__noinline__` emission; head `9a25334b8`; peer round clean + codex must-fixes re-approved; local 9/9 arms + 237/237 tests/cuda with SPIRV validation on the L40S; CI run 50450937136 in flight — confirm green at final head before listing). Row should say "maintainer jkwak-work directed the tests; also awaiting his answers to the 2 gap questions on the issue thread (comment 7860692844)". Chain record: [../slang/12620-cuda-noinline-emission.md](../slang/12620-cuda-noinline-emission.md).

- **Ready-flip pending (added 12-19, second):** **#14930** (#14924 chain — capability folding for interface-dispatch impls; head **`7b2c37aab`** after the 12-19 drift merge — master merged through `c653184d2` (167 commits, one content conflict resolved under master's #14976 TEST: keyword rename), **behind_by 0 confirmed** via compare API 12-19; re-verified at merged head: 25/25 capability test-file runs + 1206/1206 tests/diagnostics with SLANG_RUN_SPIRV_VALIDATION=1; jkwak-work's Expected rows hold at the new head. Peer review APPROVE_WITH_NITS after 2 rounds (pre-merge head), codex approve; maintainer jkwak-work re-assigned the issue 12-15 with the smaller repro; triager comment 7750988980 updated 12:23Z with new head + review ask — "say the word and it gets marked ready-for-review"). Row should say "awaiting jkwak-work review; drift resolved (master merged, 0 behind); bot CI yields at the gate so evidence is the local verification". Note: the triager's 12-19 nudge asked slang-fixer to `gh pr ready` — spine-forbidden; it also minted a phantom fixer session on the recheck task thread, which **completed the drift merge + re-verification anyway** (Main's `cost-cap stop` at 12:04 did not interrupt the in-flight turn; work finished 12:23 and is live-verified). Chain record: [../slang/14924-interface-dispatch-capability-witness.md](../slang/14924-interface-dispatch-capability-witness.md).

- **Ready-flip pending (added 12-20):** **#15335 + #15336 + #15337** (#10232 chain — the `fp64` capability-gate stack, maintainer-directed via `bot-fix` label 12-19 03:07Z; stack-ordered merge #15335→#15336→#15337; heads 287178972 / 4cdb97f8c / 3203e20f3 at fix-report 03:42Z; peer review APPROVE_WITH_NITS after 5 rounds, both nits applied at final head; fp64 matrix 82/82, unit 748/748, full suite 17030/17034 with 4 master-pre-existing failures; CI run 50575723083 in flight at report time — **confirm green at final head 3203e20f3 before listing**). Row should say "jkwak-work keeps the either-PR choice: this stack vs open human PR #14661 (the stack's commits credit #14661's 49cc09a16 where its design is followed; plan comment issuecomment-7861839230); labels breaking/breaking/non-breaking — #15337's non-breaking rationale disclosed on the PR; #15337 non-test diff ~530 lines (200-line soft-bound overshoot disclosed)". Chain record: [../slang/10232-fp64-capability-stack.md](../slang/10232-fp64-capability-stack.md).

- **Method that worked:** match open bot drafts (`gh pr list --author app/nv-slang-bot`) to supervisor-state dispositions and
  `slang/*.md` lines naming the PR. Live-check them with one aliased GraphQL batch (isDraft, reviews, closing-issue labels), then get
  behind counts from `compare/<base>...<head>`. The keyword hold flags are noisy ("held draft" ≠ held), so judge each one by hand.
