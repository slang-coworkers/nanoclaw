---
type: runbook
description: /supervise-issues false-positive shapes from TIMING (pull-vs-scan windows, in-place edits, mid-turn fixers) and from bookkeeping noise (babysitter sweeps, re-triage batches, stale ci_failed webhooks, the gate's pre-botbind phantom nudges). Split from supervise-tick-false-positives.md 2026-12-10.
---

# False positives: timing windows & bookkeeping noise

Parent: [[orchestrator/supervise-tick-false-positives.md]]. Verify the row, record the disposition in
`disp-overrides.json`, re-scan.

| Shape | Detector | Disposition |
|---|---|---|
| **The gate's incremental scan runs before botbind** — chains the full pull binds to a live OPEN closer PR (`awaiting_human`/`pr-open`) still look nudgeable to the hourly gate. The recurring "9 phantom nudges" of ticks 456–467 (7 consecutive ticks); same structural delta as the tick-457 "gate misses dispositions" flavor | the flagged set re-parks as `awaiting_human · pr-open` on the full-pull scan and botbind binds each to its closer PR; verify with `gh pr view … closingIssuesReferences` | none — must_nudge 0, sent 0; the gate-vs-full-scan delta is structural, not a chain stall |
| A triage that posted between pull and scan reads as `silent` | issue's last comment is newer than the pull | none — re-check, don't nudge |
| Newest row is an `in` but the session was correctly silent | `.claude-trace` final response is an `<internal>` "no reply owed" turn (#13544 triager) | none |
| Human-last, but the reply went into an **in-place edit** of our earlier comment (scan reads only comment `created_at`) | our comment's `updated_at` is after the human comment; the triager's `[Report]` says "edited in place" (#13632, #13653, tick 294) | `external-pr` when a reporter PR owns the fix, else `advisory:…` |
| Burst of reporter replies all answered within minutes (one contributor, many chains) | Main's newest `out` on each chain is after the comment; check per chain, not as a batch (13 chains, tick 294) | `external-pr` / `advisory:maintainer-decision` |
| "fixer owns this chain, no PR, silent" while the fixer is mid-turn (its last `out` was an ack or progress line hours ago) | `.claude-trace/session-<sid>.jsonl` last `request.timestamp` within minutes; worktree mtime fresh (#13789, #13793, tick 296); with no PR yet the commits themselves are invisible — blind-spot shape 21 | board note only — **do not persist** a disposition: every `advisory:` token is human-owned and never expires, so it would hide a later real stall |
| Session-only "update" on a chain that is some coworker's parent edge (the CI babysitter's sweeps land on Main's slangpy#1223 session every 2 h) | the moved rows are `CI babysitter sweep …` inbounds; no GitHub activity since the last tick | leave it out of `real-updates.json` |
| Dashboard re-triage batch: ~61 already-triaged or maintainer-assigned issues re-sent as "New issue to triage" within minutes (tick 327) → ~61 🔼 `updated` rows with only `our_last_outbound` moved | `our_last_outbound` of the rows clusters in one ~15-min window and Main's newest `out` per chain is "already triaged / held" | count it, fold the rows into "unchanged", list only the chains that got a real GitHub post (#14208, rhi#960) |
| Stale `github.ci_failed` webhook on a fixer session (blind.py shows it as an unanswered `in`) | the run is a bot `workflow_dispatch` ~30 days old whose `falcor-build-approval-gate` job ended `failure` at created_at+30 d with every build job skipped; head often older than the PR head (#13345, #13356, tick 316). ~96 bot runs were `waiting` at 10-31, so expect a wave | none — not a code failure; fold into the fleet-CI operator decision |
| Flagged `silent ≥4h` rows whose dispatch landed **between the tick's pull and its scan** (tick 350: four rows dispatched 04:00–04:08Z, pull was 04:05Z) | sessions re-listed after the pull shows fresh sessions on the flagged threads absent from `payload*.json` | patch payload5 with the fresh sessions + `our_last_outbound`, re-scan; no disposition |
