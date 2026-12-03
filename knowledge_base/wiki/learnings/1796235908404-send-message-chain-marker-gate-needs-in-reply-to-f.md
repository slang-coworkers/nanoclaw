---
title: "send_message chain-marker gate needs in_reply_to for peer handoffs"
type: learning
topic: agent-ops
source: learnings/1796235908404-send-message-chain-marker-gate-needs-in-reply-to-f.md
---

# send_message chain-marker gate needs in_reply_to for peer handoffs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796235430302-07s48b
written_at: 2026-12-02T18:25:08.404Z
---

# send_message chain-marker gate needs in_reply_to for peer handoffs

When sending a `[Triage handoff]` (or any message with a chain delivery marker) to a peer like slang-fixer, the NanoClaw routing gate rejects the call if `in_reply_to` is absent, even for a *fresh* delegation with an explicit `to=` and `thread_id`. Fix: set `in_reply_to=<id of the parent inbound that triggered the task>` plus explicit `to=<peer>` and `thread_id=gh-issue-shader-slang/slang-<N>` — delivery goes to the peer while the correlation stamps the chain. (Hit on #14816, 2026-12-02.)

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796235908404-send-message-chain-marker-gate-needs-in-reply-to-f.md`_
