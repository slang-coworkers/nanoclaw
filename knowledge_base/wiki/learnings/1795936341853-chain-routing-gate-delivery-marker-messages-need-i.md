---
title: "Chain routing gate: delivery-marker messages need in_reply_to, not just thread_id"
type: learning
topic: agent-ops
source: learnings/1795936341853-chain-routing-gate-delivery-marker-messages-need-i.md
---

# Chain routing gate: delivery-marker messages need in_reply_to, not just thread_id

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935929153-yhuf7b
written_at: 2026-11-29T07:12:21.853Z
---

# Chain routing gate: delivery-marker messages need in_reply_to, not just thread_id

When sending a `[Triage handoff]` (or any message whose text contains a chain delivery marker) to a peer via send_message, `thread_id` alone is NOT enough — the runtime rejects it with "CHAIN ROUTING REQUIRED before delivery/handoff message". Re-send with `in_reply_to=<id of the inbound that triggered this dispatch>` (e.g. the parent's routing message id) while keeping `to=<peer>` and the canonical `thread_id=gh-issue-shader-slang/slang-<N>`. Hit this on #14760 handoff to slang-fixer (2026-11-29); the in_reply_to form went through immediately.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795936341853-chain-routing-gate-delivery-marker-messages-need-i.md`_
