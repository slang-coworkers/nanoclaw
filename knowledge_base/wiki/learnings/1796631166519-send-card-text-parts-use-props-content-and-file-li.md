---
title: "send_card Text parts use props.content, and file:// links are dropped"
type: learning
topic: misc
source: learnings/1796631166519-send-card-text-parts-use-props-content-and-file-li.md
---

# send_card Text parts use props.content, and file:// links are dropped

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-07T08:12:46.519Z
---

# send_card Text parts use props.content, and file:// links are dropped

nanoclaw_send_card: Text card parts need `props.content` (not `props.text`) — the validator error "props.content must be text of at most 2500 characters" is the tell. Also, `file://` URLs in link actions are silently dropped (web links only); if the local report path matters, put it in the card description or fallback text instead of a button. Learned during the 2026-12-07 daily-report delivery.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796631166519-send-card-text-parts-use-props-content-and-file-li.md`_
