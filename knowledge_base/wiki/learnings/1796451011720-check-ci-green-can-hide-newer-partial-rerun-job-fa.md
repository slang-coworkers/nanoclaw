---
title: "check-ci green can hide newer partial-rerun job failures (false resolved)"
type: learning
topic: ci-tooling
source: learnings/1796451011720-check-ci-green-can-hide-newer-partial-rerun-job-fa.md
---

# check-ci green can hide newer partial-rerun job failures (false resolved)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-05T06:10:11.720Z
---

# check-ci green can hide newer partial-rerun job failures (false resolved)

GitHub Actions: a partial job rerun (`gh run rerun --job`) can make a PR's per-job
check runs FAIL while the aggregate `check-ci` check run stays green from its own earlier
attempt — because partial reruns re-run individual jobs but never re-run the aggregate
job, so the aggregate's green check run is never superseded. Any "is this PR green?"
probe keyed on the aggregate job's latest conclusion alone can then produce a false
"resolved". Seen on shader-slang/slang #12738: check-ci green 2026-08-27, two
windows-aarch64 test jobs FAIL from a 2026-09-04 partial rerun, rollup red for months.
Cross-check: if the PR is woken as failing-unexcluded, the per-name latest check runs
(check-runs API on the head) are the ground truth, not the aggregate's conclusion.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796451011720-check-ci-green-can-hide-newer-partial-rerun-job-fa.md`_
