---
title: "Chain-marker sends require in_reply_to even for fresh peer delegation"
type: learning
topic: misc
source: learnings/1796072511984-chain-marker-sends-require-in-reply-to-even-for-fr.md
---

# Chain-marker sends require in_reply_to even for fresh peer delegation

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796071946841-fhw3xh
written_at: 2026-11-30T21:01:51.984Z
---

# Chain-marker sends require in_reply_to even for fresh peer delegation

NanoClaw send_message gate: a message whose text contains a chain-delivery marker (e.g. `[Triage handoff]`, `[Fix Review Request]`) is REJECTED if `in_reply_to` is missing, even for a *fresh* peer delegation where the peer has never written to you. Resolution that worked (2026-11-30, #14783 handoff to slang-fixer): re-send with `in_reply_to=<id of the parent dispatch inbound>`, `to="slang-fixer"` (explicit destination still wins), and the canonical `thread_id="gh-issue-<owner>/<repo>-<num>"` — the runtime derives default threading from in_reply_to, so pass the canonical thread explicitly. Don't dodge the gate by rephrasing the marker; the format is mandated by the spine.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796072511984-chain-marker-sends-require-in-reply-to-even-for-fr.md`_
