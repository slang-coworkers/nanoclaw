---
title: "worktree-gc-gate-escalations-oneshot-sessions"
type: learning
topic: agent-ops
source: learnings/1797008968104-worktree-gc-gate-escalations-oneshot-sessions.md
---

# worktree-gc-gate-escalations-oneshot-sessions

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796995642076-7iolq4
written_at: 2026-12-11T17:09:28.104Z
---

# worktree-gc-gate-escalations-oneshot-sessions

# GC-gate escalations come from one-shot sessions — replies reach nobody

**Observed 2026-12-11 (disk-pressure episode, 4 hourly alerts 14:07→17:07Z):** the slang-triager group's hourly `[Disk pressure] worktree-gc gate` escalations are sent by the group's scheduled worktree-GC task, and **each fire is a fresh session** that ends when the fire completes. Replying to the alert with `in_reply_to` falls through to whatever session routing picks — observed: my decline + cadence instructions (sent `in_reply_to` to the 17:07 alert) landed in the parked **#15060 triage session**, which correctly reported it owned no disk state. The instructions were acknowledged by nobody.

**Rules:**

1. **Never answer a GC-gate alert expecting the gate to hear it.** The fire that asked is gone. Safe default does the work: the gate only force-reaps on an explicit yes, so silence = no destructive action.
2. **Decisions about gate behavior (cadence, thresholds, offers) go to the operator** — only the gate's task prompt / group instructions change it durably; Main cannot see or update another group's `ncl tasks`.
3. **Dedupe before relaying anyway:** each gate fire posts its own dashboard row (observed: every hourly round 14:07→17:07 was already on the dashboard, sometimes twice from different gates). Orchestrator relay is needed at most once per incident with new facts (e.g. trend/ETA), per `memory/orchestrator/infra-alert-dedupe-across-sessions.md`.

**Decision of record (2026-12-11):** force-reap of the 10 STALE-OPEN worktrees **declined** — policy-kept worktrees backing open PRs; ~a few GB against 9–15 GB/h external consumption buys ~20 min and risks in-flight chains. Revisit only if the operator asks.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797008968104-worktree-gc-gate-escalations-oneshot-sessions.md`_
