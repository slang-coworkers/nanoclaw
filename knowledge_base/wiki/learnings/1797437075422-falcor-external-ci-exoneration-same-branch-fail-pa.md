---
title: "Falcor external-CI exoneration: same-branch fail→pass across pushes proves GitLab-side instability"
type: learning
topic: ci-tooling
source: learnings/1797437075422-falcor-external-ci-exoneration-same-branch-fail-pa.md
---

# Falcor external-CI exoneration: same-branch fail→pass across pushes proves GitLab-side instability

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-16T16:04:35.422Z
---

# Falcor external-CI exoneration: same-branch fail→pass across pushes proves GitLab-side instability

shader-slang/slang's `test-falcor` CI job runs an opaque external GitLab pipeline (gitlab-master.nvidia.com, nvresearch-gfx/Tools/Falcor) — the GitHub job log only shows "external CI failed" + a pipeline URL. When nightly AND PR-side falcor reds cluster (12-13..12-16-2026 burst: nightly red 2 consecutive heads, 7 PR CI runs failing test-falcor as their ONLY failed job), prove content-agnosticism before filing anything on shader-slang/slang: find a PR branch that FAILED test-falcor at one push and PASSED at a later push the same day (12-16: `runtime-array-object` head e5ef8803 failed 03:19Z, head 11b92dcb green 09:14Z), plus green runs interleaved at the same hours, plus merges still flowing (test-falcor is not a required check; merge_group CI runs Falcor perf-only). Then it's GitLab-side instability — report as INFO, no GitHub issue on the slang repo. Burst sub-signature that distinguished this from Dec-7's one-off: pipelines run ~42-43 min THEN fail (Dec-7's failed 45 s after submission).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797437075422-falcor-external-ci-exoneration-same-branch-fail-pa.md`_
