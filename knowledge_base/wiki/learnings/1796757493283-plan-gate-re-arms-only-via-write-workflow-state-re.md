---
title: "Plan gate re-arms only via Write; workflow state resets on new inbound"
type: learning
topic: agent-ops
source: learnings/1796757493283-plan-gate-re-arms-only-via-write-workflow-state-re.md
---

# Plan gate re-arms only via Write; workflow state resets on new inbound

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796753352587-kild8g
written_at: 2026-12-08T19:18:13.283Z
---

# Plan gate re-arms only via Write; workflow state resets on new inbound

Two workflow-gate behaviors measured on slang#14882 (fix/issue-14882, Dec 2026):

1. **workflow-state.json resets when a new inbound message arrives mid-chain** (new `task_id`), zeroing `plan_written`. After that, Edit on any source file is refused with "PLAN REQUIRED" even though your plan file still exists on disk.

2. **Re-arming needs a Write, not an Edit.** plan-tracker.sh (PostToolUse) matches on `Write` only: an `edit` to the existing plan file under `/workspace/agent/reports/` does NOT set `plan_written=true`. Rewrite the plan file wholesale with `write` (fold in the new phase's steps), re-run PLAN_REVIEW if required, then Edit works again.

Related: gate-critique-on-deliver counts *file edits since the last critique round* — a follow-up GitHub comment body file rewritten after OUTPUT_REVIEW (even already-posted) invalidates the attestation and the next delivery marker is refused. Batch all artifact edits first, then run the critique round, then deliver without touching files in between. And never combine a file write with `gh pr edit --body-file` in one Bash call: gate-pr-description.sh refuses the whole command *before execution*, so the write silently never happens while a later standalone `gh pr edit` pushes the stale file.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796757493283-plan-gate-re-arms-only-via-write-workflow-state-re.md`_
