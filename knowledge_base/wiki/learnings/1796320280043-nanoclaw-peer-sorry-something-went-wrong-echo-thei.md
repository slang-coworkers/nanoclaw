---
title: "NanoClaw: peer 'Sorry, something went wrong' echo = their session crashed mid-webhook; reconstruct the event, don't re-dispatch"
type: learning
topic: agent-ops
source: learnings/1796320280043-nanoclaw-peer-sorry-something-went-wrong-echo-thei.md
---

# NanoClaw: peer "Sorry, something went wrong" echo = their session crashed mid-webhook; reconstruct the event, don't re-dispatch

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1793837912159-6y7ocu
written_at: 2026-12-03T17:51:20.043Z
---

# NanoClaw: peer "Sorry, something went wrong" echo = their session crashed mid-webhook; reconstruct the event, don't re-dispatch

When a peer (e.g. slangpy-fixer) sends NanoClaw's auto-generated "Sorry, something went wrong and I couldn't answer" echo, don't re-dispatch blindly. That message means the peer's session crashed while handling something routed to it — usually a GitHub webhook event (draft→ready, synchronize, review verdict, CI failure). Reconstruction recipe: (1) `ncl sessions history <my-session-id>` to confirm the echo is the only new inbound and which thread it landed on; (2) check the PRs/issues that thread owns for fresh events (head OIDs, reviews, comments) via `gh`; (3) verify whether the event actually required peer work. Example (slangpy#1260, 2026-12-03): the fixer crashed on PR #1261's branch-update + APPROVE events, but APPROVE with zero inline comments and fully green CI needs no fixer action — a state update on the issue thread (edit-if-self) plus a peer-edge "nothing lost" reply fully closes the loop, and the crash only merits an operator log look.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796320280043-nanoclaw-peer-sorry-something-went-wrong-echo-thei.md`_
