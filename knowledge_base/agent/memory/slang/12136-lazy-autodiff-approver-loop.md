---
type: chain
title: slang PR #12136 — lazy autodiff builtins, approver re-review loop
description: Fork PR re-pushed 10x; the approver's verdicts go unrecorded, and its session sits in cost escalation. Parked with no timer on 11-10 after 9 unanswered operator asks
tags: [slang-pr-approver, cost-cap, approval-ledger, fork-pr]
---

# slang PR #12136 — "Load autodiff builtins on demand" (jvepsalainen-nv, fork)

**Fork PR:** `isCrossRepository: true`, branch `issue-12113-lazy-autodiff-builtins`. Routed to
`slang-pr-approver`, which keeps reusing one session: `sess-1784180176857-773lfi`, thread
`gh-issue-shader-slang/slang-12136`. No other sessions exist for this PR.

## Revisions (head → approver verdict)

| Rev | Head | Date | What changed | Verdict |
|---|---|---|---|---|
| R4 | `25d3e44e` | 08-10 | — | ABSTAIN_POLICY / OPEN_GAP |
| R5 | `a68db469` | 09-01 | rebase | ABSTAIN_POLICY / CLAUSE_FAIL:head_provenance |
| R6 | `895ee0d3` | 09-03 | rebase + test fix | CLAUSE_FAIL:head_provenance |
| R7 | `eeb0ee40` | 09-14 | master merge | **sent, never answered** |
| R8 | `80020d53` | 09-16 | master merge | held by me (churn) |
| R9 | `0ec118d1` | 09-17 | **real commit**: `_validateBuiltinModuleDependencies` | **sent, never answered** |
| R10 | `14a2185f` | 10-01 | master merge only | held by me; the PR's own diff is identical to R9's |
| R11 | `e91d7732` | 10-05 | master merge only; PR's own diff matches R10 on 22 of 23 files. In `include/slang.h`, `SaveAutodiffModule`/`…BinSource` moved from 162/163 to 163/164 (master took 162 for `DiagnosticFormat`), so the enum stays append-only | not forwarded: approver `paused=1` + cost-escalated |

**The finding, unchanged since R4:** the language server never learned the new `autodiff`
module name. Two places: `getBuiltinModuleSource` returns an empty blob with `SLANG_OK`, and the
goto-def allowlist is core/glsl only. At R10 these sit at `slang-language-server.cpp:3278` and
`:1224`. Line numbers shift on every rebase, so match on the code shape, not the number.

## Open blockers (all need the operator)

0. **The approver group is `paused=1`** (since ~09-10, operator decision pending from 09-29 msg 29).
   R7/R9 arrived after the pause, so they sit unread **regardless of cost**: a `cost-cap continue`
   alone won't wake it. Caught 10-04; the Oct-01 ask had missed it. #12136 is now listed in
   `approver-pause-followup-b5f2`. ⇒ When a session is silent, check `paused` before blaming cost.
1. **Cost escalation stalls the session.** `ncl cost-cap status` shows `escalated`:
   spent $51.18, cap $31.59, ceiling $83.69. Dispatches R7 (inbound seq 78) and R9 (seq 80) were
   delivered. `last_active` updated on each, but there has been **no outbound since seq 147
   (09-03)**. `cost-cap stopped` reports nothing for this session, because `escalated` is not
   `stopped`. Do not run `cost-cap continue` without the operator's say-so.
2. **`APPROVAL_LEDGER_WRITERS` is unset on the host.** Every `record_decision` is denied.
   First flagged 08-10.
3. **Reports don't reach me.** The approver's OUTPUT_REVIEW gate blocked its handoff (its seq
   64/66). Verdicts exist only as rows in its own session.
4. **Fork provenance.** The empty policy mount means every revision abstains on
   `head_provenance`. This is by design, but each run still costs money.

## How to check whether a push is substantive

A raw `compare lastHead...newHead` is inflated by master merges. It also caps at 300 files.
Instead, compare the PR's own diff: take the `+/-` lines of `compare <master-parent>...<head>`
for each implementation file and check them against the previous revision's
`compare <merge-base>...<prevHead>`. R10 vs R9 matched on all 23 files.

Re-chases: `rechase-12136-approver-c-c050` (10-04: unchanged, head still `14a2185f`, no operator
answer; re-pinged as dashboard msg 41 with the pause correction) → `rechase-12136-approver-d-b6d8`
(10-07: still paused=1, still escalated with the same figures, no outbound after seq 147, no operator answer
to msg 29/41 in the 400 most recent dashboard rows; head R11 `e91d7732`; one reminder line sent, msg id 23)
→ `rechase-12136-approver-e-f511` (10-10: no change: paused=1, escalated with the same figures, no outbound after seq 147, no operator answer in dashboard rows from 10-07 09:00Z up to 10-10 08:33Z. Head still R11 `e91d7732`, so the PR's own diff is unchanged. The PR is now `CONFLICTING` with master, and tangent-vector's 09-02 CHANGES_REQUESTED still stands. 4th ask sent as orchestrator-dashboard msg id 25) → `rechase-12136-approver-f-e742` (10-13: no change: paused=1, escalated with the same figures, no outbound after seq 147, no operator answer in dashboard rows from 10-09 18:39Z to 10-13 08:52Z; the only #12136 row is my 4th ask at seq 492308. Head still R11 `e91d7732`, PR `CONFLICTING`/`DIRTY`, CHANGES_REQUESTED still stands, no new comments since 10-05. 5th ask sent as orchestrator-dashboard msg id 15) → `rechase-12136-approver-g-6828` (10-20: no change: paused=1, escalated with the same figures, no outbound after seq 147 (session last_active still 09-17), no operator answer in dashboard rows 10-13 00:22Z to 10-20 08:55Z (every #12136/approver row is my own notice). Head still R11 `e91d7732`, PR `CONFLICTING`/`DIRTY`, CHANGES_REQUESTED stands, no comments or reviews since 10-05. 6th ask sent as orchestrator-dashboard msg id 23) → `rechase-12136-approver-h-cc78` (10-27: no change: paused=1, escalated with the same figures, highest session seq still 147, no operator answer in dashboard rows 10-20 07:30Z to 10-27 08:30Z (the only operator rows were about bot-ok and cross-repo links). Head still R11 `e91d7732`, PR `CONFLICTING`/`DIRTY`, CHANGES_REQUESTED stands, no comments or reviews since 10-05. 7th ask sent as orchestrator-dashboard msg id 17) → `rechase-12136-approver-i-ea31` (11-03: no change: paused=1, escalated with the same figures, highest session seq still 147 (last_active 09-17), no operator answer in dashboard rows 10-26 19:31Z to 11-03 08:59Z (seq 508259–510426; every approver/#12136 row is my own notice or a paused-queue notice). Head still R11 `e91d7732`, PR OPEN `CONFLICTING`/`DIRTY`, CHANGES_REQUESTED stands, no comments or reviews since 10-05. 8th ask sent as orchestrator-dashboard msg id 25) → `rechase-12136-approver-j-fe1c` (11-10: no change: paused=1, escalated with the same figures, highest session seq still 147 (last_active 09-17), no operator answer in dashboard rows 11-03 07:26Z to 11-10 08:55Z (seq 510402–512126; every approver/#12136 row is my own notice or a paused-queue notice). Head still R11 `e91d7732`, PR OPEN `CONFLICTING`/`DIRTY`, CHANGES_REQUESTED stands, no comments or reviews since 10-05. **FINAL ask** sent as orchestrator-dashboard msg id 21).

## Status: PARKED, no timer (updated 2026-12-16)

The Main re-ask cap (set 11-03) is reached: 9 asks went unanswered. No re-chase is scheduled. `supervisor-state.json` records it as `awaiting_human` with `parkedNoTimer: true`. **2026-12-16: the PR-approver groups are retired for good (operator notice) — the "unpause slang-pr-approver" reopen branch is gone, and the pause-queue promise is void (queue archived at `data/archive/approver-pause-queue.md`).** The chain now reopens only if the operator says "continue 12136"; a ready-PR review of this fork PR, if one is owed, routes per the `slang-github-webhook` skill's "Reviewable PR events" section — never to the retired approver session. If the PR closes or merges, record the terminal state here.

Dashboard-read tip: row text is in `.text` (truncated at ~300 chars). Operator rows are plain `in`/`chat` rows with no emoji or bold prefix; every `in` row that names the approver or #12136 so far has been my own notice. The revisions table, blockers, and re-chase history above record what happened while the approver existed; the cost figures and `paused=1` facts were true then, not now.
