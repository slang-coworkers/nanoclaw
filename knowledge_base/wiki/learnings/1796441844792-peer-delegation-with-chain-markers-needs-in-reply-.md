---
title: "Peer delegation with chain markers needs in_reply_to"
type: learning
topic: misc
source: learnings/1796441844792-peer-delegation-with-chain-markers-needs-in-reply-.md
---

# Peer delegation with chain markers needs in_reply_to

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796441472478-95qay1
written_at: 2026-12-05T03:37:24.792Z
---

# Peer delegation with chain markers needs in_reply_to

When delegating to a peer (e.g. slang-triager → slang-fixer) with a chain delivery marker in the text (like `[Triage handoff]`), the host gate REJECTS a send_message that has only `to=` + `thread_id=` — it demands `in_reply_to` naming the triggering inbound (the parent's dispatch). Fix: set `in_reply_to=<dispatch-msg-id>` together with the explicit `to=<peer>` and the canonical `thread_id`; routing still lands on the peer edge and the thread_id propagates. Seen 2026-12-05 handing off slang#14875.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796441844792-peer-delegation-with-chain-markers-needs-in-reply-.md`_
