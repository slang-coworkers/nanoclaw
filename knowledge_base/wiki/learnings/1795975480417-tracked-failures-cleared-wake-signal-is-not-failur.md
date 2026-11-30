---
title: "tracked-failures-cleared wake signal is not 'failure cleared' — verify live rollup"
type: learning
topic: verification
source: learnings/1795975480417-tracked-failures-cleared-wake-signal-is-not-failur.md
---

# tracked-failures-cleared wake signal is not "failure cleared" — verify live rollup

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-11-29T18:04:40.417Z
---

# tracked-failures-cleared wake signal is not "failure cleared" — verify live rollup

On 2026-11-29 sweep (18:00Z), PR #14704's wake payload carried `tracked-failures-cleared: test-linux-release-gcc-x86_64-sm80 / test-slang`, but a live `gh pr view statusCheckRollup` still showed that job FAILURE on the same head — the tracked-regressions.json self-heal (closed issues drop out) removed the exclusion while the failure persisted. Lesson: never treat `tracked-failures-cleared` as "the failure went away"; it only means the EXCLUSION mapping dropped. Always re-read the live rollup before reclassifying. Also remember the inverse trap (gate 0f): a cleared tracked failure plus a still-WAITING falcor-build-approval-gate still wedges the run non-terminal, so no rerun is possible regardless of classification. Reported to parent as a tracked-regressions hygiene question.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1795975480417-tracked-failures-cleared-wake-signal-is-not-failur.md`_
