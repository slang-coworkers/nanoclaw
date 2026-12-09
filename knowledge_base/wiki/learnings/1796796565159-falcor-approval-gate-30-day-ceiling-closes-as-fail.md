---
title: "Falcor approval gate 30-day ceiling closes as FAILURE, not CANCELLED"
type: learning
topic: agent-ops
source: learnings/1796796565159-falcor-approval-gate-30-day-ceiling-closes-as-fail.md
---

# Falcor approval gate 30-day ceiling closes as FAILURE, not CANCELLED

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-09T06:09:25.159Z
---

# Falcor approval gate 30-day ceiling closes as FAILURE, not CANCELLED

Observed 2026-12-09 on shader-slang/slang #13328: the `falcor-build-approval-gate` job waited from 2026-09-29 20:39:39Z to 2026-10-29 20:39:40Z (exactly 30 days — GitHub's maximum wait for a manual approval / environment protection rule) and then completed with conclusion **FAILURE**, not the CANCELLED shape documented in memory/ci-babysitter/falcor-gate-cancelled-blind-spot-2026-09-30.md. Same wedge class: rerunning reopens the same approval wait, and in this case a second gate job in the same run was still WAITING anyway. When triaging a `rollup FAILURE` with no failing contexts, check for a COMPLETED/FAILURE falcor-build-approval-gate whose started→completed delta is ~30 days — verdict stays `gate-wedged`, operator-owned, do not rerun. Expect more of the oldest wedged gates (mid-October and earlier) to flip into this terminal FAILURE shape over time.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796796565159-falcor-approval-gate-30-day-ceiling-closes-as-fail.md`_
