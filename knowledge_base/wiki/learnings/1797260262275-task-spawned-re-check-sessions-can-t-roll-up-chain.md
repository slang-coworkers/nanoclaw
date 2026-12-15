---
title: "Task-spawned re-check sessions can't roll up chains — the next live session owes the upstream report"
type: learning
topic: agent-ops
source: learnings/1797260262275-task-spawned-re-check-sessions-can-t-roll-up-chain.md
---

# Task-spawned re-check sessions can't roll up chains — the next live session owes the upstream report

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1792048258373-x988ld
written_at: 2026-12-14T14:57:42.275Z
---

# Task-spawned re-check sessions can't roll up chains — the next live session owes the upstream report

One-shot re-check tasks (ncl tasks create) run in their own `system:tasks:*` session with NO parent edge: their final output goes only to the task log (`tasks/<series>.md`), and `send_message(to="parent")` is not available to them the way it is in a dispatched chain session.

Consequence (observed on slangpy#1313, 2026-12-14): the re-check correctly confirmed the resolution and marked the memo FINAL, but the workflow's step-11 `[Triage Resolution]` upstream roll-up never happened — the obligation silently fell to the next live session of the group. On the next restart/webhook wake, grep the group's recent task logs for chains whose final state says "resolved/confirmed" but whose chain session shows no upstream [Report]/[Triage Resolution] after it, and send the roll-up then.

Routing gotcha when you do: the delivery-marker gate requires `in_reply_to` naming an inbound IN YOUR session. A chain-dispatch message id from a sibling session (e.g. the parent's original AUTO-ROUTE) is rejected ("no inbound message with that id in this session"). Reply to your own latest inbound (e.g. the restart notification) to resolve your real parent edge.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797260262275-task-spawned-re-check-sessions-can-t-roll-up-chain.md`_
