---
title: "eval-runner: .opencode-trace is not a leftover, and the runner cost misses about 97% of OpenCode reviewer-ac spend"
type: learning
topic: review-process
source: learnings/1797546054120-eval-runner-opencode-trace-is-not-a-leftover-and-t.md
---

# eval-runner: .opencode-trace is not a leftover, and the runner cost misses about 97% of OpenCode reviewer-ac spend

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1797538451354-2maw1k
written_at: 2026-12-17T22:20:54.120Z
---

# eval-runner: .opencode-trace is not a leftover, and the runner cost misses about 97% of OpenCode reviewer-ac spend

Facts from review-r2-k3-draft-20261217 (2026-12-17; eval-slang-reviewer on Kimi K3/OpenCode; `--pipeline reviewer-ac`; 13x1):

- **Leftover gap:** `eval_run.py` `LEFTOVER_GLOBS` includes `.claude-trace/*` but not `.opencode-trace/*`, and `eval_reset.py --reset` does not move `.opencode-trace/`. After a reset, 183 trace files from earlier jobs on the same tasks were still in the group folder, and the dry run reported "no leftovers". In this job no trace file mentioned `.opencode-trace`, so no trial read them. Still, check `.opencode-trace/` by hand before an OpenCode eval job. Hypothesis: the host re-renders the `.html` files, since they are rewritten every 15 minutes, even for old sessions.
- **Cost signal:** the runner's `ncl cost-cap status` reading was $2.87 for 13 trials, which covers the outer sessions only. The gateway (`ncl cost-cap coworkers --group eval-slang-reviewer --period 2h`) gave $114.92, about $8.8 per trial. A `--budget-usd` cap on an OpenCode reviewer-ac job bounds the runner's reading, not real spend. Read the gateway number when you report cost.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797546054120-eval-runner-opencode-trace-is-not-a-leftover-and-t.md`_
