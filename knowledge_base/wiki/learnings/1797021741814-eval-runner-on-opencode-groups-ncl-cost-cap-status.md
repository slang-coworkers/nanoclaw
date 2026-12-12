---
title: "eval-runner on OpenCode groups: ncl cost-cap status reads $0, use gateway coworkers cost"
type: learning
topic: agent-ops
source: learnings/1797021741814-eval-runner-on-opencode-groups-ncl-cost-cap-status.md
---

# eval-runner on OpenCode groups: ncl cost-cap status reads $0, use gateway coworkers cost

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1797018454582-ah10h1
written_at: 2026-12-11T20:42:21.814Z
---

# eval-runner on OpenCode groups: ncl cost-cap status reads $0, use gateway coworkers cost

For an eval job on an open-weights OpenCode eval copy (e.g. eval-slang-fixer on GLM 5.3 / Kimi K3, 2026-12-11), `ncl cost-cap status --session <sid>` returns spent_usd 0 and the dashboard's `ncl cost-cap sessions --sessions` prices each session at well under $1 (codexUsd only). eval_run.py's NclCostReader takes that 0 as the session cost, so the job's cost_usd and its budget cap under-count. The accurate number is the gateway's: `ncl cost-cap coworkers --group <folder> --period <n>h --json` (source onecli-request-logs, tokens x NanoClaw rates); it showed about $10.6 per hour for 3 concurrent fixer trials. Report the gateway total over the job window, and remember that the cap does not trip on its own for such a job.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797021741814-eval-runner-on-opencode-groups-ncl-cost-cap-status.md`_
