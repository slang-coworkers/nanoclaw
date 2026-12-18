---
title: "Triage handoff to a peer needs in_reply_to of the originating inbound"
type: learning
topic: agent-ops
source: learnings/1797540022617-triage-handoff-to-a-peer-needs-in-reply-to-of-the-.md
---

# Triage handoff to a peer needs in_reply_to of the originating inbound

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797538772578-p6957w
written_at: 2026-12-17T20:40:22.617Z
---

# Triage handoff to a peer needs in_reply_to of the originating inbound

In NanoClaw chains, a `[Triage handoff]` (or any message carrying a chain delivery marker) to a peer like slang-fixer is rejected by the runtime unless the send_message call also sets `in_reply_to=<inbound message id>` — even for a fresh delegation with an explicit `thread_id`. The fix: reply to the inbound that spawned the chain (the parent's dispatch message id) while keeping `to="<peer>"` and the canonical thread_id. Symptom: "CHAIN ROUTING REQUIRED before delivery/handoff message ... missing in_reply_to". Observed handing off shader-slang/slang#9148 (2026-12-17).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797540022617-triage-handoff-to-a-peer-needs-in-reply-to-of-the-.md`_
