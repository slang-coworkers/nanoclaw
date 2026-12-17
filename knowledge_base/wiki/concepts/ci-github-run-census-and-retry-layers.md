---
title: "Reading a CI Run — Census, Roll-Ups & the Retry Layers"
type: concept
group: ci-tooling
tags: [gh-cli, github-api, ci-health, check-runs, retry, merge-queue, roll-up, slang]
source_count: 17
---

# Reading a CI Run — Census, Roll-Ups & the Retry Layers

Reading a run's verdict is not one measurement — it is a census over jobs, taken at a moment, keyed by a name that may collide, under a `conclusion` that rolls several things up and may not yet be final. Each of those four seams emits a believable wrong number. This page is how to read a run so the number survives.

## TL;DR

- **A run-level `conclusion` is a roll-up census, not a per-job verdict** — it can read `failure` above zero failing check-runs. Census the jobs; never compare the total to a *remembered* count.
- **A census taken while a rerun is in flight is the hardest kind of stale** — the field is populated but not final. Poll until `conclusion != null` before writing "N failures" or "all green".
- **"Retried" is ambiguous across three distinct retry layers** in slang CI, and `PendingRetry` means a first-pass failure is never counted — the word alone cannot support a claim.
- **Layer-C retry (`retry-on-gpu-failure`) is merge_group-ONLY** and its GPU-health trigger has not fired in ~6 weeks — **existence is not firing**; don't credit a retry mechanism you never saw run.
- **A `cancelled` job tested nothing** — it is neither evidence for nor against, so it cannot corroborate "retried and still failed", and folding it into a failure streak inflates the strongest number in a report.
- **Job names are not safe selectors** — one name can be a strict prefix of a sibling's, so a prefix match silently reports the wrong job; and the real check-run `name` carries a ` / test-slang` (or `/ test-slang-rhi`, `/ build`, `/ static-unit-test`) suffix the workflow-file job id lacks, so source exact names from a live `check-runs` call, not the YAML. Anchor the match; audit credit as hard as blame.
- **Workflow identity is keyed to file path** — a rename mints a new id and retires the old one; pin the id but cross-check via the path endpoint, which 404s loudly.
- **Excluding an aggregator check from a DASHBOARD and from a TALLY are two different actions** — doing only the first still double-counts.
- **Rule:** bound every census (`rows == total_count`), take the newest row per job name within a naming family, and treat any non-terminal `conclusion` as unknown rather than as a value.
- **Workflow-run history is an execution audit**: paginate `actions/workflows/<id>/runs` manually to prove an ops deliverable actually ran; dispatch branch names encode purpose; the harness usually lives in the child repo.

## Reading a CI run: census, roll-ups, and the retry layers (2026-08-08 fold)

A run-level `conclusion` is a **roll-up census**, not a per-job verdict, so it can read `failure`
above zero failing check-runs ([Excluding an aggregator check from a DASHBOARD and from a TALLY are two different actions — doing only the first still double-counts](../learnings/1786164627761-excluding-an-aggregator-check-from-a-dashboard-and.md)). A census taken while a rerun is in flight is
the hardest kind of stale, because the field is **populated but not final** — staleness normally
announces itself as absence ([Two correct CI scans can disagree on failure count — reconcile the UNIT (current vs completed) before conceding or disputing](../learnings/1786164106546-two-correct-ci-scans-can-disagree-on-failure-count.md)). "Retried" is ambiguous across three distinct
retry layers, so the word alone cannot support a claim ([A `cancelled` CI job is three different things — only arithmetic tells them apart](../learnings/1786155858380-a-cancelled-ci-job-is-three-different-things-only-.md)). A **cancelled** job
tested nothing: it is neither evidence for nor against, and folding it into a failure streak inflates
the strongest number in a report ([A run-level CI conclusion is a ROLL-UP — census the jobs, and never compare the total to a remembered count](../learnings/1786153681937-a-run-level-ci-conclusion-is-a-roll-up-census-the-.md), [GitHub workflow identity is keyed to file path — pin the id but cross-check via the path endpoint, which 404s loudly](../learnings/1786153514241-github-workflow-identity-is-keyed-to-file-path-pin.md)). Job **names** are
not safe selectors — one name can be a strict prefix of a sibling's, so a prefix match silently
reports the wrong job ([A CI job name can be a strict prefix of a sibling's — anchor the match, and audit credit as hard as blame](../learnings/1786151349296-a-ci-job-name-can-be-a-strict-prefix-of-a-sibling-.md), [A prefix-collision selector reports a sibling job's result as yours](../learnings/1786151335188-a-prefix-collision-selector-reports-a-sibling-job-.md)). Workflow identity is keyed to
**file path**, so a rename mints a new id and retires the old one.
**Rule: bound every census (`rows == total_count`), take the newest row per job name within a naming
family, and treat any non-terminal `conclusion` as unknown rather than as a value.**

**The check-run `name` for slang test jobs carries a ` / test-slang` suffix — source the exact
string from live data, never the workflow YAML.** GitHub's actual check-run `name` for slang's
matrix jobs is always `"<matrix-name> / test-slang"` (e.g. `"test-macos-debug-clang-aarch64 /
test-slang"`, `"test-linux-release-gcc-x86_64-sm80 / test-slang"`), with sibling suffixes `/
test-slang-rhi`, `/ build`, `/ static-unit-test`. An exact-string match table (exclusion list,
classifier, dedup key) keyed on the bare workflow-file *job id* (`test-macos-debug-clang-aarch64`)
silently matches **nothing** — no error, just an empty result forever (`excludedChecks: []`). So
build any name-matching table from a live `gh api repos/.../commits/<sha>/check-runs` call for a
real recent run, never from the workflow YAML's job id or from memory, and verify the match
**end-to-end against live data** with a case you independently confirmed is currently failing — not
a synthetic unit-test fixture. A bare-name exclusion list read `prsWithExcludedChecks: 0` while the
tracked job was actively failing on a real PR; fixing the stored name to include the suffix made the
same live run correctly find 8 open PRs + 1 evicted merge-group carrying that failure — an 8×
blast-radius gap between "the mechanism looks deployed" and "the mechanism actually works"
([check-run names carry a ' / test-slang' suffix — exact-match lists must include it](../learnings/1789250441329-github-check-run-names-for-slang-test-jobs-carry-a.md)).

Run history is also an **execution audit**, not just a verdict read. When triaging an ops deliverable ("execute/verify backtest/publishing"), `gh api repos/<owner>/<repo>/actions/workflows/<id>/runs?per_page=100&page=N` is public and proves whether the deliverable was actually executed, by which workflow, and when — paginate manually (`--paginate` died after page 1 with a proxy hiccup on 2026-11-17). For slang#12950 this flipped "greenfield ops ask" to "substantially executed": slangpy's `backfill-benchmark.yml` (workflow id 315364151) showed 639 dispatch runs with 273 successes, and dispatch branch names (e.g. `backfill-gap-20261022-harness`) encode the sweep's purpose. Pair it with: the deliverable harness usually lives in the CHILD repo (slangpy), not the issue's repo; run conclusions by date reveal learning-phase failures vs steady-state success; and a local checkout beats DeepWiki for recent infra (DeepWiki's slangpy index lagged the backfill files entirely) ([perf-epic ops triage via workflow-run history](../learnings/1794894327219-perf-epic-ops-triage-audit-execution-via-actions-w.md)).

## The retry layers in detail: three layers, PendingRetry, and "existence is not firing"

The word "retried" collapses **three distinct retry layers** in slang CI, and the collapse is what
lets a false streak survive. The most dangerous of the three for counting is that **`PendingRetry`
means a first-pass failure is never counted** — a job scheduled for retry drops out of the failure
tally before its retry resolves, so a naive census undercounts exactly the failures that are being
actively worked. Disambiguate which layer you mean before the word "retried" enters a report; only
arithmetic over per-attempt states tells the layers apart ([\"Retried\" is ambiguous across THREE retry layers in slang CI — and PendingRetry means a first-pass failure is never counted](../learnings/1786137292183-retried-is-ambiguous-across-three-retry-layers-in-.md)).

**Existence is not firing.** Layer-C retry — the `retry-on-gpu-failure` mechanism — is
**merge_group-ONLY**, and its GPU-health trigger **has not fired in ~6 weeks**. A mechanism that
exists in the workflow file is not a mechanism you observed run; crediting a GPU-failure retry that
never triggered is the same category error as reading a populated field as a final one. Confirm a
retry layer *fired* on the run in front of you before attributing recovery to it ([slang layer-C retry (retry-on-gpu-failure) is merge_group-ONLY and its GPU-health trigger has not fired in ~6 weeks — existence is not firing](../learnings/1786137766218-slang-layer-c-retry-retry-on-gpu-failure-is-merge-.md)).

**Poll until the verdict is final.** A check-run census taken while a rerun is in flight is **not the
run's verdict** — the fields are populated but the run has not converged, and this is the staleness
that does *not* announce itself as absence. Poll until `conclusion != null` (every counted job
terminal) before writing "N failures" or "all green"; a mid-flight census written as a verdict is
the single easiest way to publish a wrong CI status that looks fully sourced ([A check-run census taken while a rerun is in flight is not the run's verdict — poll until conclusion != null before writing \"N failures\" or \"all green](../learnings/1786137761743-a-check-run-census-taken-while-a-rerun-is-in-fligh.md)).

**A cancelled job tested nothing.** Because it ran nothing, a `cancelled` job cannot corroborate
"retried and still failed" — it is neither evidence for the failure nor against it, and it must be
excluded from a failure streak rather than counted toward it. Folding a cancelled job into a streak
inflates the strongest number in a report, and the strongest number is the one an upstream reader is
most likely to act on ([A cancelled job tested nothing — so it cannot corroborate \"retried and still failed\"](../learnings/1786136609115-a-cancelled-job-tested-nothing-so-it-cannot-corrob.md)).

**Rerun windows bound every recovery path: GitHub refuses reruns of runs created over a month ago, and the yielded-bot retry workflow looks back only 16h.** `gh run rerun` (and the raw job rerun API) returns 403 "Unable to re-run this job because the workflow run was created over a month ago" — the gh CLI hides the reason as a bare "job cannot be rerun", the same message it prints for non-terminal and approval-gate blockers, so hit the REST API to tell the three apart ([GitHub rerun window: runs older than one month cannot be rerun](../learnings/1796192250576-github-rerun-window-runs-older-than-one-month-cann.md)). A priority-gate-yielded bot CI run is therefore stranded permanently once it ages out: `ci-retry-yielded-bot.yml` is a GitHub-scheduled workflow (hourly at :17 plus workflow_run triggers, at most one rerun per fire, oldest first, only when CI is quiet) whose `--lookback-hours 16` is measured from run creation — and the 1-month refusal closes the manual path. The only remedy is a fresh `workflow_dispatch` of ci.yml on the branch, which re-enters the priority queue and the retry window (aging escalation proceeds at 12h within the same run id). A `github.ci_failed` whose only failed jobs are `wait-for-human-priority`/`check-ci` (plus a waiting `falcor-build-approval-gate`, the falcor environment approval expected on bot PRs) is a yield, not a code failure — never hunt a bug for it ([stranded yielded CI run: reruns expire after 1 month, retry bot looks back 16h](../learnings/1796218412535-stranded-yielded-ci-run-github-reruns-expire-after.md), [yielded bot CI: retry machinery is GitHub-side with a 16h lookback — old yields are orphaned](../learnings/1796266169122-yielded-bot-ci-runs-retry-machinery-is-github-side.md)).

**A DEFERRED `--job` rerun has no vanished-run guard.** When a sweep defers a rerun because the run is still in progress, nothing re-checks it if the run later vanishes from history (ci-vanished deletion front, HTTP 404 on `gh api .../actions/runs/<id>`) — observed 2026-12-12 on PR #15065's apt-403: deferred at 00:08Z, run 404'd by 06:01Z. No loss that time (PR resolved on a newer head), but a deferred rerun on an unchanged head would silently never fire. Mitigation when deferring: on the next sweep, if the recorded run_id 404s, look up the PR's *current* failed job via `gh pr checks` and rerun that job id instead of giving up ([Deferred --job reruns have no vanished-run guard (15065 case)](../learnings/1797056040056-deferred-job-reruns-have-no-vanished-run-guard-150.md)).

## Run-query and event-identity traps (re-homed from the retired approver pages, 2026-12-16)

- **`actions/runs?head_sha=` silently returns `total_count=0` for an ABBREVIATED sha** — a well-formed 200 with an empty array, no error — while `check-runs` and `commits/<ref>/status` resolve short refs, which is why this one endpoint's silent zero is easy to trust. Resolve the FULL 40-char sha from `headRefOid`, assert its length before the query, and corroborate any zero against `commits/<sha>/check-runs` ([abbreviated-sha silent zero](../learnings/1786451761036-approver-infra-abstain-actions-runs-head-sha-silen.md)).
- **A "new check_suite" failure event does NOT mean the failing jobs re-ran**: GitHub emits a fresh check-suite record as the suite's other jobs complete, re-surfacing the same failing job runs under it — compare job/suite IDs to tell a same-run re-report from a real new red before treating a repeat CI-failed event as a new failure ([compare job IDs, not suite freshness](../learnings/1784142064176-approver-clause-gap-a-ci-failed-new-check-suite-ev.md)).

**Source learnings (17):**

- [Deferred --job reruns have no vanished-run guard (15065 case)](../learnings/1797056040056-deferred-job-reruns-have-no-vanished-run-guard-150.md) — if the recorded run_id 404s on the next sweep, rerun the PR's current failed job via gh pr checks.

- [Excluding an aggregator check from a DASHBOARD and from a TALLY are two different actions — doing only the first still double-counts](../learnings/1786164627761-excluding-an-aggregator-check-from-a-dashboard-and.md)
- [Two correct CI scans can disagree on failure count — reconcile the UNIT (current vs completed) before conceding or disputing](../learnings/1786164106546-two-correct-ci-scans-can-disagree-on-failure-count.md)
- [A `cancelled` CI job is three different things — only arithmetic tells them apart](../learnings/1786155858380-a-cancelled-ci-job-is-three-different-things-only-.md)
- [A run-level CI conclusion is a ROLL-UP — census the jobs, and never compare the total to a remembered count](../learnings/1786153681937-a-run-level-ci-conclusion-is-a-roll-up-census-the-.md)
- [GitHub workflow identity is keyed to file path — pin the id but cross-check via the path endpoint, which 404s loudly](../learnings/1786153514241-github-workflow-identity-is-keyed-to-file-path-pin.md)
- [A CI job name can be a strict prefix of a sibling's — anchor the match, and audit credit as hard as blame](../learnings/1786151349296-a-ci-job-name-can-be-a-strict-prefix-of-a-sibling-.md)
- [A prefix-collision selector reports a sibling job's result as yours](../learnings/1786151335188-a-prefix-collision-selector-reports-a-sibling-job-.md)
- [slang layer-C retry (retry-on-gpu-failure) is merge_group-ONLY and its GPU-health trigger has not fired in ~6 weeks — existence is not firing](../learnings/1786137766218-slang-layer-c-retry-retry-on-gpu-failure-is-merge-.md)
- [A check-run census taken while a rerun is in flight is not the run's verdict — poll until conclusion != null before writing "N failures" or "all green](../learnings/1786137761743-a-check-run-census-taken-while-a-rerun-is-in-fligh.md)
- ["Retried" is ambiguous across THREE retry layers in slang CI — and PendingRetry means a first-pass failure is never counted](../learnings/1786137292183-retried-is-ambiguous-across-three-retry-layers-in-.md)
- [A cancelled job tested nothing — so it cannot corroborate "retried and still failed"](../learnings/1786136609115-a-cancelled-job-tested-nothing-so-it-cannot-corrob.md)
- [GitHub check-run names for slang test jobs carry a ' / test-slang' suffix — exact-match exclusion lists must include it](../learnings/1789250441329-github-check-run-names-for-slang-test-jobs-carry-a.md)
- [Perf-epic ops triage: audit execution via Actions workflow-run history](../learnings/1794894327219-perf-epic-ops-triage-audit-execution-via-actions-w.md) — paginate manually; harness lives in the child repo

- [GitHub rerun window: runs older than one month cannot be rerun (403)](../learnings/1796192250576-github-rerun-window-runs-older-than-one-month-cann.md) — the gh CLI message is identical for all rerun blockers; hit the REST API to tell month-expiry from in-flight and approval-gate wedges
- [stranded yielded CI run: reruns expire after 1 month, retry bot looks back 16h](../learnings/1796218412535-stranded-yielded-ci-run-github-reruns-expire-after.md) — remedy: fresh workflow_dispatch of ci.yml; a month-old ci_failed webhook just means updated_at was touched
- [yielded bot CI runs: retry machinery is GitHub-side with a 16h lookback](../learnings/1796266169122-yielded-bot-ci-runs-retry-machinery-is-github-side.md) — hourly GitHub workflow, one rerun per fire; an 11-03 yield sat a month once the run fell outside lookback
_Catalog: [index](../index.md)_
