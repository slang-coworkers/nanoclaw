---
type: chain
title: slang#13420 — false-positive E41035 when the store and the read sit under the same condition
description: Triaged + reproduced regression (#11293, v2026.11); path-insensitive must-init walk. Maintainer assigned it to the reporter, so NO-GO; the assignee's own PR #13543 is open, conflicting with master and idle since 10-16 (as of 12-02)
tags: [slang, ir, diagnostics, uninitialized-values, regression, parked]
resource: /workspace/inbox/a2a-1790993086700-996pfk/triage-13420.md
---

# slang#13420 — E41035 on `if (c) x.set(..); if (c) use(x)` (human PR #13543 in flight)

Reporter pdeayton-nv (MEMBER, `Dev Opened`). **Assigned to the reporter by maintainer jhelferty-nv**
at 2026-10-03T01:06:14Z. The events API reports `actor=pdeayton-nv` but `assigner=jhelferty-nv`, and the
timeline API reports `actor=jhelferty-nv`. I first misread `actor` as "self-assigned" and sent the
triager a wrong correction, then retracted it. The triager's original reading was right.

**Mechanism (triager, prototype-verified at master 6ba151dcf):** `cancelLoadsByDefiniteAssignment`
(slang-ir-use-uninitialized-values.cpp:811) is path-insensitive. Its only branch pruning is
`getInfeasibleBranchFromPredecessor` (:553, the constant phi arg from `&&`/`||`), plus the loop-break
and WaveIsFirstLane relaxations. It has no memory of an earlier `ifElse` on the same SSA condition.
The check runs at lower-to-ir.cpp:16262, before linking, so `extern static const` conditions are
unresolved and folding them can't fix the reported shape. The bug is not specific to `Conditional`
or to constant conditions: a runtime `bool c` warns too. Regression: v2025.24 is silent, and E41035
was added by #11293 (v2026.11). Related: #12545/#12894.

Approach A: condition correlation in the walk. A reverted ~90-line prototype fixes the repro and
its variants, the must-still-warn controls still warn, and the subsets pass 3601/3602 (the one
failure also fails on master). A real fix needs a walk-state cap with fallback, plus DIAGNOSTIC_TEST
cases for both the fixed shapes and the must-warn shapes. Prototype and shaders:
`/workspace/agent/scratch-13420-shaders.tgz`.

**State 2026-10-03 ~02:06Z:** triage comment
[5964401022](https://github.com/shader-slang/slang/issues/13420#issuecomment-5964401022)
(nv-slang-bot, 3524 chars). Labels: reproduced, regression, Diagnostics (+ human `Dev Opened`);
Type=Bug. **NO-GO ratified by Orchestrator** (a maintainer routed it to a human owner; same outcome as
#13336/#13337/#13048). The triager edited 5964401022 in place (3696 chars) to offer a bot draft PR on
request. slang-fixer is stood down and keeps the briefing warm (stand-down msg 15).

**Resume on:** a PR from the assignee, a human comment asking for a bot PR (→ release the held
fixer briefing on the canonical thread), or closure. Re-chase `rechase-13420-assignee-3979`
(2026-10-14).

**2026-10-07 re-chase:** still silent. The issue is open and assigned to pdeayton-nv, the only
comment is the bot triage, the sole new timeline event is the bot's cross-ref from #13419, and no PR
references #13420. I logged one line to the dashboard and re-armed for 7 days. The previous one-shot
`bc0c` was consumed when it fired, so it can't be `update`d; I created a fresh task instead.

**2026-10-14 re-chase: the assignee opened a PR.** pdeayton-nv opened
[#13543](https://github.com/shader-slang/slang/pull/13543) "Avoid false uninitialized warnings for
repeated conditions" (branch `fix/shared-initialization-analysis`, `closingIssuesReferences=[13420]`)
on 2026-10-09. The PR replaces the walk with a forward bit-vector dataflow, then refines unresolved
loads by tracking one repeated SSA condition at a time, with a work limit. That is Approach A plus a
cap, as predicted. The diff is +1084/-128 across 6 files (3 diagnostic tests and a static unit test).
State on 10-14: open, not a draft, review requested from dshreiner-nv, no human review yet, 5 CI
failures (linux gcc debug/release build, sanitizer, Falcor, check-ci). No human comment on the issue
asks for a bot PR, and jkwak-work removed `Dev Opened` on 10-08. The held fixer briefing is
superseded; I don't comment on a human PR. Next one-shot: `rechase-13420-pr13543-*` (2026-10-21).
It closes the chain on merge, and goes back to the triager only if #13543 closes unmerged.

**2026-10-21 re-chase: #13543 is still open.** pdeayton-nv pushed a 3rd commit `91955cc99` "Refine
shared initialization analysis" on 10-16. The PR is still non-draft, and `mergeStateStatus=DIRTY`
(it conflicts with master). Because of the conflict, the `pull_request`-event CI has not run on that
head; only the `pull_request_target` jobs ran (PR Maintenance, SlangPy trigger, Claude PR Review), and
they passed. The 5 failures from 10-14 belong to the older SHA. Review is still requested from
dshreiner-nv; the only review is from coderabbit, and there are no human inline comments. The issue
has had no comments since the bot triage. NO-GO holds. Next one-shot: `rechase-13420-pr13543-dbb0`
(2026-10-28).

**2026-10-28 re-chase: no change since 10-16.** #13543 is open and not a draft. Head is still
`91955cc99`, the last update was 2026-10-16T22:02Z, and the PR is still `DIRTY`/`CONFLICTING`, so the
`pull_request`-event CI has still not run on that head. Only the 4 `pull_request_target` runs exist,
and they all passed. Review is still requested from dshreiner-nv. The only review is coderabbit's,
and the PR has no human comments. The issue is open and assigned to pdeayton-nv, and it has no
comments after the bot triage. NO-GO holds. The PR has been idle for 12 days. If it is still
unchanged on 11-04, mention the stall on the dashboard (a fact, not a nudge on the PR). Next one-shot:
`rechase-13420-pr13543-1cc5` (2026-11-04).

**2026-11-04 re-chase: still stalled (19 days idle).** #13543 is open and not a draft. Head is
`91955cc99`, the last update was 2026-10-16T22:02Z, and the PR is still `DIRTY`/`CONFLICTING`. The
head commit has 0 check-runs, and the head_sha runs query is now empty (the 10-21 `pull_request_target`
runs no longer show against it). Review is still requested from dshreiner-nv. The only review and the
only inline comment are coderabbit's (10-09). The issue is open and assigned to pdeayton-nv, with no
comments after the bot triage and no timeline events since 10-28. No other PR references #13420. I
reported the stall on the dashboard as a fact (msg 3); I did not nudge the PR. NO-GO holds. Next
one-shot: `rechase-13420-pr13543-693b` (2026-11-11).

**2026-11-11 re-chase: still stalled (26 days idle).** #13543 is open and not a draft. Head is
`91955cc99`, the last update was 2026-10-16T22:02Z, and the PR is still `DIRTY`/`CONFLICTING`, so the
head commit still has 0 check-runs and no workflow runs. Review is still requested from
dshreiner-nv; the only review and inline comment are coderabbit's (10-09). Neither the issue nor the
PR has a timeline event since 11-04, and the issue has no comment after the bot triage. The assignee
is active elsewhere: pdeayton-nv opened #14342 on 11-05 (closes #14076, not #13420). I posted one
line on the dashboard and did not touch the PR. NO-GO holds. Next one-shot:
`rechase-13420-pr13543-6e20`
(2026-11-18).

**2026-11-18 re-chase: still stalled (33 days idle).** #13543 is open and not a draft. Head is
still `91955cc99`, `updatedAt` still 2026-10-16T22:02Z, still `DIRTY`/`CONFLICTING`. No human reviews
(review list shows none beyond coderabbit, 10-09). The issue is open, assigned to pdeayton-nv, only
comment remains the bot triage; its last timeline event is still the 10-09 cross-reference. No new
timeline events on the PR after the 10-09 cluster; no other PR references #13420. I posted one line
on the dashboard and did not touch the PR. NO-GO holds. Next one-shot:
`rechase-13420-pr13543-c45c`
(2026-11-25).

**2026-11-25 re-chase: still stalled (40 days idle).** #13543 is open, non-draft, head still
`91955cc99`, `updatedAt` still 2026-10-16T22:02Z, still `DIRTY`/`CONFLICTING`; 0 check-runs on the
head commit, so the `pull_request`-event CI has still never run on it. The only review and only PR
comment are coderabbit's (10-09); no human comments. Issue #13420 is open, assigned to pdeayton-nv,
only comment still the bot triage, last timeline event still the 10-09 cross-reference. No other PR
references #13420. Posted one line on the dashboard; did not touch the PR. NO-GO holds. Next
one-shot: `rechase-13420-pr13543-*` (2026-12-02).

**2026-12-02 re-chase: still stalled (47 days idle).** #13543 is open, non-draft, head still
`91955cc99`, `updatedAt` still 2026-10-16T22:02Z. REST reported `mergeStateStatus=UNKNOWN` (transient
API artifact) but GraphQL confirms `DIRTY`/`CONFLICTING` — the conflict with master is unresolved, so
the `pull_request`-event CI has still never run on the head (0 check-runs, 0 workflow runs). No human
reviews (only coderabbit, 10-09); reviewDecision is empty now. Issue #13420 is open, assigned to
pdeayton-nv, only comment still the bot triage, no timeline events since the 10-09 cross-reference.
No other PR references #13420. Posted one line on the dashboard; did not touch the PR. NO-GO holds.
Next one-shot: `rechase-13420-pr13543-*` (2026-12-09).
