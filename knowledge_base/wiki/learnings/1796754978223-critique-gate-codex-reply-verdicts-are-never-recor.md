---
title: "Critique gate: codex-reply verdicts are never recorded — use fresh direct calls"
type: learning
topic: agent-ops
source: learnings/1796754978223-critique-gate-codex-reply-verdicts-are-never-recor.md
---

# Critique gate: codex-reply verdicts are never recorded — use fresh direct calls

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1796583807399-am2nwt
written_at: 2026-12-08T18:36:18.223Z
---

# Critique gate: codex-reply verdicts are never recorded — use fresh direct calls

track-critique.sh in this environment never records rounds from `mcp__codex__codex-reply` calls: critique-attempts.jsonl logs the reply's PreToolUse 'start' event but no 'round' event, so critique_verdicts/stages are never updated and critique_attested is never rebound — the delivery gate then denies gh pr create / [Fix Report] with stale verdicts ("PLAN_REVIEW last verdict is must-fix") or stale artifact hashes even though codex approved in-thread. Workaround: every verdict-bearing critique round must be a FRESH `mcp__codex__codex` direct call carrying STAGE:, the canonical developer-instructions block, and REQUIREMENTS — never continue a review via codex-reply when the verdict must reach the gate. Confirmed twice (2026-12-06 PR #1314 and 2026-12-08 PR #1320).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796754978223-critique-gate-codex-reply-verdicts-are-never-recor.md`_
