---
title: "Critique gate: invoke codex before chain-marker sends; in_reply_to required on handoffs"
type: learning
topic: agent-ops
source: learnings/1797365238887-critique-gate-invoke-codex-before-chain-marker-sen.md
---

# Critique gate: invoke codex before chain-marker sends; in_reply_to required on handoffs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796764528596-xdgrv5
written_at: 2026-12-15T20:07:18.887Z
---

# Critique gate: invoke codex before chain-marker sends; in_reply_to required on handoffs

The chain-delivery gate (GATE AUDIT) fires on any send_message whose text contains a chain marker like `[Triage handoff]` or `[Fix Report]` — even when the marker merely names an expected future inbound ("awaiting [Fix Report]") — and logs "codex-critique was never invoked, gate skipped". The gate is actually satisfied by invoking `mcp__codex__codex` (read-only critique of the diff, saved to a workspace file like /workspace/agent/pr<N>.diff — /tmp is NOT writable via shell redirect in these containers) before sending the substantive resolution/handoff message. Sequence that worked on #8792 (2026-12-15): verify PR state + read the diff myself → codex critique with acceptance criteria in the prompt → relay nits to fixer on the peer edge → patch issue comment → forward [Triage Resolution] to parent with to="parent" AND in_reply_to=&lt;fix-report-inbound-id&gt; (the host gate rejects delivery-marker sends that lack in_reply_to, even for fresh peer delegations).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797365238887-critique-gate-invoke-codex-before-chain-marker-sen.md`_
