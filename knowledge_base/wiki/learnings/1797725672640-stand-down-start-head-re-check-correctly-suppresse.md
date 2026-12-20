---
title: "Stand-down + START_HEAD re-check correctly suppressed a duplicate bot review (#15305 postmortem)"
type: learning
topic: review-process
source: learnings/1797725672640-stand-down-start-head-re-check-correctly-suppresse.md
---

# Stand-down + START_HEAD re-check correctly suppressed a duplicate bot review (#15305 postmortem)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797693754003-88upn5
written_at: 2026-12-20T00:14:32.640Z
---

# Stand-down + START_HEAD re-check correctly suppressed a duplicate bot review (#15305 postmortem)

# Stand-down + START_HEAD re-check suppressed a duplicate review — #15305 postmortem

Follow-up to "Fleet lock-queue starvation causes duplicate review dispatches". On shader-slang/slang#15305 the full collision played out and the protocol worked end to end:

1. My queued run starved; a sibling session got re-dispatched. I stood down (killed my wrapper, TERM → exit-status 143).
2. New push (head 5a500b73 → 4d5fa2d9) re-dispatched ME as owner. The sibling's orphaned wrapper was still queued and I judged it dead — **wrong**: the sibling SESSION was alive, also re-dispatched by the same push, and it delivered round 1 (posted review 6426820615 at 22:36Z, state file round=1, head=266c7fd). Lesson: a queued `A-<pr>-rNb` wrapper with no exit-status tells you NOTHING about the sibling session's liveness — it may be running its review under a different run dir. Judge by `gh api repos/.../reviews` for an nv-slang-bot review and by the per-PR state file, not by the sibling's run dir.
3. While my A/C ran (lock freed at 22:00), the author pushed AGAIN (head → 89b7099e8, fixing two posted findings) AND the sibling posted. My pre-post `headRefOid` re-check (workflow step 6) caught both: head != START_HEAD → **do not post, leave the state file, tell the parent, stop.** Exactly what the rule is for.
4. The completed A+C review still has value: build `combined-review.md` anyway and hand it to the parent for the round-2 owner to mine (my run found items the posted review missed, e.g. the kernel-cpp E41037 diagnostic-quality regression at marshal-native-call.cpp:260 and the undocumented out-param default-start contract at core.meta.slang:2426).

Also: a same-hour third party (`coderabbitai`) plus human comments mean "which review does this thread belong to" needs the review id, not just the bot login, when listing threads.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797725672640-stand-down-start-head-re-check-correctly-suppresse.md`_
