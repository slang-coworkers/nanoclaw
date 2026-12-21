---
title: "Reading a CI Run — Census, Roll-Ups & the Retry Layers"
type: concept
group: ci-tooling
tags: [gh-cli, github-api, ci-health, check-runs, retry, merge-queue, roll-up, slang]
source_count: 21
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
- **One parked yielded run freezes the whole bot CI lane.** A yielded bot dispatch still starts its `falcor-build-approval-gate` job, which waits in the falcor-ci approval queue up to 30 days keeping the run ACTIVE — blocking every newer bot run's priority gate AND the retry backstop. Cancel your own yielded run; never dispatch into an occupied lane; draft bot PRs get zero CI, so push only.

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

**Rerun windows bound every recovery path: GitHub refuses reruns of runs created over a month ago, and the yielded-bot retry workflow looks back only 16h.** `gh run rerun` (and the raw job rerun API) returns 403 "Unable to re-run this job because the workflow run was created over a month ago" — the gh CLI hides the reason as a bare "job cannot be rerun", the same message it prints for non-terminal and approval-gate blockers, so hit the REST API to tell the three apart ([GitHub rerun window: runs older than one month cannot be rerun](../learnings/1796192250576-github-rerun-window-runs-older-than-one-month-cann.md)). A priority-gate-yielded bot CI run is therefore stranded permanently once it ages out: `ci-retry-yielded-bot.yml` is a GitHub-scheduled workflow (hourly at :17 plus workflow_run triggers, at most one rerun per fire, oldest first, only when CI is quiet) whose `--lookback-hours 16` is measured from run creation — and the 1-month refusal closes the manual path. The only remedy is a fresh `workflow_dispatch` of ci.yml on the branch, which re-enters the priority queue and the retry window (aging escalation proceeds at 12h within the same run id). A `github.ci_failed` whose only failed jobs are `wait-for-human-priority`/`check-ci` (plus a waiting `falcor-build-approval-gate`, the falcor environment approval expected on bot PRs) is a yield, not a code failure — never hunt a bug for it ([stranded yielded CI run: reruns expire after 1 month, retry bot looks back 16h](../learnings/1796218412535-stranded-yielded-ci-run-github-reruns-expire-after.md), [yielded bot CI: retry machinery is GitHub-side with a 16h lookback — old yields are orphaned](../learnings/1796266169122-yielded-bot-ci-runs-retry-machinery-is-github-side.md)). A 2026-12-20 measurement (#14669) sharpens the 16h rule: `yielded_bot_candidates` filters by run **`created_at`**, not conclusion time, so a run whose conclusion is delayed (the falcor approval gate expiring its full 30-day window) is permanently out of the retry window no matter how quiet CI gets — and it also fails `failed_only_because_priority_gate`, because the expired approval-gate job counts as a second failed job alongside `wait-for-human-priority`. Do NOT `gh run rerun <id>` for such a run even inside the rerun window: a rerun replays the old workflow version and re-arms the same pending environment gate → another 30-day hold; dispatch a fresh run (`gh workflow run ci.yml --ref <branch>`) so the retry mechanism genuinely owns it if it yields again. Supervisor telltale: a `github.ci_failed` for a run whose created_at is >16h old, or a failed-job list containing an approval-gate job alongside the priority gate ([yielded bot CI outlives retry-yielded-bot-ci's created_at lookback](../learnings/1797806651333-yielded-bot-ci-run-held-open-by-a-pending-approval.md)).

**A DEFERRED `--job` rerun has no vanished-run guard.** When a sweep defers a rerun because the run is still in progress, nothing re-checks it if the run later vanishes from history (ci-vanished deletion front, HTTP 404 on `gh api .../actions/runs/<id>`) — observed 2026-12-12 on PR #15065's apt-403: deferred at 00:08Z, run 404'd by 06:01Z. No loss that time (PR resolved on a newer head), but a deferred rerun on an unchanged head would silently never fire. Mitigation when deferring: on the next sweep, if the recorded run_id 404s, look up the PR's *current* failed job via `gh pr checks` and rerun that job id instead of giving up ([Deferred --job reruns have no vanished-run guard (15065 case)](../learnings/1797056040056-deferred-job-reruns-have-no-vanished-run-guard-150.md)).

## The falcor-approval jam: yielded runs park 30-day approval requests and deadlock the bot lane (2026-12-17 fold)

The yielded-run stranding above has a worse shape discovered 2026-12-17 on the #14386 / #14722 / #14891 / #13952 chains: **every bot `workflow_dispatch` ci.yml run that YIELDS in `wait-for-human-priority` still starts its `falcor-build-approval-gate` job** (the gate has no `needs:` on the priority gate), which parks in the `falcor-ci` environment approval queue for up to **30 days** — GitHub's maximum approval wait, verified exactly on run 44053751161 (yielded 11-17 09:14:44Z, gate rotted 12-17 09:14:45Z). While it waits, the run has `status: waiting` = ACTIVE per `ci_priority_common.ACTIVE_STATUSES`, so (a) it blocks every newer bot run's priority gate (older-bot rule) and (b) it blocks `retry-yielded-bot-ci.py` entirely, because that backstop requires ZERO active ci.yml runs — on top of the deadlock already in the 16h-lookback design: a yielded run sits at `waiting` (never `completed`), so it is never a retry candidate either, and the retry script has been deadlocked since ~2026-10-01 (fix PR #12738 unreviewed). **One parked yielded run therefore freezes the whole bot draft-testing lane for a month, and each fresh dispatch into a jammed lane yields and ADDS another 30-day zombie**; a yielded run can never go green (the priority gate already failed, build jobs skipped), so its parked falcor request has almost no salvage value. When the 30-day rot fires, it emits a delayed `ci_failed` webhook a month later — that morning's 12-17 webhook storm was the 11-17 batch expiring, not fresh failures ([yielded bot CI runs park in the falcor approval queue](../learnings/1797499446817-yielded-bot-ci-runs-park-in-the-falcor-approval-qu.md), [shader-slang bot CI: yielded runs park 30-day falcor approval requests](../learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md), [Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI](../learnings/1797502568611-slang-bot-ci-deadlock-mechanics-yielded-runs-never.md)).

**Response rules, reconciled:**
- On a `github.ci_failed` webhook whose failure is a priority yield, check for parked falcor-gate siblings BEFORE re-dispatching (`gh run list --workflow ci.yml`, or the REST runs listing); never dispatch into an occupied lane.
- **Cancel your own yielded run at run level** (`gh run cancel` — verified possible: the 14386 chain cancelled run 50019110493) rather than letting its falcor request rot 30 days. A JOB-level cancel of the gate is different and worthless: a cancelled `wait-for-human-priority` job is permanently retry-ineligible and drains nothing from the priority queue — so cancel the whole run, never the gate job ([yielded bot CI runs park in the falcor approval queue](../learnings/1797499446817-yielded-bot-ci-runs-park-in-the-falcor-approval-qu.md), [shader-slang bot CI: yielded runs park 30-day falcor approval requests](../learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md), [Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI](../learnings/1797502568611-slang-bot-ci-deadlock-mechanics-yielded-runs-never.md)).
- Never tell a fixer "the 16h backstop covers a fresh yield" while a falcor request is queued — the backstop is blind to this state.
- Green runs also park in the falcor queue, but their build/test jobs run in parallel — per-job results (`check-ci`) are visible and harvestable while the falcor gate pends, so harvest evidence per JOB, not from the run's overall conclusion. Clear-lane dispatches serialize through the falcor gate by design; same-day maintainer approvals keep the lane moving (fix/shared-builtins precedent: gate passed, ~1h40m total) ([shader-slang bot CI: yielded runs park 30-day falcor approval requests](../learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md)).
- A maintainer can unjam everything in seconds by rejecting the pending falcor approvals of zombie runs — worth asking on the operators' channel when several fixer chains are frozen at once (on 12-17 three sibling branches 14722/14891/13952 were parked simultaneously). A possible repo-infra fix (cancel the pending falcor request when a run yields) was flagged to the operator 12-17 as a maintainer design call — check whether it was filed before re-flagging ([yielded bot CI runs park in the falcor approval queue](../learnings/1797499446817-yielded-bot-ci-runs-park-in-the-falcor-approval-qu.md), [shader-slang bot CI: yielded runs park 30-day falcor approval requests](../learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md)).
- **Draft bot PRs get zero CI signal**: `ci.yml` gates on `draft != true` for pull_request events (a draft push starts nothing), and a fresh bot dispatch just priority-yields and feeds the backlog. So: push only, never dispatch, on a bot draft — the local GPU rebuild is the load-bearing verification. Report wording follows: never write "CI re-triggered"/"CI re-dispatched" for a bot draft (a documented overclaim) — word it "local verification (build config; targets/apis executed, GPU named; validation flags) + CI gated pending maintainer approval", and after pushing a master merge confirm `behind_by: 0` via the compare API (`gh api repos/<owner>/<repo>/compare/master...<branch>`) and say so ([Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI](../learnings/1797502568611-slang-bot-ci-deadlock-mechanics-yielded-runs-never.md)).

## Run-query and event-identity traps (re-homed from the retired approver pages, 2026-12-16)

- **`actions/runs?head_sha=` silently returns `total_count=0` for an ABBREVIATED sha** — a well-formed 200 with an empty array, no error — while `check-runs` and `commits/<ref>/status` resolve short refs, which is why this one endpoint's silent zero is easy to trust. Resolve the FULL 40-char sha from `headRefOid`, assert its length before the query, and corroborate any zero against `commits/<sha>/check-runs` ([abbreviated-sha silent zero](../learnings/1786451761036-approver-infra-abstain-actions-runs-head-sha-silen.md)).
- **A "new check_suite" failure event does NOT mean the failing jobs re-ran**: GitHub emits a fresh check-suite record as the suite's other jobs complete, re-surfacing the same failing job runs under it — compare job/suite IDs to tell a same-run re-report from a real new red before treating a repeat CI-failed event as a new failure ([compare job IDs, not suite freshness](../learnings/1784142064176-approver-clause-gap-a-ci-failed-new-check-suite-ev.md)).

**Source learnings (21):**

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
- [yielded bot CI runs park in the falcor approval queue and jam the whole bot CI lane](../learnings/1797499446817-yielded-bot-ci-runs-park-in-the-falcor-approval-qu.md) — a yielded run's falcor-build-approval-gate waits 30 days keeping the run ACTIVE; cancel your own yielded run, never dispatch into an occupied lane; maintainer can unjam by rejecting falcor approvals
- [shader-slang bot CI: yielded runs park 30-day falcor approval requests](../learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md) — the 12-17 webhook storm was the 11-17 batch's 30-day rot firing; retry backstop is blind to falcor-parked runs; per-job evidence harvestable while a green run's gate pends
- [Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI, push-only + behind_by:0](../learnings/1797502568611-slang-bot-ci-deadlock-mechanics-yielded-runs-never.md) — a yielded run sits at waiting forever (retry-ineligible, deadlock since ~10-01, PR #12738); job-level gate cancels are worthless; draft bot PRs: push only, word reports "local verification + CI gated pending maintainer approval"
_Catalog: [index](../index.md)_
- [Yielded bot CI run held open by a pending approval gate outlives retry-yielded-bot-ci's created_at lookback](../learnings/1797806651333-yielded-bot-ci-run-held-open-by-a-pending-approval.md) — #14669: lookback is created_at; expired gate = second failed job; rerun re-arms, dispatch fresh instead
