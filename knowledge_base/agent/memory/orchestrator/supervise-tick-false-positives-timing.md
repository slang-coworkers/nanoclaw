---
type: runbook
description: /supervise-issues false-positive shapes from TIMING (pull-vs-scan windows, in-place edits, mid-turn fixers) and from bookkeeping noise (babysitter sweeps, re-triage batches, stale ci_failed webhooks). Split from supervise-tick-false-positives.md 2026-12-10. CORRECTED 2026-12-11: the "gate's pre-botbind phantom nudges" shape was WRONG and is removed — see the correction note below.
---

# False positives: timing windows & bookkeeping noise

Parent: [[orchestrator/supervise-tick-false-positives.md]]. Verify the row, record the disposition in
`disp-overrides.json`, re-scan.

**CORRECTION 2026-12-11 (operator order) — the "gate's pre-botbind phantom nudges" shape below was WRONG and is
removed.** This page previously read the recurring gate nudge flags of ticks 456–482 as a structural gate defect
("gate's incremental scan runs before botbind"). In fact the flags were REAL: the gate's pull
(`.supervise-gate/last/payload.json`) showed a failed turn (the 2026-11-16 provider-failure outbound) on 10 of the
12 flagged chains, while the tick's private `lo-cache.json` carried old last-outbound values forward, so the
failures never reached the tick's payload and its scan read action=none. The defect was the tick's private pull,
not the gate. That pull is retired; the tick now pulls through the gate cache, so the tick scans the same data
the gate flagged and every `data.nudge`/`data.escalate` chain must come out of the tick's scan with the same
action. The parked dispositions on those chains (read-only-role, human-owned:advisory, pr-open) still stand as
dispositions — what was wrong was calling the gate's flags phantom.

| Shape | Detector | Disposition |
|---|---|---|
| A triage that posted between pull and scan reads as `silent` | issue's last comment is newer than the pull | none — re-check, don't nudge |
| Newest row is an `in` but the session was correctly silent | `.claude-trace` final response is an `<internal>` "no reply owed" turn (#13544 triager) | none |
| Human-last, but the reply went into an **in-place edit** of our earlier comment (scan reads only comment `created_at`) | our comment's `updated_at` is after the human comment; the triager's `[Report]` says "edited in place" (#13632, #13653, tick 294) | `external-pr` when a reporter PR owns the fix, else `advisory:…` |
| Burst of reporter replies all answered within minutes (one contributor, many chains) | Main's newest `out` on each chain is after the comment; check per chain, not as a batch (13 chains, tick 294) | `external-pr` / `advisory:maintainer-decision` |
| "fixer owns this chain, no PR, silent" while the fixer is mid-turn (its last `out` was an ack or progress line hours ago) | `.claude-trace/session-<sid>.jsonl` last `request.timestamp` within minutes; worktree mtime fresh (#13789, #13793, tick 296); with no PR yet the commits themselves are invisible — blind-spot shape 21 | board note only — **do not persist** a disposition: every `advisory:` token is human-owned and never expires, so it would hide a later real stall |
| Reviewer chain flagged "human spoke last, unanswered" right after its dispatch (human-PR review pipeline runs ~55–60 min dispatch→first outbound: #9177 chain 04:43Z→05:37Z; #14959 chain 05:30Z→06:30Z) | owning slang-reviewer session exists, created <1 h ago, container running, 0 failed turns, no nv-slang-bot review on the PR yet (tick 514, #15343: gate flagged 31 min after the 04:29Z webhook dispatch) | board note only — same rule as mid-turn fixers; no nudge, no persisted disposition (it must re-flag next tick if the reviewer is genuinely stalled) |
| Session-only "update" on a chain that is some coworker's parent edge (the CI babysitter's sweeps land on Main's slangpy#1223 session every 2 h) | the moved rows are `CI babysitter sweep …` inbounds; no GitHub activity since the last tick | leave it out of `real-updates.json` |
| Dashboard re-triage batch: ~61 already-triaged or maintainer-assigned issues re-sent as "New issue to triage" within minutes (tick 327) → ~61 🔼 `updated` rows with only `our_last_outbound` moved | `our_last_outbound` of the rows clusters in one ~15-min window and Main's newest `out` per chain is "already triaged / held" | count it, fold the rows into "unchanged", list only the chains that got a real GitHub post (#14208, rhi#960) |
| Stale `github.ci_failed` webhook on a fixer session (blind.py shows it as an unanswered `in`) | the run is a bot `workflow_dispatch` ~30 days old whose `falcor-build-approval-gate` job ended `failure` at created_at+30 d with every build job skipped; head often older than the PR head (#13345, #13356, tick 316). ~96 bot runs were `waiting` at 10-31, so expect a wave | none — not a code failure; fold into the fleet-CI operator decision |
| Flagged `silent ≥4h` rows whose dispatch landed **between the tick's pull and its scan** (tick 350: four rows dispatched 04:00–04:08Z, pull was 04:05Z) | sessions re-listed after the pull shows fresh sessions on the flagged threads absent from `payload*.json` | patch payload5 with the fresh sessions + `our_last_outbound`, re-scan; no disposition |
