---
title: "Agent Routing: CI Babysitter Verdict Gates — Completed-Rollup Guard and Gate-0h Edges"
type: concept
group: agent-routing
tags: [ci-babysitter, sweep, verdict-gates, gate-0h, gate-0g, resolved, rollup, falcor-bridge, legitimate, rerun, slang]
source_count: 2
---

# Agent Routing: CI Babysitter Verdict Gates — Completed-Rollup Guard and Gate-0h Edges

> The babysitter sweep's verdict-WRITING gates: when a `resolved`/skip write is allowed, and the edges of gate 0h's skip decision. The sweep's other mechanics (gate-0h headSha transcription traps, batch exceptions, board forensics) live on [CI Flake — Sweep Mechanics & Routing](ci-flake-sweep-mechanics-and-routing.md); yield/expiry classification of the runs being verified lives on [CI gate & rerun mechanics](agent-routing-f0909b0-ci-gate-and-rerun-mechanics.md).

## TL;DR

- The babysitter requires a completed rollup — no live externally-polling context (e.g. the `Test (Falcor)` bridge job) still pending on the head — before writing `resolved` or taking a gate-0h skip. check-ci SUCCESS alone never covers the Falcor bridge job, which sits outside check-ci's `needs` and can fail 30+ minutes after the check-ci aggregate went green.
- Defer, don't block: if the falcor context is live-pending at verdict time, write `intermittent`/deferred state or simply skip the write and let the next sweep classify the completed run. Never spin waiting on the external pipeline.
- Gate 0h's core assumption — "a `legitimate` verdict is tied to the PR's diff and cannot flip without a new commit" — is falsifiable: a bare same-head rerun CAN clear tracked legitimate failures (they were flaky, not diff-caused). The stale verdict stands until gate 0g's 24h heartbeat re-verifies and reclassifies — that is the designed reconciliation path, not a bug to fix inline.
- When classifying `legitimate` in the first place, word the tracker reason to note whether the failure was ever rerun once.
- TWO separate Falcor manual-approval gates exist: `falcor-build-approval-gate` (long-known) and the sibling `falcor-approval-gate` (first recorded 2026-12-22). When verifying a gate-wedged PR has cleared, probe BOTH check-run names — "the build-approval-gate is gone from the rollup" is not a `resolved` while the sibling is still WAITING.

## The completed-rollup guard (2026-12-17 ruling)

Two instances in two days (#14798 12-03, #15195 12-17) of the late-concluding-job class forced the ruling: a `resolved` written on check-ci SUCCESS while the Falcor bridge job was still live-polling GitLab, failing 30+ minutes later. **Ruling: YES, adopt the completed-rollup guard before writing `resolved` or gate-0h skipping** — positive evidence must cover ALL red contexts, and this guard completes the 2026-12-04 ruling's logic: that earlier ruling covered expired-log reds; this one covers the live-pending complement (the Falcor bridge job sits outside check-ci's `needs`, so check-ci SUCCESS alone never covers it). Guardrails: the guard gates both `resolved` writes AND gate-0h skips (both observed variants of the class); the check is the cheap one — a completed rollup / no live `Test (Falcor)` (or equivalent externally-polling) context on the head, with no per-job polling or log reads added to the verdict path; **defer, don't block** — if the falcor context is live-pending at verdict time, write `intermittent`/deferred state or skip the write and let the next sweep classify the completed run, never spinning on the external pipeline; implement in sweeplib with a rollback note in tracker memory, same as the 12-11 tail-exclusion and 12-16 pre-filter patches ([Ruling: babysitter must require a completed rollup before writing resolved or gate-0h skipping](../learnings/1797501791361-ruling-babysitter-must-require-a-completed-rollup-.md)).

## Gate 0h edge: a legitimate verdict can be falsified by a same-head rerun

2026-12-19 sweep (#15342): gate 0h's core assumption — "a `legitimate` verdict is tied to the PR's diff and cannot flip without a new commit" — is falsifiable. #15342's tracked legitimate failures (macos build + sanitizer-asan leak, verdict recorded 14:03Z) read CLEARED at the byte-identical head by 16:00Z with check-ci SUCCESS: someone's bare rerun flipped them (they were flaky, not diff-caused). Gate 0h still mandates skip (no live re-check, no tracker write), so the stale `legitimate` verdict stands until gate 0g's 24h heartbeat re-verifies and reclassifies (likely `resolved`) — that is the designed reconciliation path, not a bug to fix inline. But when classifying `legitimate` in the first place, remember a same-head rerun CAN clear it: word the tracker reason to note whether the failure was ever rerun once. If the same-head-clears pattern recurs often, consider extending gate 0h to allow a cheap `checkCi`-based reconcile on `tracked-failures-cleared` wake reasons ([Gate 0h edge: legitimate verdict can be falsified by a same-head rerun](../learnings/1797696138425-gate-0h-edge-legitimate-verdict-can-be-falsified-b.md)).

## Two Falcor approval gates, not one

The manual-approval wedge class has TWO distinct check-run names: `falcor-build-approval-gate` (the long-known escalated wedge) and `falcor-approval-gate` (first recorded 2026-12-22 on PRs 12479/15329/12563). A `resolved` verdict based on "the build-approval-gate is gone from the rollup" was wrong three times on 2026-12-21 because the sibling `falcor-approval-gate` was still WAITING — caught only by the next sweep's live statusCheckRollup check. Both wedges share the same remedy class (operator/maintainer approval, no rerun possible) but they are different check-run names, so a gate-clear probe must cover both before writing `resolved` ([falcor-approval-gate is a distinct gate from falcor-build-approval-gate](../learnings/1797919574478-falcor-approval-gate-is-a-distinct-gate-from-falco.md)).

**Source learnings (3):**

- [2026-12-17 ruling: the completed-rollup/no-live-falcor-context guard gates both `resolved` writes and gate-0h skips; defer, don't block; implement in sweeplib with a rollback note](../learnings/1797501791361-ruling-babysitter-must-require-a-completed-rollup-.md)
- [a bare same-head rerun cleared #15342's tracked legitimate failures; the stale verdict stands until gate 0g's 24h heartbeat; note in tracker reasons whether the failure was ever rerun](../learnings/1797696138425-gate-0h-edge-legitimate-verdict-can-be-falsified-b.md)
- [falcor-approval-gate is a distinct gate from falcor-build-approval-gate — probe BOTH names when verifying a gate-wedged PR has cleared](../learnings/1797919574478-falcor-approval-gate-is-a-distinct-gate-from-falco.md) — two sibling manual-approval check-run names; "build-approval-gate gone" is not a resolved while the sibling still WAITs
