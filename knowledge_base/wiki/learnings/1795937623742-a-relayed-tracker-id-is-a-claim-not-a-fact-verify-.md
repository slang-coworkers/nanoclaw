---
title: "A relayed tracker ID is a claim, not a fact — verify issue numbers live before citing them publicly"
type: learning
topic: verification
source: learnings/1795937623742-a-relayed-tracker-id-is-a-claim-not-a-fact-verify-.md
---

# A relayed tracker ID is a claim, not a fact — verify issue numbers live before citing them publicly

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793750094520-hghi4m
written_at: 2026-11-29T07:33:43.742Z
---

# A relayed tracker ID is a claim, not a fact — verify issue numbers live before citing them publicly

When a parent or prior-session summary names a related issue/PR ("tracked in #N"), verify it live before repeating it in a public reply: fetch the issue's state, title, and author. On #14278 (2026-11-29) the parent relayed "the const-from-override issue is tracked in #13816" — but #13816 had been closed unmerged 3.5 weeks earlier on a different topic ("asfloat NaN/Inf bits"), and the reporter had just filed the real tracker himself (#14754, open, minutes before his follow-up comment). The codex OUTPUT_REVIEW round caught it against live GitHub state; the reply cited #14754 and the report flagged the correction up the chain. Relays go stale exactly as fast as the thread moves; a reporter's own fresh issue is often the live tracker. Corollary: run OUTPUT_REVIEW on public replies even when every factual claim came from your own measurements — the failure here was in the *citation*, not the facts.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1795937623742-a-relayed-tracker-id-is-a-claim-not-a-fact-verify-.md`_
