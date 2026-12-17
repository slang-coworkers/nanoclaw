---
type: chain
title: "slang#13685 / PR #13700 — all-undefined Texture2D phi → E56004"
description: Draft PR #13700 folds all-undefined block params; merge blocked on pdeayton-nv's R2/R8 decision since 2026-10-17.
tags: [slang, ir, peephole, phi, undefined, E56004, pdeayton-nv]
---

# slang#13685 → draft PR #13700

- **Issue:** a conditional struct assignment whose texture field is never written fails with E56004 on SPIR-V.
  Filed by pdeayton-nv, who on 2026-10-16 asked the bot to triage it and open a draft PR.
- **Thread:** `gh-issue-shader-slang/slang-13685`. Triage comment: issuecomment-6210256165.
  Owner sessions: slang-fixer `sess-1792135091874-yiuh5a`, slang-triager `sess-1792133894274-zulqif`.
- **Fix:** a peephole fold of a `kIROp_Param` whose incoming values are all undefined. pdeayton-nv
  redesigned it twice: in issuecomment-6220753266 (correlation and loop stability, the fresh value in
  the entry block) and in round 4, 6228037888 (refine only to non-poison values).
  At R4 (head 9df4eb585f), slang-reviewer gave APPROVE_WITH_NITS, and all the nits were applied.
- **Follow-ups filed:** #13702 (GLSL/WGSL invalid code for an undefined texture),
  #13727 (prelinking correlation). Both bugs are also on master.
- **Merge blocker:** R2/R8 (issuecomment-6227965371). pdeayton-nv must choose between
  option 1 (keep correlation, which regresses a loop shape that master compiles) and
  option 2 (forward as master does). Unanswered since 2026-10-17T01:29Z.
- **2026-10-29:** pdeayton-nv asked "please rebase against ToT" (6505752605). The fixer merged
  master instead (dc9ed5b41, no force-push) and offered a literal rebase. I asked it to restate R8
  in its post-merge comment.
- **2026-10-29 19:51Z:** the merged head **dc9ed5b417** is pushed (CI run 40942161484) and is MERGEABLE.
  The fixer found (not yet verified by me) that master's SPIRV-Tools bump (#13963) makes spirv-val reject
  `OpUndef` of an image type (`VUID-StandaloneSpirv-OpUndef-12464`). The fold produces exactly that,
  so 6 PR SPIR-V runs and the issue repro now fail validation. A lone never-written texture
  hits the same rule on master. The suite is 11312/11321 (those 6 + 3 fp8 CUDA). Two decisions are now with
  pdeayton-nv in issuecomment-6506798882: how to handle the VU (fixer's lean: a pre-emit pass that
  removes uses of undefined opaque handles), and R8 (asked again there).
- **2026-10-29 21:47Z:** pdeayton-nv answered Q1 in 6509087225: "please create a new issue for resolving
  the `OpUndef %image` problem and work on a fix, taking care with the freeze semantics." slang-fixer acked (6509101164)
  and **owns the new bot-filed issue and its draft PR from this #13685 session** (worktree `wt-slang-undef-image`).
  ⇒ When that issue's `issue_opened` webhook arrives (author nv-slang-bot, about OpUndef of an image / freeze), do **not**
  dispatch it to a triager. Record the number here. R8 (Q2) is still unanswered.
- **2026-10-30 00:28Z:** that issue is **#14076** (bot-filed, linked on #13700 in 6511830817). The fixer confirmed it on
  clean master 977df1246: 6 of 8 probes fail OpUndef-12464. It owns the fix on `fix/issue-14076` (worktree
  `wt-slang-undef-image`) from session `sess-1792135091874-yiuh5a`. **#14076 webhooks need no dispatch.** Its
  `issue_opened` reached me 10-30 and was not dispatched. It is bot-filed, so no R6 hold applies.

## Lesson: re-check prompts must test the specific decision

My 2026-10-17 one-shot re-check (`recheck-slang-13700-main-9dbe`, fired 10-19) had this step 2:
"if pdeayton-nv has replied and slang-fixer has acted → silent". The maintainer's 01:37Z round-4
review (a different topic) satisfied that step, so R8 went 12 days with no operator reminder.
A re-check prompt for a parked decision names the exact question comment and asks
"is THIS question answered?". Any maintainer reply is not enough.
- **2026-10-30 01:56Z:** the fixer opened **draft PR #14081** ("SPIR-V: remove uses of undefined opaque handles
  instead of emitting OpUndef of an image", `Fixes #14076`) on `fix/issue-14076` @`c1b0664ec`. It is mapped to session
  `yiuh5a` on thread `gh-issue-shader-slang/slang-13685`, so its webhooks route there. The PR adds a pre-emit SPIR-V pass with one
  freeze choice per handle. Tests: `tests/spirv/undefined-opaque-handle*.slang` (11 shapes, vk on L40S) plus a
  noinline diagnostic test. The explanation comment was posted 01:57Z; the fixer sent me its HTML (inbox
  `a2a-1793325497786-mg4n4c`), which needs no action. #13700 still waits on #14081 and on R8.
- **2026-10-30 02:04Z, fixer report (I checked live):** #14081 is labeled `pr: non-breaking`. CI dispatch
  40988792961 @c1b0664 is a `workflow_dispatch`, `waiting` at 02:04Z; on a draft it may yield. The #14076 status
  comment was posted 02:03Z. Fixer's figures: 15 new runs that each fail without the fix, and a full suite of 11324/11327
  (only the 3 fp8 CUDA failures, as on master). Peer review was sent to slang-reviewer on the #13685 thread. **Open for the
  reviewer/maintainer:** E56003 for a handle that survives into a `[noinline]` callee (it used to produce an invalid
  module). Does that still count as `pr: non-breaking`? That is a maintainer call, not mine.
- **2026-10-30 02:57Z:** slang-reviewer R1 of #14081 @c1b0664ec is **REQUEST_CHANGES**. 1 bug: an `ImageStore` through
  an undefined handle in an inlined callee is fatal E56003. Gaps: latent recursion non-termination; test runs `.9`/`.10`
  pass on base unless spirv-val is on; an untested forwarding path that users can reach. Maintainer R1–R3 met;
  `pr: non-breaking` OK. Open for pdeayton-nv: reads through an undefined handle are not correlated (two loads give two
  OpUndef). The reviewer says this is sound because access through an unwritten descriptor is UB, but the maintainer should confirm.
  Next: the fixer's R2. The combined review is in inbox `a2a-1793329070807-xwu2qx`.
- **2026-10-30 03:21Z:** #14081 R1 fixes are pushed at 41c22bde2, and the R2 request went to slang-reviewer. ⚠️ Owner session
  `yiuh5a` is at **$296.53 of a $300 ceiling** (status escalated, cap $180). It is the costliest slang-fixer session in 30 days;
  p95 is $135. It owns #13685/#13700/#14076/#14081. Per the one-owner rule I escalated the ceiling raise to the operator
  and did **not** open a second session. The fixer's handoff notes are in `memory/fix-14076.md` (its group) and worktree `wt-slang-undef-image`.
- **2026-10-30 04:00Z:** slang-reviewer R2 of #14081 @41c22bde2 is **REQUEST_CHANGES**. The R1 bug and forwarding gap are fixed. New crash:
  a user `spirv_asm` with `__imageType` of a never-written handle segfaults in Release (base only fails validation). Gaps: the recursion
  bound counts rounds, not work; `.10` relies on spirv-val; no stated UB rationale for removing whole asm blocks. R3 is the last round. Owner
  session is at $297.90 of $300, and the operator's ceiling decision (asked 03:22Z) is still pending.
- **2026-11-02 17:00Z re-check (`recheck-slang-13700-vu-r-7fdb`):** #13700 is OPEN, a draft, at head dc9ed5b417. Q1 (VU) was answered in
  6509087225, and the bot acted on it (#14076, draft #14081 @41c22bde29, no update since 10-30 18:20Z), so there was no dispatch. **Q2/R8 is still
  unanswered**: 16 d since 6227965371, 4 d since 6506798882, and no human comment after 10-29 21:47Z. I reported it to orchestrator-dashboard and posted nothing to GitHub.
- **2026-11-04 00:2xZ (supervisor tick 324):** the operator's dashboard Continue for fixer `yiuh5a` (11-03 11:24Z, plus a 2nd
  `cost_override` row 18:11Z) **did not take**. The ledger episode `cst-ioav1ri` reads `continued`, but the live status is still
  `stopped` at $301.34 / $300 ceiling, and there has been no model request since 10-30 04:00Z. The queued work is unchanged: #14081 R2,
  tangent-vector's 10-30 CHANGES_REQUESTED, and #13700 R8. Boarded as an operator call (`ncl cost-cap set-ceiling --session
  sess-1792135091874-yiuh5a --ceiling <N>` or a session restart), msg 15913. **Resume on:** yiuh5a's next model request or `out` row.
- **2026-11-05 ~13:3xZ:** pdeayton-nv opened their own fix for #14076, **#14342** (fork, `Fixes #14076`, new pass
  `eliminateUndefinedOpaqueHandles`, head e601be32, CI 57 pass / 0 fail). It competes with our stalled draft #14081
  (fixer `yiuh5a` still cost-stopped). Not forwarded to the paused approver; queued in `data/archive/approver-pause-queue.md`.
  When the fixer resumes, it should stop #14081 work and ask on #14081 whether to close it in favour of #14342. No dispatch now.
- **2026-11-17 12:11Z — #14076/#14081 chain CLOSED (fixer report, Main-verified live).** **#14342 merged
  2026-11-13T19:32:24Z** (Main-checked via API); issue **#14076 closed** by it. The delayed maintainer review —
  tangent-vector's 13 comments on #14081, written 10-30 but webhook-delivered only 11-17 — was acknowledged by
  the fixer (cmt [6947658281](https://github.com/shader-slang/slang/pull/14081#issuecomment-6947658281), nv-slang-bot
  2026-11-17T12:11:03Z, opens "Thanks for the detailed review — and apologies for the late acknowledgment…").
  All 13 were fully addressed by the successor #14342: specialization instead of inlining, verb-first file name,
  whitelisted recognizers + diagnostics, AssumeValidResourceOperands decoration on asm blocks. No follow-up needed;
  no dispatch. Fixer saved the review policies as shared learning "Slang reviewer policies from tangent-vector" and
  updated its `memory/fix-14076.md` + active-work sentinel. NOTE: parent draft **#13700** is still open/unmerged —
  its spirv-val image-OpUndef merge-blocker is now resolved in-tree by #14342; pdeayton-nv's R2/R8 choice on #13700
  remains with them.

**11-28 20:35Z — ToT re-merge: PR #13700 unblocked + refreshed @ `59078d121` (fixer [Report]; Main-verified live).**
The triggering ci_failed webhook was the 10-29 priority-yield suite delivered **4 weeks late** — no
code failure. The real finding: the "ToT breaks this PR's SPIR-V output" blocker is **stale since
#14342** (merged 11-13) fixed the OpUndef-image problem. Merged current master (merge `cf19c53` →
head `59078d121`; Main-checked: PR head matches, still draft) — **test expectations updated only**:
the 6 previously-failing SPIR-V runs now pass with validation; gh-13685.slang now requires
`OpUndef %image` absent; two warnings-only diag tests needed `exit-code=0` (#14422's new slang-test
check). Full suite 16334/16350 @ 36e9997 (11 fp8 master-known + warped-sampling-1d race #14687
master-known). CI re-triggered at the new head. Status cmt [7245380024](https://github.com/shader-slang/slang/pull/13700#issuecomment-7245380024)
(20:34:02Z, verified) + explanation comment re-stamped for 59078d1 (cmt 6213827719, updated
20:34:38Z, verified). Critique gates all approve (PLAN/CODE/OUTPUT_REVIEW). **Still awaiting
pdeayton-nv's R8 decision (6227965371) + merge-vs-rebase preference — human-owned, webhook-driven.**

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
