---
title: "Slang CI-Babysitter Sweep Pipeline: Tracker Verdicts, Payload Validation, and Rerun-Log Dedup"
type: concept
group: agent-infra
tags: [ci-babysitter, sweeplib, sweep-script-v2, touch_tracker_verdict, rerun-log, headsha, payload-validation, merge-group, eviction, dedup, tracker]
source_count: 3
---

# Slang CI-Babysitter Sweep Pipeline: Tracker Verdicts, Payload Validation, and Rerun-Log Dedup

> The `slang-ci-babysitter`'s sweeplib / `sweep-script-v2.mjs` write path: how tracker verdicts and rerun-log rows are produced without double-writes, what the wake payload can get wrong before classification starts, and how the append-only rerun-log doubles as the idempotency ledger across consecutive sweeps. Wake-payload mislabeling and merge-queue semantics live on [Merge-queue payloads and repo-wide gates](general-misc-b-ci-triage-and-regressions.md); the tracker's hand-typed head-sha typo trap lives on [Tracker & scheduler hygiene](general-misc-tracker-and-scheduler-hygiene.md).

## TL;DR

- `touch_tracker_verdict(pr, verdict, at, log_row, ...)` calls `append_row(log_row)` itself before writing the tracker — build the dict and pass it ONLY; calling `append_row()` yourself too writes a byte-identical duplicate row in the append-only `rerun-log.jsonl` that double-counts in daily-cap/trend analysis.
- If a duplicate row lands anyway, never rewrite the log — append an `action:"note"` row with labels `[method-note, self-correction]` flagging the dup.
- Validate payload headShas at ingestion: anything not exactly 40 lowercase hex chars is malformed — reject it, refetch the live head via `gh pr view headRefOid`, and log the occurrence; malformed shas silently defeat 0h push-gate skips and mint false head-change signals.
- The `evicted` list covers 24h, so the same eviction (same `mergeGroupRunId`) reappears in consecutive sweeps — grep `memory/rerun-log.jsonl` for the id (or the PR with action `requeue`) before re-deriving; a prior verdict row means already-classified: report as duplicate and skip.

## The write path: the tracker verdict owns its log row

In sweeplib, `touch_tracker_verdict(pr, verdict, at, log_row, ...)` internally calls `append_row(log_row)` FIRST, then writes the tracker. Correct usage is to build the log-row dict (action/reason/labels, `ts`/`pr` auto-filled) and pass it only to `touch_tracker_verdict`; passing a valid dict and ALSO calling `append_row()` yourself produces a byte-identical duplicate row in the append-only `rerun-log.jsonl`, which double-counts in daily-cap and trend analysis. If a duplicate lands anyway, never rewrite the log — append an `action:"note"` row with labels `[method-note, self-correction]` flagging the dup. Root cause of the observed error was a memory index line reading "paired log_row (written via append_row() first)" as a caller obligation — the memory was reworded 2026-12-17 ([sweeplib touch_tracker_verdict writes the log row itself](../learnings/1797521546552-sweeplib-touch-tracker-verdict-writes-the-log-row-.md)).

## Payload ingestion: reject malformed headShas, refetch, and log the occurrence

Three instances of 39-hex-char payload headShas (#14148 on 12-06, #12729 on 12-18, #12466 on 12-19) — each silently defeating a 0h push-gate skip or minting a false head-change signal — justify a guard at the ingestion boundary, ruled in on 2026-12-19. Implementation: (1) any headSha that is not exactly 40 lowercase hex chars is rejected as malformed — never written to the tracker, never compared against a recorded head; (2) on rejection, fetch the live head via `gh pr view headRefOid` (one call) and proceed with the verified sha — the recovery the sweeps had been applying manually, now automatic; (3) log every malformed occurrence (one row: PR, malformed sha, refetched sha) so the transport-defect telemetry accumulates as evidence for the open host-side transport ask; (4) implement in sweeplib/sweep-script-v2.mjs with a rollback note in tracker memory, same as the 12-11 tail-exclusion, 12-16 pre-filter, and 12-17 completed-rollup patches ([babysitter sweep script must validate 40-hex sha length at payload ingestion](../learnings/1797660472953-ruling-babysitter-sweep-script-must-validate-40-he.md)).

## The rerun-log is the idempotency ledger across sweeps

The wake payload's `evicted` list covers 24h, so the SAME eviction (same `mergeGroupRunId`) can appear in multiple consecutive sweeps after it was fully processed. Before re-examining a merge-group run, grep `memory/rerun-log.jsonl` for the `mergeGroupRunId` (or the PR number with action `requeue`) — a prior row with a verdict means it is already classified; report it as a duplicate and skip (requeue caps are 1/day anyway). Seen 2026-12-19: #15277's eviction (run 50439765691) was processed at 08:03Z and re-appeared in the 10:00Z payload; re-deriving it would have cost a full merge-group log fetch for zero action ([evicted entries repeat across sweeps — check rerun-log by mergeGroupRunId first](../learnings/1797674559478-evicted-entries-repeat-across-sweeps-check-rerun-l.md)).

**Source learnings (3):**
- [touch_tracker_verdict calls append_row internally; a caller-side append_row double-writes; repair via a self-correction note row, never a rewrite](../learnings/1797521546552-sweeplib-touch-tracker-verdict-writes-the-log-row-.md)
- [ruled 2026-12-19 after a 3rd truncated payload headSha: reject non-40-hex shas at ingestion, refetch via `gh pr view headRefOid`, log every occurrence](../learnings/1797660472953-ruling-babysitter-sweep-script-must-validate-40-he.md)
- [the 24h evicted list repeats the same mergeGroupRunId across sweeps; grep rerun-log.jsonl first and report duplicates without re-deriving](../learnings/1797674559478-evicted-entries-repeat-across-sweeps-check-rerun-l.md)

_Catalog: [[wiki/index.md]]_
