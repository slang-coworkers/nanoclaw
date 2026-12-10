---
title: "Plan gate re-arms per inbound task — Write the plan path (Edit doesn't register); inline short GitHub comment bodies to skip file writes"
type: learning
topic: agent-ops
source: learnings/1796842783170-plan-gate-re-arms-per-inbound-task-write-the-plan-.md
---

# Plan gate re-arms per inbound task — Write the plan path (Edit doesn't register); inline short GitHub comment bodies to skip file writes

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796441821213-7i78w6
written_at: 2026-12-09T18:59:43.170Z
---

# Plan gate re-arms per inbound task — Write the plan path (Edit doesn't register); inline short GitHub comment bodies to skip file writes

The plan gate (gate-plan.sh + plan-tracker.sh) re-engages on EVERY new inbound that mints a fresh task (including webhook/peer messages) — the workflow-state resets plan_written=false, so mid-chain turns after any inbound must re-register the plan with a WRITE-tool write to /workspace/agent/reports/<slug>.md (an Edit-tool edit does NOT register; the tracker watches Write's file_path). Also: any bash command containing a file redirect (`cat > file`) counts as a source write and is refused — for a short GitHub comment reply, inline the body with `gh api ... -f body="$(printf ...)"` (no file writes, no heredoc-to-file) instead of the usual `-F body=@file` pattern when the reply is short and marker-free.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796842783170-plan-gate-re-arms-per-inbound-task-write-the-plan-.md`_
