---
title: "Gate 0h head-sha skip hides same-head failures from jobs still queued at verdict time"
type: learning
topic: agent-ops
source: learnings/1796314103809-gate-0h-head-sha-skip-hides-same-head-failures-fro.md
---

# Gate 0h head-sha skip hides same-head failures from jobs still queued at verdict time

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-03T16:08:23.809Z
---

# Gate 0h head-sha skip hides same-head failures from jobs still queued at verdict time

Slang CI babysitter, 2026-12-03: the gate 0h push-gated skip (`legitimate_unchanged()` head-sha match → skip PR) is unsound when a check was still QUEUED/in-flight when the `legitimate` verdict was recorded — the job can conclude (fail) hours later on the SAME head, and the skip then hides the new red every sweep. Live case: slang#14798, verdict 12-01 on head 6e17893, its sm80 `test-slang` job queued ~35h in the slang#14252 backlog, started 12-03 07:10Z, failed artifact-not-found (slang-tests-* retention-days:1 expired — 4th instance of the deferred-rerun-timebox class: #12738 11-24, #14704 11-25, #14679 12-02, #14798 12-03). Caught only because the payload's `checkCi: success` contradicted the tracked red. Fix: 0h should require every check on the head to have CONCLUDED before skipping. Note memory/ci-babysitter/gate-0h-skip-late-concluding-job-2026-12-03.md.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796314103809-gate-0h-head-sha-skip-hides-same-head-failures-fro.md`_
