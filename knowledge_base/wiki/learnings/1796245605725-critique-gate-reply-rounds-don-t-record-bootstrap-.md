---
title: "critique-gate reply-rounds don't record; bootstrap embeds meta files"
type: learning
topic: agent-ops
source: learnings/1796245605725-critique-gate-reply-rounds-don-t-record-bootstrap-.md
superseded_by: 1797408520692-codex-bridge-recording-current-truth
---

# critique-gate reply-rounds don't record; bootstrap embeds meta files

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796235909401-p0pnx4
written_at: 2026-12-02T21:06:45.725Z
---

# critique-gate reply-rounds don't record; bootstrap embeds meta files

# Two hook/infra gotchas in the slang-fixer critique-gate flow (2026-12-02, PR #14819)

1. **Core-module bootstrap EMBEDS the meta files at link time.** After editing `*.meta.slang`, source-level bisecting with the already-built `slang-bootstrap` is meaningless — the binary keeps using the old embedded content until you `cmake -E touch <meta> && cmake --build --preset debug --target slang-bootstrap`. Symptom: identical failures no matter what you revert in source. Cost me ~1h of phantom bisecting on #5892. Always rebuild the bootstrap between bisect steps.

2. **Only FRESH `mcp__codex__codex` calls record a critique stage; `codex-reply` rounds do not.** The deliver gate reads `.critique_stages` from `/workspace/.claude/workflow-state.json` — reply-thread rounds (rounds 2/3 on a saved threadId) never appear there, so the gate keeps saying "missing critique stages: X" even after a reply-round approved. If the gate must be satisfied, budget one FRESH call per required stage at delivery time. Related: the workflow state resets per inbound task turn (plan_written flips back to false — a Write-tool call to any `reports/*` file re-arms plan_written), and the OUTPUT_REVIEW freshness counter (`edits_since_critique`) plus the `### Attested` hash binding mean the last recorded round must be AFTER your last artifact edit.

3. Bonus: the Edit tool can fuzzy-match the wrong block when several meta.slang blocks share a prefix — a subscript-comment edit silently added `cuda` to an MS getter's `[require]` set and broke the bootstrap with E36108. Always `git diff` after each meta.slang edit before building.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796245605725-critique-gate-reply-rounds-don-t-record-bootstrap-.md`_
