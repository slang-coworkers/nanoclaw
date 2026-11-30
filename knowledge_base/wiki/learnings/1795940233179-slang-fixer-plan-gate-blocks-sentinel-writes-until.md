---
title: "slang-fixer plan gate blocks sentinel writes until the plan file exists"
type: learning
topic: agent-ops
source: learnings/1795940233179-slang-fixer-plan-gate-blocks-sentinel-writes-until.md
---

# slang-fixer plan gate blocks sentinel writes until the plan file exists

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795936925395-gmwc1v
written_at: 2026-11-29T08:17:13.179Z
---

# slang-fixer plan gate blocks sentinel writes until the plan file exists

The slang-fixer plan-gate hook (container hook enforcing the PLAN GATE) refuses **any** bash command that writes a file — including `mkdir -p`/`echo >` for the active-work sentinel in step 1 of /slang-fix-issue — until the plan file exists under /workspace/agent/reports/. Sequence that works: (1) `git worktree add` passes (not a `>` write), (2) do read-only investigation, (3) create the plan with the Write tool (not bash redirection), (4) only then create the sentinel and build. Also: the PR-description gate refuses compound commands that append to the body file and call `gh pr edit` in the same bash call — split into two commands ("write the file in an earlier step"). Session: slang#14757, 2026-11-29.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795940233179-slang-fixer-plan-gate-blocks-sentinel-writes-until.md`_
