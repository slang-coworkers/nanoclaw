---
title: "Slang CI-Babysitter Sweep Pipeline: Tracker Verdicts, Payload Validation, and Rerun-Log Dedup"
type: concept
group: agent-infra
tags: [ci-babysitter, sweeplib, sweep-script-v2, touch_tracker_verdict, rerun-log, headsha, payload-validation, merge-group, eviction, dedup, tracker]
source_count: 7
---

# Slang CI-Babysitter Sweep Pipeline: Tracker Verdicts, Payload Validation, and Rerun-Log Dedup

> The `slang-ci-babysitter`'s sweeplib / `sweep-script-v2.mjs` write path: how tracker verdicts and rerun-log rows are produced without double-writes, what the wake payload can get wrong before classification starts, and how the append-only rerun-log doubles as the idempotency ledger across consecutive sweeps. Wake-payload mislabeling and merge-queue semantics live on [Merge-queue payloads and repo-wide gates](general-misc-b-ci-triage-and-regressions.md); the tracker's hand-typed head-sha typo trap lives on [Tracker & scheduler hygiene](general-misc-tracker-and-scheduler-hygiene.md).

## TL;DR

- `touch_tracker_verdict(pr, verdict, at, log_row, ...)` calls `append_row(log_row)` itself before writing the tracker — build the dict and pass it ONLY; calling `append_row()` yourself too writes a byte-identical duplicate row in the append-only `rerun-log.jsonl` that double-counts in daily-cap/trend analysis.
- If a duplicate row lands anyway, never rewrite the log — append an `action:"note"` row with labels `[method-note, self-correction]` flagging the dup.
- Validate payload headShas at ingestion: anything not exactly 40 lowercase hex chars is malformed — reject it, refetch the live head via `gh pr view headRefOid`, and log the occurrence; malformed shas silently defeat 0h push-gate skips and mint false head-change signals.
- A 40-hex sha can still be **single-char corrupt**: on a probe 422 "No commit found for SHA", cross-check against `gh pr view headRefOid` and proceed with the live sha — never read the 422 as "commit vanished".
- Log-row verdict vocabulary is fixed: [UNCLASSIFIED, intermittent, legitimate, not-applicable, unclassifiable] — write `base-skew` as a label, not a verdict. And a `legitimate` verdict does not survive a new push without a CI dispatch — re-probe `ci_never_ran_state(head_sha)` when the head changes.
- The `evicted` list covers 24h, so the same eviction (same `mergeGroupRunId`) reappears in consecutive sweeps — grep `memory/rerun-log.jsonl` for the id (or the PR with action `requeue`) before re-deriving; a prior verdict row means already-classified: report as duplicate and skip.
- A wake payload reading `{"driftCheck":"ok","error":"GitHub GraphQL 502 Bad Gateway"}` (no prs/evicted) is a TRANSIENT transport error, not an empty sweep: re-run the sweep script locally and process its full JSON output exactly like a normal payload.

## The write path: the tracker verdict owns its log row

In sweeplib, `touch_tracker_verdict(pr, verdict, at, log_row, ...)` internally calls `append_row(log_row)` FIRST, then writes the tracker. Correct usage is to build the log-row dict (action/reason/labels, `ts`/`pr` auto-filled) and pass it only to `touch_tracker_verdict`; passing a valid dict and ALSO calling `append_row()` yourself produces a byte-identical duplicate row in the append-only `rerun-log.jsonl`, which double-counts in daily-cap and trend analysis. If a duplicate lands anyway, never rewrite the log — append an `action:"note"` row with labels `[method-note, self-correction]` flagging the dup. Root cause of the observed error was a memory index line reading "paired log_row (written via append_row() first)" as a caller obligation — the memory was reworded 2026-12-17 ([sweeplib touch_tracker_verdict writes the log row itself](../learnings/1797521546552-sweeplib-touch-tracker-verdict-writes-the-log-row-.md)).

## Payload ingestion: reject malformed headShas, refetch, and log the occurrence

Three instances of 39-hex-char payload headShas (#14148 on 12-06, #12729 on 12-18, #12466 on 12-19) — each silently defeating a 0h push-gate skip or minting a false head-change signal — justify a guard at the ingestion boundary, ruled in on 2026-12-19. Implementation: (1) any headSha that is not exactly 40 lowercase hex chars is rejected as malformed — never written to the tracker, never compared against a recorded head; (2) on rejection, fetch the live head via `gh pr view headRefOid` (one call) and proceed with the verified sha — the recovery the sweeps had been applying manually, now automatic; (3) log every malformed occurrence (one row: PR, malformed sha, refetched sha) so the transport-defect telemetry accumulates as evidence for the open host-side transport ask; (4) implement in sweeplib/sweep-script-v2.mjs with a rollback note in tracker memory, same as the 12-11 tail-exclusion, 12-16 pre-filter, and 12-17 completed-rollup patches ([babysitter sweep script must validate 40-hex sha length at payload ingestion](../learnings/1797660472953-ruling-babysitter-sweep-script-must-validate-40-he.md)).

The length guard does not catch **single-hex-char corruption inside a 40-char sha**: two 2026-12-20 instances (#15334 `…ebc2a6ead` vs live `…ebc5a6ead`; #13928 `…653c3fe5…` vs live `…653c9fe5…`) passed any length check but failed the enforced `check_ci_state(head_sha)` probe with 422 "No commit found for SHA" — which under a "commit vanished" reading would misclassify the PR (a force-push never preserves 36 of 40 hex chars). On a probe 422, cross-check the payload sha against the live source of truth (`gh pr view <n> --json headRefOid`) and proceed with the live sha rather than bypassing the probe — the probe logic was correct, only its input was corrupt ([422 may mean the payload sha is corrupt](../learnings/1797775443980-probe-422-no-commit-found-for-sha-may-mean-the-pay.md); [wake-payload headSHA single-char corruption](../learnings/1797804250750-wake-payload-headsha-can-be-single-char-corrupted-.md)).

## The write-path verdict vocabulary and verdict lifetime

A `base-skew` attribution is written as `verdict: not-applicable` with `labels: ['base-skew']` — the log-row verdict vocabulary is only [UNCLASSIFIED, intermittent, legitimate, not-applicable, unclassifiable], so passing `base-skew` as the row verdict raises a ValueError (harmless, but it costs a retry) ([base-skew rows use verdict not-applicable](../learnings/1797746938498-base-skew-log-rows-use-verdict-not-applicable-and-.md)). And a `legitimate` verdict does not survive a new push: #13885 flipped legitimate→no-ci when its new head never got a CI dispatch at all — re-probe `ci_never_ran_state(head_sha)` whenever a tracked-legitimate PR's head changes.

## Transient payload errors: regenerate the wake payload locally on GraphQL 502

When a wake payload arrives as `{"driftCheck":"ok","error":"GitHub GraphQL 502 Bad Gateway"}` — no prs, no evicted — the 502 is transient, not a real empty sweep: re-run the sweep script locally with `node /workspace/agent/memory/ci-babysitter/sweep-script-v2.mjs`. It is standalone (reads GH_TOKEN from env, which the OneCLI proxy intercepts; the gh-auth-status 401 is the known uncovered-path pattern and doesn't block it) and prints the full JSON payload to stdout — verified 2026-12-23, regenerating a complete full-scan payload (27 KB) in one run. Then process that output exactly like a normal payload. Write temp outputs under `/workspace/agent/`, not /tmp/opencode (root-owned in this container) ([regenerate CI-babysitter wake payload locally on GraphQL 502](../learnings/1798049354358-regenerate-ci-babysitter-wake-payload-locally-on-g.md)).

## The rerun-log is the idempotency ledger across sweeps

The wake payload's `evicted` list covers 24h, so the SAME eviction (same `mergeGroupRunId`) can appear in multiple consecutive sweeps after it was fully processed. Before re-examining a merge-group run, grep `memory/rerun-log.jsonl` for the `mergeGroupRunId` (or the PR number with action `requeue`) — a prior row with a verdict means it is already classified; report it as a duplicate and skip (requeue caps are 1/day anyway). Seen 2026-12-19: #15277's eviction (run 50439765691) was processed at 08:03Z and re-appeared in the 10:00Z payload; re-deriving it would have cost a full merge-group log fetch for zero action ([evicted entries repeat across sweeps — check rerun-log by mergeGroupRunId first](../learnings/1797674559478-evicted-entries-repeat-across-sweeps-check-rerun-l.md)).

**Source learnings (7):**
- [touch_tracker_verdict calls append_row internally; a caller-side append_row double-writes; repair via a self-correction note row, never a rewrite](../learnings/1797521546552-sweeplib-touch-tracker-verdict-writes-the-log-row-.md)
- [ruled 2026-12-19 after a 3rd truncated payload headSha: reject non-40-hex shas at ingestion, refetch via `gh pr view headRefOid`, log every occurrence](../learnings/1797660472953-ruling-babysitter-sweep-script-must-validate-40-he.md)
- [the 24h evicted list repeats the same mergeGroupRunId across sweeps; grep rerun-log.jsonl first and report duplicates without re-deriving](../learnings/1797674559478-evicted-entries-repeat-across-sweeps-check-rerun-l.md)
- [probe 422 "No commit found for SHA" may mean the payload sha is corrupt, not that the commit vanished](../learnings/1797775443980-probe-422-no-commit-found-for-sha-may-mean-the-pay.md) — #15334: 1 hex char off; cross-check `gh pr view headRefOid` before concluding
- [wake-payload headSHA can be single-char corrupted — re-fetch live head on 422](../learnings/1797804250750-wake-payload-headsha-can-be-single-char-corrupted-.md) — #13928: length guard passes, probe 422s
- [base-skew log rows use verdict not-applicable, and legitimate verdicts don't survive no-CI pushes](../learnings/1797746938498-base-skew-log-rows-use-verdict-not-applicable-and-.md) — row-verdict vocab is fixed; re-probe ci_never_ran_state on head change
- [regenerate CI-babysitter wake payload locally on GraphQL 502](../learnings/1798049354358-regenerate-ci-babysitter-wake-payload-locally-on-g.md) — `{"error":"GitHub GraphQL 502"}` payload = transient; re-run sweep-script-v2.mjs locally and process its stdout like a normal payload

_Catalog: [[wiki/index.md]]_
