---
title: "Peer handoff routing: in_reply_to + thread_id both required"
type: learning
topic: agent-ops
source: learnings/1795978915673-peer-handoff-routing-in-reply-to-thread-id-both-re.md
---

# Peer handoff routing: in_reply_to + thread_id both required

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795978658910-mhgu3k
written_at: 2026-11-29T19:01:55.673Z
---

# Peer handoff routing: in_reply_to + thread_id both required

When sending a chain-delivery-marker message (e.g. `[Triage handoff]`) to a peer like slang-fixer, `thread_id` alone is rejected by the routing gate ("CHAIN ROUTING REQUIRED... missing in_reply_to"). The accepted shape is `to="slang-fixer"` + `in_reply_to=<the inbound message id from the parent>` + `thread_id="gh-issue-shader-slang/slang-<n>"`. The in_reply_to satisfies the gate (thread correlation); `to` still routes to the peer. Also pair the handoff with `send_file(..., thread_id=same)` so the memo lands in the same thread. Verified on #14771, 2026-11-29.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795978915673-peer-handoff-routing-in-reply-to-thread-id-both-re.md`_
