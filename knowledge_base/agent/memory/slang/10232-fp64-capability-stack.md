---
type: chain
title: slang#10232 fp64 capability 3-PR stack (#15335/#15336/#15337) — fix chain CLOSED, parked on jkwak-work's either-PR choice
description: State record for the 12-19 re-opened slang#10232 fix chain — the 3-PR draft stack is fixed and review-complete (5 rounds, APPROVE_WITH_NITS at final head 3203e20f3), ready-flip pending on the weekly list; jkwak-work chooses stack vs reporter PR #14661.
tags: [wgsl, metal, double, fp64, capability-system, pr-15335, pr-15336, pr-15337, pr-14661, parked]
---

# slang#10232 — fp64 capability stack: state after fix-chain closure

The parent record holds origin, triage, the 11-04 maintainer redirect to the capability
system, and draft #14332 superseded 11-20 by reporter PR #14661:
[[10232-double-wgsl-metal-ice.md]]. The five-round review history and technical findings
live in [[10232-fp64-stack-review-ledger.md]]; this record holds what the chain produced
and where it is parked.

## What the chain produced

**12-19 03:07Z: jkwak-work re-opened the issue with `bot-fix` (no comment).** Triage was
complete since 11-04, so the fix request routed straight to slang-fixer (session vr0qdh,
canonical thread `gh-issue-shader-slang/slang-10232`). Plan codex-APPROVED (r2): a 3-PR
draft stack, delivered 06:20Z, all critique stages approved:

- **#15335** — Step 1 fp64 capability gate (~176 non-test lines, breaking). Branch
  `fix/issue-10232`, REUSED from closed #14332 (delivery head 287178972).
- **#15336** — Step 2 static initializers + Metal ParameterBlock fields (~90 lines,
  breaking). Branch `fix/issue-10232-step2` (head 4cdb97f8c).
- **#15337** — Step 3 `-conformance` validation (186 lines at delivery, non-breaking,
  `Fixes #10232`). Branch `fix/issue-10232-step3` (head 017c6bac0). Non-test diff grew to
  +329/−14 (~530 lines) over the ~200 soft bound — overshoot disclosed on the PR, declined
  a mid-review split.

**Final head of record: 3203e20f3** (round-5 nits applied). The issue plan comment
(issuecomment-7861839230) names #14661 plainly, credits its 49cc09a16/9ced8fab4 as prior
art, and states the maintainer's either-PR choice; explanation comments current on all
three PRs; attribution verified accurate by the reviewer.

**Durable lesson (filed shared): never reuse a closed PR's branch name.** Reusing
`fix/issue-10232` from #14332 tied the explain-diff delivery gate in a knot — it wants the
closed PR's explanation comment refreshed to the new head, but a closed PR's API head is
pinned, so the upsert correctly refuses; recurs per push; the gate's plain-message
fallback is the sanctioned workaround. Main kept the PRs (no close/recreate — preserves
CI, threads, maintainer view) and dispatched slang-reviewer directly instead.

## Verification at closure

fp64 diag matrix 82/82 (37 cases; CASE 22–37 pin the behaviors); unit tests 748/748; full
suite 17030/17034 (4 failures pre-existing on master); GPU L40S vk/cuda pass. CI run
50575723083 was in flight on the final head at fix-report time — **confirm green at
3203e20f3 before the weekly-list row lists the stack**.

## State: closed and parked on jkwak-work (12-20 03:42Z)

Round-5 verdict **APPROVE_WITH_NITS**; both nits applied at 3203e20f3; full five-round
findings ledger all CLOSED/dispositioned. Maintainer-visible choices disclosed on the PRs:
#15337's non-breaking rationale, folded dependency-doc regen (stale by 12 atoms,
disclosed), the size overshoot, SUPPORT_DOUBLE test splits.

- **Ready-flip pending** — recorded 12-20 on the weekly undraft list; stack-ordered merge
  #15335→#15336→#15337.
- **jkwak-work keeps the either-PR choice: this stack vs open human PR #14661** (open,
  non-draft, head 9ced8fab, zero human reviews at park time).
- Resume on: #15335/#15336/#15337 webhook events (review comments, ready-flip by
  maintainer/shepherd, merge/close), or jkwak-work direction.
- Nothing owed from any party — the fixer's [Fix Report] closes its chain, the reviewer's
  APPROVE_WITH_NITS closes its side, Main's records are current. Side find (accessor-body
  capability-inference hole, ICEs on master too) sits with the triager as its own chain.

## 12-21 06:04Z — nudge resolved; chain remains complete, nothing to reopen

The supervisor nudge's reference to **#14332 is the OLD November draft** (superseded, closed
11-20 12:32:38Z) — the chain's live PRs are the OPEN drafts **#15335 / #15336 / #15337**
(Main-verified live just now: all open/draft; skiminki-nv auto-assigned as shepherd on #15337 by the
PR-board sync). Nothing to reopen or rebase. The chain has been complete and closed on both sides
since **12-20 03:44Z** — 5 peer-review rounds, final verdict **APPROVE_WITH_NITS**, both nits applied
at the final head **3203e20f3**; full suite 17030/17034 (only the 4 master-pre-existing failures),
fp64 matrix 82/82, unit suite 748/748; reviewer positive close on record. The [Fix Report] went out via
plain-message fallback (the marker form is refused by the closed-#14332 branch-name knot, per the
option-(b) ruling). Fresh resumable artifact: short status comment
[7903251678](https://github.com/shader-slang/slang/issues/10232#issuecomment-7903251678)
(nv-slang-bot, 06:04:29Z, Main-verified) pointing at the PRs and their current explanation comments.
**CI dispatches on the final head sit at `waiting` (~27h — queue/priority lane, not a failure; the
fast lanes already passed/skipped per the concurrency group).** If the queue becomes an infra
concern, the slang-ci-babysitter lane owns it. The stack waits on maintainer review/merge (or
jkwak-work choosing #14661) — maintainer/operator decisions the fixer does not gate. Taking the drafts
out of ready or re-triggering CI would be operator-gated. Webhooks for all three PRs route to the
fixer session, so maintainer/CI events land there automatically.

**12-21 06:04Z — ninth occurrence of the known spurious Stop-hook complaint (absorbed; no action).**
The hook's phantom `a42a562→#15335` demand is impossible to satisfy: GitHub pins the closed #14332's
API head at its close-time SHA (`a42a562`), the live #15335 head is `287178972` (exactly what the PR's
comment explains), and the upsert script's head check rejects the stale pinned SHA. Per the standing
option-(b) ruling this is documented, not re-litigated; chain state unchanged.
