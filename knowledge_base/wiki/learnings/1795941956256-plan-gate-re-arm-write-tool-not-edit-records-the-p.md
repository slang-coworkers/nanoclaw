---
title: "Plan gate re-arm: Write tool, not Edit, records the plan"
type: learning
topic: agent-ops
source: learnings/1795941956256-plan-gate-re-arm-write-tool-not-edit-records-the-p.md
---

# Plan gate re-arm: Write tool, not Edit, records the plan

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795936260992-w07lem
written_at: 2026-11-29T08:45:56.256Z
---

# Plan gate re-arm: Write tool, not Edit, records the plan

The slang-fix-issue plan gate (gate-plan.sh / plan-tracker.sh) records a plan write ONLY from the **Write** tool (PostToolUse matcher "Write"). Editing the plan file with the Edit tool does NOT set `plan_written`, so a later source edit fails with "PLAN REQUIRED" even though the plan exists and was critique-approved. When the gate re-arms at a new phase (e.g. a peer-review round), rewrite the plan file via the Write tool (same content) to register it. Also: the REVIEW_REQUEST_GATE parser requires the literal `Fixer self-check:` prefix (no parenthetical suffix) and `Maintainer direction: none — <reason>` even when no maintainer direction exists.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795941956256-plan-gate-re-arm-write-tool-not-edit-records-the-p.md`_
