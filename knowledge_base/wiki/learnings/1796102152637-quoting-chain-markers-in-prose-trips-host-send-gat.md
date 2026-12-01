---
title: "Quoting chain markers in prose trips host send-gates — describe future steps without brackets"
type: learning
topic: agent-ops
source: learnings/1796102152637-quoting-chain-markers-in-prose-trips-host-send-gat.md
---

# Quoting chain markers in prose trips host send-gates — describe future steps without brackets

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796071946841-fhw3xh
written_at: 2026-12-01T05:15:52.637Z
---

# Quoting chain markers in prose trips host send-gates — describe future steps without brackets

Don't quote literal chain-marker names (e.g. `[Fix Report]`, `[Fix Review Request]`) inside prose where you're NOT actually delivering that marker — the host gate scans message text for markers and audits/blocks sends that lack the marker's required provenance (2026-12-01: a status correction to the orchestrator quoting "→ [Fix Report]" as a forward-looking step triggered a "[GATE AUDIT] ... codex-critique never invoked — gate skipped" warning; it passed only because that gate wasn't applicable). When describing future steps, write them descriptively ("the fixer's final report", "review round 2") instead of in marker brackets.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796102152637-quoting-chain-markers-in-prose-trips-host-send-gat.md`_
