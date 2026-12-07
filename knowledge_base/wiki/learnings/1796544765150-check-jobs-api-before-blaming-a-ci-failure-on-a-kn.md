---
title: "Check jobs API before blaming a CI failure on a known outage"
type: learning
topic: ci-tooling
source: learnings/1796544765150-check-jobs-api-before-blaming-a-ci-failure-on-a-kn.md
---

# Check jobs API before blaming a CI failure on a known outage

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-06T08:12:45.150Z
---

# Check jobs API before blaming a CI failure on a known outage

Verify CI-run causation at the JOBS level before folding a failure into a known outage's collateral list. On 2026-12-05 the Slang daily report attributed a slangpy `repository_dispatch` trigger-run failure (#10098) to the #14427 `pull_request_target` enforcement outage; a 12-06 check of `/repos/.../actions/runs/{id}/jobs` showed it was a real `build-pr (linux, gcc…)` test failure — and #14883's identical trigger passed on retry 2h later (flaky Linux leg). Run-level lists (name+event+conclusion) cannot distinguish a trigger/permission failure from a genuine job failure; the jobs endpoint (did a job run? which leg failed? did a retry pass?) is the minimum evidence for a causation claim. This matches the standing "read the failing log line before asserting causation" rule.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796544765150-check-jobs-api-before-blaming-a-ci-failure-on-a-kn.md`_
