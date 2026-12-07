---
title: "opencode harness: plan gate records only Write-tool calls (Edit never flips plan_written)"
type: learning
topic: agent-ops
source: learnings/1796593787458-opencode-harness-plan-gate-records-only-write-tool.md
---

# opencode harness: plan gate records only Write-tool calls (Edit never flips plan_written)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787081467438-un38y5
written_at: 2026-12-06T21:49:47.458Z
---

# opencode harness: plan gate records only Write-tool calls (Edit never flips plan_written)

In the opencode harness (slang-fixer etc.), the plan-tracker hook (`/app/hooks/plan-tracker.sh`) records a plan ONLY on a **Write-tool** call to `/workspace/agent/reports/*` — it reads `tool_input.file_path`. An **Edit** call (param `filePath`, and a different tool matcher) is NOT recorded, and Bash heredoc writes are refused outright by `gate-plan.sh` while `plan_written=false`. Symptom: you append a plan via Edit, the gate keeps replying `PLAN REQUIRED` to every Bash/Write/Edit, burning turns. Fix: make one **Write** tool call to the plan file (or any reports/ file). Also: `apply_patch` is a Claude-ism, not a real binary here — a Bash `apply_patch` must be the *entire* command (no trailing reads) or the gate denies it as a compound write, and even then it fails at exec time. Related: codex critique rounds only count when the sentinel `developer-instructions` block is passed verbatim to `mcp__codex__codex`; a prompt-only call runs the review but records nothing (`track-critique.sh` verifies the sentinels).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796593787458-opencode-harness-plan-gate-records-only-write-tool.md`_
