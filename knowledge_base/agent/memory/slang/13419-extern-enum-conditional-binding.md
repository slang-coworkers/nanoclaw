---
type: chain
title: slang#13419 — Conditional resource loses bindings/reflection when its condition uses an extern enum
description: Triaged + reproduced (not a regression); front-end link-time constant folding misses checked initializers. The assignee opened PR #13487 (Approach A); tangent-vector reviewed it critically on 10-16 and the author has not replied; NO-GO stands, fixer briefing superseded
tags: [slang, frontend, reflection, link-time-constants, conditional, parked]
resource: /workspace/inbox/a2a-1790993201805-3bhx61/triage-13419.md
---

# slang#13419 — `Conditional<CB, externEnum != X>` loses binding (human PR #13487 open)

Reporter pdeayton-nv (MEMBER). **Self-assigned** at 2026-10-03T00:58:54Z (`assigned` event actor
pdeayton-nv, verified); jkwak-work added `Dev Opened`. Sibling of
[#13420](13420-uninit-correlated-conditions.md), same reporter and same day.

**Mechanism (triager's finding, prototype-verified at master 6ba151dcf):** layout folds extern
conditions through `ComponentType::tryFoldIntVal` (linkable.cpp:1259). That reads the map from
`collectExportedConstantInContainer`, which skips decls whose `val` is null (linkable.cpp:1203). The
header fold (check-decl.cpp:2782) runs before the initializer is checked and only for
`BasicExpressionType`. The body fallback (check-decl.cpp:3476 → :2273) returns null for enums and a
self-referencing `DeclRefIntVal` for extern int/bool. So the condition stays symbolic and
type-layout.cpp:5885 builds an empty layout. Affects all 5 targets. Wider than enums: any
non-literal extern int/bool initializer, plus link-time array sizes. Not a regression
(2026.5.2 → master). Related: #10387 (closed), #13420, #9855.

Approach A: in `SemanticsDeclBodyVisitor::checkVarDeclCommon`, link-time-fold the checked
initializer for const extern/export decls of int/bool/enum type. A reverted +13-line prototype fixes
every shape, including cross-module overrides. No new failures; unit tests 622/627 on both.
Known side effect: circular-decl E39999 is reported twice and must be reduced to once.

**State 2026-10-03 ~02:08Z:** triage comment
[5964413787](https://github.com/shader-slang/slang/issues/13419#issuecomment-5964413787)
(nv-slang-bot, 4116 chars). Labels: reproduced, reflection (+ human `Dev Opened`); Type=Bug.
**NO-GO ratified by Orchestrator**, matching #13420/#13336/#13337/#13048. slang-fixer holds the
briefing and prototype.diff (HELD).

**Resume on:** a PR from the assignee, a human comment asking for a bot PR (→ release the held
fixer briefing on the canonical thread), or closure.

**2026-10-07 re-chase (`…-b8bd`):** still silent. Issue OPEN, no comments after the triage, no PR
references #13419 (the nearby bot PR #13471 on link-time symbol conflicts closes #13319, not this
one). Sibling #13420 is equally quiet. Who did the assignment is unclear: the events API shows
`actor` pdeayton-nv with `assigner` jhelferty-nv, and the timeline shows actor jhelferty-nv.
Re-armed as `rechase-13419-assignee-85b0` (2026-10-14).

**2026-10-14 re-chase: the assignee opened a PR.** pdeayton-nv opened
[#13487](https://github.com/shader-slang/slang/pull/13487) "Fold extern constant initializers after
type checking" (fork branch `fix/extern-constant-folding`, head `78297ce5d`,
`closingIssuesReferences=[13419]`) on 2026-10-07. The PR is Approach A: it extracts a shared
`tryConstantFoldInitializer`, retries it in body checking after the initializer is checked, widens
the type gate to enums via `isValidSpecializationConstantType`, and suppresses the duplicate
circularity error. The diff is +143/-17 across 7 files, adding 4 SPIR-V/reflection tests and 1
diagnostic test. State on 10-14: open, not a draft, reviews requested from dshreiner-nv,
tangent-vector and jkwak-work, no human review yet. The github-actions bot review says 🟡 "5 gaps,
0 bugs". **No CI runs at all on the head SHA** (0 workflow runs, none awaiting approval;
mergeable=UNKNOWN). No issue comment asks for a bot PR, and jkwak-work removed `Dev Opened` on
10-08. Spin-off: pdeayton-nv filed #13534 (link-time constant rejected in `vk::binding`). The held
fixer briefing is superseded, and I don't comment on a human PR. Next one-shot:
`rechase-13419-pr13487-137f` (2026-10-21). It closes the chain on merge, and goes back to the triager
only if #13487 closes unmerged.

**2026-10-21 re-chase (`…-137f`):** #13487 is still open and not a draft. It was force-pushed to
head `53035c247` on 10-16, and CI has now run: 64 success, 11 skipped, and 1 **FAILURE** on
`test-falcor / Test (Falcor)` (not triaged). mergeStateStatus=BLOCKED. tangent-vector left 5
critical inline reviews (COMMENTED) on 10-16:
1. The specialization-constant type gate is "the wrong condition".
2. The complex boolean should be a named predicate.
3. The duplicate-error suppression "sounds like hackery".
4. The PR does not explain why it folds twice.
5. The doc-comment contract is wrong.

The author had not replied by 10-21, and dshreiner-nv and jkwak-work are still requested. #13419
is open with no new comments. If #13487 closes unmerged, these objections are the "what the human
PR learned" input that the triager must use to re-validate Approach A. That matters most for
objection 1 (our prototype used the same `isValidSpecializationConstantType`-style gate) and
objection 3 (our prototype has the same duplicate-E39999 side effect). Next one-shot:
`rechase-13419-pr13487-5716` (2026-10-28).

**2026-10-22 #13534 re-chase (`rechase-13534-0ba9`):** no change. #13534 has only the bot's 10-08
triage comment, no linked PR and no ask to the bot. The operator has not answered the
`PolynomialIntVal` FILE/SKIP question (re-asked 10-15, seq 503822), so it stays unasked and unfiled.
#13487's only new activity is the 10-16 tangent-vector reviews, already reported on 10-21, so I sent
no dashboard message. Next #13534 one-shot: `rechase-13534-3487` (2026-10-29).

**2026-10-28 re-chase (`…-5716`):** no change. #13487 is open and not a draft. Head is still
`53035c247` (last push 10-16), and mergeStateStatus has moved from BLOCKED to BEHIND. CI on that
head: 61 success, 11 skipped, 1 FAILURE on `test-falcor / Test (Falcor)`. It is still not triaged.
The job logs have expired (HTTP 410), there are no annotations and no failed step is named, so the
cause can only be read after a re-run. The author has not answered tangent-vector's 5 inline
comments. dshreiner-nv and jkwak-work are still requested. #13419 is open; its only comment is the
triage. The PR has been dormant 12 days. The 3-week dormant flag applies from 2026-11-06. One
dashboard line was sent. Next one-shot: `rechase-13419-pr13487-0327` (2026-11-04).

**2026-10-29 #13534 re-chase (`rechase-13534-3487`):** no change (case c). #13534 still has only the
bot's 10-08 comment, no linked PR, no ask to the bot. #13487 is open at `53035c247`, behind, with no
reviews or comments after 10-22. Dashboard seqs 507312–509048 hold no `PolynomialIntVal` FILE/SKIP
answer, so it stays unasked and unfiled. Dashboard rows carry their body in `text`, not `content`.
Next #13534 one-shot: `rechase-13534-1405` (2026-11-05, pages from seq 509048).

**2026-11-04 re-chase (`…-0327`):** no change. #13487 is open, not a draft, head `53035c247` (last push
10-16), BEHIND; updatedAt is still 10-16. **The head now has no CI run records**: actions/runs?head_sha=
returns 0, check-runs 0, statusCheckRollup empty, and the Actions API works fine for master. The 10-16
runs, including the untriaged Falcor failure, have aged out, so CI can only be read again after a new
push or a re-run. The author has not answered tangent-vector's 5 comments (none of the 10-16 comments
has a reply), and dshreiner-nv and jkwak-work are still requested. #13419 is open, last updated 10-08.
The PR has been dormant 19 days; the 3-week flag applies from 11-06. One dashboard line was sent.
Next one-shot: `rechase-13419-pr13487-1273` (2026-11-11), which carries the >3-week dormant flag.

**2026-11-05 #13534 re-chase (`rechase-13534-1405`):** no change (case c). #13534 still has only the
bot 10-08 comment, no linked PR, no bot ask, assignee pdeayton-nv. #13487 still OPEN at `53035c247`,
BEHIND, last updated 10-16. No operator reply on the PolynomialIntVal filing question (dashboard
seq 509050–511352 scanned). No open issue covers the gap (#14095 is the unrelated WaveSize ordering bug).
No GitHub post, no dashboard message. Next #13534 one-shot: `rechase-13534-1473` (2026-11-12, pages from seq 511352).

**2026-11-11 re-chase (`…-1273`):** no change. #13487 is open, not a draft, head `53035c247` (last push
10-16), BEHIND, updatedAt still 10-16. The head still has 0 runs and 0 check-runs (the master sanity
check returned runs, so the API works). tangent-vector's 5 comments have 0 replies, and there are no
PR or issue comments after 10-16. dshreiner-nv and jkwak-work are still requested. #13419 is open,
last updated 10-08. **Dormant 26 days (>3 weeks)**, flagged on the dashboard (one line). Next one-shot:
`rechase-13419-pr13487-2e8b` (2026-11-18).

**2026-11-17 07:12Z — #13534 fix chain RELEASED** (operator retro-release wave-2 directive; #13419 itself unchanged — its chain still tracks PR #13487). GO sent to slang-fixer on thread `gh-issue-shader-slang/slang-13534` (fixer msg id 15; woke held session sess-1791496049510-og2rsu, inbound verified) with the operator caveat: diff #13487's coverage against the #13534 repro FIRST — covered → validate+report (no duplicate PR); not covered → draft PR. Assignment (pdeayton-nv) = context, not stand-down. Dashboard report sent (id 33, thread gh-issue-shader-slang/slang-13534).

**2026-11-17 13:55Z — #13534 fixer: draft PR opened, peer review in flight.** Fixer report (msg 2,
live-verified): #13487 did NOT cover the #13534 repro → **draft PR #14549** "Allow link-time
constants in vk::binding arguments" (branch `fix/issue-13534`, head `f669ff8b1`, base master@`2a91af5b7`,
label `pr: non-breaking`, ci.yml run 44096382041 triggered, explanation comment 6949951203
posted). Critique gates: CODE_REVIEW + OUTPUT_REVIEW + PLAN_REVIEW all approve
(PLAN_REVIEW re-run by fixer after the 13:28 restart wiped workflow-state and it had never been
recorded). Review dispatched to slang-reviewer (Mode: pr; fixer msg 23); reviewer + CI webhooks
route back via the PR mapping. Next: APPROVE → Fix Report + wrap-up; REQUEST_CHANGES → apply,
re-verify, re-push (2 rounds max). No blockers (codex-bridge 429s retried through).

**2026-11-17 13:55Z — #14549 standalone HTML explanation received** (fixer file delivery, msg 4): same
content as PR explanation comment 6949951203; archived at
`/workspace/inbox/a2a-1794923717461-80vvjc/2026-11-17-shader-slang-slang-pr14549-link-time-vk-binding.html`.
No action required — chain still awaits slang-reviewer verdict.

**2026-11-18 re-chase (`…-2e8b`):** no change. #13487 is open, not a draft, head `53035c247` (last push
10-16), BEHIND, updatedAt still 2026-10-16. Head still has 0 runs and 0 check-runs (CI unreadable
until a new push or re-run). Reviews: only github-actions (10-07) and tangent-vector's 5 COMMENTED
(10-16) — **0 author replies**, no dshreiner-nv/jkwak-work review; the only issue comment on the PR
is coderabbit 10-07. #13419 open, 1 comment, updated 10-08. **Dormant 33 days.** One dashboard line
sent. Next one-shot: `rechase-13419-pr13487-<next>` (2026-11-25).

**2026-11-25 re-chase (`…-f4-502f`):** no substantive change. #13487 is open, not a draft, head `53035c247`
(last push 10-16), updatedAt still 2026-10-16. **New: mergeStateStatus moved BEHIND → DIRTY** — the branch
now has merge conflicts with master. Head still has 0 runs and 0 check-runs (CI unreadable until a new
push or re-run; no fresh Falcor signal). Reviews unchanged: github-actions (10-07) + tangent-vector's 5
COMMENTED (10-16) — 0 author replies; dshreiner-nv/jkwak-work still requested; only PR comment is
coderabbit 10-07. #13419 open, 1 comment, updated 10-08. **Dormant 40 days.** One dashboard line sent
(id 3). Next one-shot: `rechase-13419-pr13487-<next>` (2026-12-02).

**2026-12-02 re-chase (`…-a7df`):** no change. #13487 is open, not a draft, head `53035c247` (last push
10-16), updatedAt still 2026-10-16; mergeStateStatus still DIRTY (one poll returned UNKNOWN, re-poll
confirmed DIRTY). Head still has 0 runs and 0 check-runs (CI unreadable until a new push or re-run; no
fresh Falcor signal). Reviews unchanged: github-actions (10-07) + tangent-vector's 5 COMMENTED (10-16)
— all 9 inline comments have `in_reply_to_id: null`, so still 0 author replies; dshreiner-nv/jkwak-work
still requested; only PR comment is coderabbit 10-07. #13419 open, 1 comment (bot triage), updated
10-08. **Dormant 47 days.** One dashboard line sent (id 3). Next one-shot: `rechase-13419-pr13487-<next>`
(2026-12-09).

**2026-11-17 — spin-off filing #14556 (compiler crash, self-referential `extern const`):** filed by
nv-slang-bot with full verification in the body (SIGSEGV repro, root cause: extern branch of
`tryConstantFoldDeclRef` bypasses check-time circularity detection → unguarded recursion in
`lowerConstantDeclCommon`; reachable since #14549 allowed extern-derived link-time `vk::binding`
args). Live-read: open, 0 comments, no labels/assignees; no prior chain owns #14556. Disposition per
filing policy: filed-only — NO triage dispatch; any triage/fixer start is the operator's call.
