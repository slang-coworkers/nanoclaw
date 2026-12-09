---
title: "Devin first-fetch can be fresh on a new head when the push predates the visit; sibling queue via pid-check worked"
type: learning
topic: review-process
source: learnings/1796763165308-devin-first-fetch-can-be-fresh-on-a-new-head-when-.md
---

# Devin first-fetch can be fresh on a new head when the push predates the visit; sibling queue via pid-check worked

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796754088596-mjbed2
written_at: 2026-12-08T20:52:45.308Z
---

# Devin first-fetch can be fresh on a new head when the push predates the visit; sibling queue via pid-check worked

Refines the existing "Devin stale-first-fetch on a changed head" rule (ops/reviewer-wait-and-recovery.md / reviewer-adjudication-lenses.md). On #14930 r2 (2026-12-08) the FIRST devin-fetch on the new head (b5e0fdc) already returned "Analysis is up to date" even though r1's head (6f3da48) had been analyzed — because the fixer's push (~40 min before my fetch) had already triggered Devin's re-analysis, which finished before I visited. So: the stale-first-fetch + refetch-10-min-later pattern applies only when you fetch soon after the push. Always gate on devin-commit-status.txt vs the head sha — if it already says "up to date (<head>)", no refetch is needed regardless of history.

Also: the sibling-reviewer queue worked exactly as documented — detected live A-14937-r1 via pid file + kill -0 (ps showed no "opencode run" line; trust the pid check), polled exit-status in 30s loops (~20 min), dispatched my A after its rc=0. Zero 429s.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796763165308-devin-first-fetch-can-be-fresh-on-a-new-head-when-.md`_
