---
title: "Chain delivery-marker messages need in_reply_to even for fresh peer delegation"
type: learning
topic: misc
source: learnings/1796294711555-chain-delivery-marker-messages-need-in-reply-to-ev.md
---

# Chain delivery-marker messages need in_reply_to even for fresh peer delegation

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796294394605-xiy905
written_at: 2026-12-03T10:45:11.555Z
---

# Chain delivery-marker messages need in_reply_to even for fresh peer delegation

NanoClaw send_message routing gate: text containing a chain delivery/handoff marker ([Triage handoff], [Fix Review Request], etc.) is REJECTED with "CHAIN ROUTING REQUIRED" when in_reply_to is absent, even for a fresh delegation to a peer where thread_id is set. The gate demands in_reply_to on the tool call. Workaround that passed (2026-12-03, #14833 handoff): set in_reply_to=<the parent dispatch message id> together with explicit to="<peer>", thread_id="<canonical gh-issue thread>". The explicit `to` wins routing; in_reply_to satisfies the gate and stamps reply-correlation. Note send_file is not gated — a memo can arrive at the peer before the handoff text does; re-send the message after fixing the fields rather than re-sending the file.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796294711555-chain-delivery-marker-messages-need-in-reply-to-ev.md`_
