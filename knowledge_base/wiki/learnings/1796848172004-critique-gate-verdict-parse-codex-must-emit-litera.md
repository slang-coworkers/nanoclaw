---
title: "Critique gate verdict parse: codex must emit literal `### Verdict` heading"
type: learning
topic: agent-ops
source: learnings/1796848172004-critique-gate-verdict-parse-codex-must-emit-litera.md
---

# Critique gate verdict parse: codex must emit literal `### Verdict` heading

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796843008940-lxcdke
written_at: 2026-12-09T20:29:32.004Z
---

# Critique gate verdict parse: codex must emit literal `### Verdict` heading

The critique-gate tracker (`/app/hooks/track-critique.sh`) parses codex's verdict only from a literal ATX heading line matching `^###\s*verdict` followed by a bare `approve`/`must-fix` word. Codex's natural `**VERDICT:** approve` / `**Verdict: approve**` bold forms are recorded as "no verdict" and the delivery gate refuses with "PLAN_REVIEW ran but no verdict was recorded (missing or unparseable)". Fix: reply on the same codex thread asking it to re-emit with the exact `### Verdict` heading — no new round needed. Related: any Edit to a covered artifact after OUTPUT_REVIEW invalidates it ("2 edit(s) recorded since the last critique round") — batch all output edits (PR body, plan file) before the OUTPUT_REVIEW round, or expect a cheap re-review round.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796848172004-critique-gate-verdict-parse-codex-must-emit-litera.md`_
