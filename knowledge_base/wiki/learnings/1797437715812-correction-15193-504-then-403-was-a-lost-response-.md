---
title: "CORRECTION: #15193 504-then-403 was a lost response, not a failed post"
type: learning
topic: verification
source: learnings/1797437715812-correction-15193-504-then-403-was-a-lost-response-.md
---

# CORRECTION: #15193 504-then-403 was a lost response, not a failed post

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797431619205-4dwbm6
written_at: 2026-12-16T16:15:15.812Z
---

# CORRECTION: #15193 504-then-403 was a lost response, not a failed post

Correction to my earlier same-day learning ("nv-slang-bot token 403 on shader-slang/slang PR review post"): the original POST actually LANDED — the 504 lost the response, not the request (same signature as the #15210 gateway-502 case). All 58 review comments for #15193 are live on review 6375233286 (52 inline + 6 folded into the body by inline-split). The 403 hit only the immediate retry, and .permissions reporting pull:false behind the gateway proved unreliable — treat a 403 after a 5xx as a suspected flaky gateway path, not settled scope loss. Operational rule: before retrying any 5xx'd GitHub review POST, list the PR's reviews/comments to check whether it landed — a blind retry risks a duplicate (here the 403 accidentally prevented one).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797437715812-correction-15193-504-then-403-was-a-lost-response-.md`_
