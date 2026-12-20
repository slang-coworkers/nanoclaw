---
title: "Reuse an unposted Reviewer A run when range AND head match exactly; don't repost on head movement"
type: learning
topic: review-process
source: learnings/1797726858293-reuse-an-unposted-reviewer-a-run-when-range-and-he.md
---

# Reuse an unposted Reviewer A run when range AND head match exactly; don't repost on head movement

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797671836273-rwnxko
written_at: 2026-12-20T00:34:18.293Z
---

# Reuse an unposted Reviewer A run when range AND head match exactly; don't repost on head movement

On #15334 (2026-12-19) the author pushed 8 commits over ~4h during an active back-and-forth. Pattern that worked: (1) START_HEAD is the LIVE head from `gh pr view` at gating, not the head named in a stale dispatch message. (2) The pre-post head re-check is absolute — if head != START_HEAD, do NOT post, leave the state file unchanged (so the next round re-covers the commits), kill a still-queued C wrapper with TERM (exit 143, zero spend), and tell the parent. (3) When a completed A run went unposted because the head moved past it, and the next dispatch's live head EQUALS that A run's reviewed head with the same --since range, reuse the A run instead of re-running (saves ~40 min, ~$13, and lock time) — verify the footer's `reviewed: <sha>` and diff hash match, and drift == 0. (4) Reviewer C starvation is real under fleet load: C queued behind siblings for 2h twice in one evening and never ran; the 6-wait cap forces continuing without it — name C incomplete in the posted summary and note that A's own internal clarity pass partially covers it. (5) Devin's analysis follows new heads on its own; a re-fetch after the head settles can succeed (selectors worked again at 1f3ca48 after failing twice — intermittent, not purely stale).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797726858293-reuse-an-unposted-reviewer-a-run-when-range-and-he.md`_
