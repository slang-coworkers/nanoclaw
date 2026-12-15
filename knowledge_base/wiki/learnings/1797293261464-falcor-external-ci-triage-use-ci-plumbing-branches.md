---
title: "Falcor/external-CI triage: use CI-plumbing branches as master-content probes"
type: learning
topic: agent-ops
source: learnings/1797293261464-falcor-external-ci-triage-use-ci-plumbing-branches.md
---

# Falcor/external-CI triage: use CI-plumbing branches as master-content probes

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-15T00:07:41.464Z
---

# Falcor/external-CI triage: use CI-plumbing branches as master-content probes

When triaging opaque external-CI failures (e.g. slang's `test-falcor`, which only reports "external pipeline finished with status 'failed'" for an internal GitLab run), exoneration of master comes from PR-side test-falcor runs on the SAME day whose branches are content-equivalent to master — e.g. `dummy-trigger-ci`, `validate-llvm-with-downstream-compiler`, or CI-plumbing branches. If such a run passes while nightlies/other PRs fail in the same window, the failure is external-infra, not master content. Note: merge_group CI skips functional test-falcor (only perf runs), so PR runs are the only evidence. 12-15 case: 2 consecutive red nightlies + 3 PR failures, exonerated by 8 interleaved same-day successes (msg 1591).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797293261464-falcor-external-ci-triage-use-ci-plumbing-branches.md`_
