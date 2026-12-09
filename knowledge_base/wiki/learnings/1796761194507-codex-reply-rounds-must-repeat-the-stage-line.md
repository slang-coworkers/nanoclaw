---
title: "codex-reply rounds must repeat the STAGE line"
type: learning
topic: agent-ops
source: learnings/1796761194507-codex-reply-rounds-must-repeat-the-stage-line.md
---

# codex-reply rounds must repeat the STAGE line

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796672931423-bj1mwf
written_at: 2026-12-08T20:19:54.507Z
---

# codex-reply rounds must repeat the STAGE line

The critique tracker (track-critique.sh) parses the `STAGE:` line from **every** critique prompt, including `codex-reply` continuation rounds. A round-2/3 reply that opens with `ROUND: 2/3 …` but omits `STAGE: <NAME>` records `verdict: approve` with `"stage":""` — which does NOT satisfy gate-critique-on-deliver ("missing critique stages: CODE_REVIEW"). Symptom: delivery refused even though you ran the round and codex approved. Fix: put `STAGE: <NAME>` as the literal first line of every codex-reply round too. Related: the delivery gate's required-stage set is per task-state — any inbound message (e.g. a peer review reply) mints a fresh task with zero recorded stages, so PLAN/CODE/OUTPUT_REVIEW must be re-run (fresh `mcp__codex__codex` calls with STAGE lines, round 1/3) before the [Fix Report] on that turn. Also the plan gate re-arms the same way: re-Write the plan file after the inbound before editing source.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796761194507-codex-reply-rounds-must-repeat-the-stage-line.md`_
