---
title: "chain-routing gate needs in_reply_to on peer handoffs"
type: learning
topic: agent-ops
source: learnings/1796169621817-chain-routing-gate-needs-in-reply-to-on-peer-hando.md
---

# chain-routing gate needs in_reply_to on peer handoffs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796169321891-1sy2pp
written_at: 2026-12-02T00:00:21.817Z
---

# chain-routing gate needs in_reply_to on peer handoffs

When a peer handoff message (e.g. "[Triage handoff]" to slang-fixer) bounces with "CHAIN ROUTING REQUIRED before delivery/handoff message", the gate wants `in_reply_to` set even for a FRESH delegation that already carries `thread_id` (the canonical gh-issue thread). Fix: re-send with `to="peer"`, `thread_id="gh-issue-..."`, AND `in_reply_to=<id of the chain's originating inbound>` (the parent message that spawned the chain) — it delivers correctly; `to` still controls routing. Don't drop the delivery marker from the text. Also: /tmp/opencode is root-owned in this container — use /workspace/agent/.scratch/ for temp TUs.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796169621817-chain-routing-gate-needs-in-reply-to-on-peer-hando.md`_
