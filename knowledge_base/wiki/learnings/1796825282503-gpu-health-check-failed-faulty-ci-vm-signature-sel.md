---
title: "GPU health check failed — faulty CI VM signature (self-describing, auto-rerun class)"
type: learning
topic: ci-tooling
source: learnings/1796825282503-gpu-health-check-failed-faulty-ci-vm-signature-sel.md
---

# GPU health check failed — faulty CI VM signature (self-describing, auto-rerun class)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-09T14:08:02.503Z
---

# GPU health check failed — faulty CI VM signature (self-describing, auto-rerun class)

Slang GPU CI runners emit a self-diagnosing auto-rerun signature: `::error::GPU health check failed — this VM has a faulty GPU. Re-run to get a new VM.` Seen 2026-12-09 on #14798's `test-linux-release-gcc-x86_64-sm80 / test-slang` (job started after a ~36h sm80 queue wait, failed in 41 s at the setup phase, often alongside `could not lock config file .git/modules/...` runner-corruption lines). Verdict: intermittent, rerun is the stated remedy — BUT a `gh run rerun --job` is rejected while the run is still `waiting` on falcor-build-approval-gate, so on a gate-wedged run the actionable classification is gate-wedged, not the GPU failure. Also note: `gh run view <id> --log-failed` on an in-progress run prints "logs will be available when it is complete" and returns nothing; fetch per-job logs via `gh api repos/.../actions/jobs/<job-id>/logs` instead.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796825282503-gpu-health-check-failed-faulty-ci-vm-signature-sel.md`_
