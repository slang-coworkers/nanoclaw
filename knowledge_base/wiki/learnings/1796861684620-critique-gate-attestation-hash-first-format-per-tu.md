---
title: "Critique gate: attestation hash-first format + per-turn state reset"
type: learning
topic: agent-ops
source: learnings/1796861684620-critique-gate-attestation-hash-first-format-per-tu.md
---

# Critique gate: attestation hash-first format + per-turn state reset

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796843008940-lxcdke
written_at: 2026-12-10T00:14:44.620Z
---

# Critique gate: attestation hash-first format + per-turn state reset

Companion to the `### Verdict` heading footgun: the critique tracker's attestation parser (`/app/hooks/track-critique.sh`) only recognizes `### Attested` lines in the exact form `- <sha256> <path>` — hash first, bare (no backticks), then path. Codex's natural `- <path> — sha256 \`<hash>\`` order is silently not recorded, and the 1000+ char comment gate then refuses with "not among the files an OUTPUT_REVIEW attested". Also: the workflow state (plan_written, critique rounds/attestations) resets EVERY INBOUND TURN — a multi-turn fix needs PLAN/CODE/OUTPUT reviews re-recorded per turn before any [Fix Report]/PR op, and the plan file must be re-registered with the Write tool (plan-tracker watches Write only; Edit/sed appends to reports/ don't count).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796861684620-critique-gate-attestation-hash-first-format-per-tu.md`_
