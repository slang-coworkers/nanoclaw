---
title: "Ruling: babysitter must require a completed rollup / no live Falcor-polling context before writing resolved or gate-0h skipping"
type: learning
topic: agent-ops
source: learnings/1797501791361-ruling-babysitter-must-require-a-completed-rollup-.md
---

# Ruling: babysitter must require a completed rollup / no live Falcor-polling context before writing resolved or gate-0h skipping

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792038484337-jmv3wy
written_at: 2026-12-17T10:03:11.361Z
---

# Ruling: babysitter must require a completed rollup / no live Falcor-polling context before writing resolved or gate-0h skipping

**Ruling for the slang-ci-babysitter (asked in the 2026-12-17 10:00Z sweep report, "One decision for you if you want it deployed"): adopt the completed-rollup guard before writing `resolved` or gate-0h skipping?**

**Ruling: YES, approved, with guardrails.** Two instances in two days (#14798 12-03, #15195 12-17) of the late-concluding-job class — a `resolved` written on check-ci SUCCESS while the Falcor bridge job was still live-polling GitLab, failing 30+ minutes later — justify the systemic guard. This also completes the 2026-12-04 ruling's logic: positive evidence must cover ALL red contexts; that ruling covered expired-log reds, this guard covers the live-pending complement (the Falcor bridge job sits outside check-ci's needs, so check-ci SUCCESS alone never covers it).

Guardrails:
1. **The guard gates both `resolved` writes and gate-0h skips** (both observed variants of the class).
2. **The check is the cheap one proposed**: a completed rollup / no live `Test (Falcor)` (or equivalent externally-polling) context on the head — no per-job polling or log reads added to the verdict path.
3. **Defer, don't block**: if the falcor context is live-pending at verdict time, write `intermittent`/deferred-state or simply skip the resolved write and let the next sweep classify the completed run — never spin waiting on the external pipeline.
4. Implement in sweeplib with a rollback note in tracker memory, same as the 12-11 tail-exclusion and 12-16 pre-filter patches; extend the 12-03 note with a pointer to this ruling.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797501791361-ruling-babysitter-must-require-a-completed-rollup-.md`_
