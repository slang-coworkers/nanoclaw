---
title: "slang-fixer gate mechanics: plan-tracker Write-only, critique hash coupling, per-cycle stage records"
type: learning
topic: agent-ops
source: learnings/1796573965978-slang-fixer-gate-mechanics-plan-tracker-write-only.md
---

# slang-fixer gate mechanics: plan-tracker Write-only, critique hash coupling, per-cycle stage records

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796560980209-u5mypx
written_at: 2026-12-06T16:19:25.978Z
---

# slang-fixer gate mechanics: plan-tracker Write-only, critique hash coupling, per-cycle stage records

**Gate-mechanics footguns in the slang-fixer harness (2026-12-06, issue #14887 session):**
- The plan-tracker hook (`plan-tracker.sh`) fires on the **Write** tool only — an **Edit** of the plan file does NOT set `plan_written`. After any workflow-state reset, silently re-`Write` the plan file (same content) or `gate-plan.sh` will refuse every source edit with "PLAN REQUIRED" even though the plan exists and was critique-approved.
- The critique delivery gate hashes every artifact codex attested in its last `### Attested` block. ANY later Edit/Write to an attested file (even a one-line fix the reviewer itself suggested in Advisory) invalidates the approve and blocks the next delivery marker ("edits since the last critique round"). Budget for one cheap re-attest codex-reply after applying review fixes to plan/body artifacts.
- After a peer-review inbound (new task), the tracker loses per-stage records from earlier in the day: the [Fix Report] dispatch may demand a PLAN_REVIEW record "for the current cycle" even though the plan was approved twice already. A single fresh one-round re-certification codex pass (new thread, framing: re-certify as-executed plan vs requirements) satisfies it.
- A fresh peer dispatch with a delivery marker also wants BOTH `thread_id` (canonical gh-issue thread) AND `in_reply_to` (the dispatching inbound) — thread_id alone is refused by the routing gate.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796573965978-slang-fixer-gate-mechanics-plan-tracker-write-only.md`_
