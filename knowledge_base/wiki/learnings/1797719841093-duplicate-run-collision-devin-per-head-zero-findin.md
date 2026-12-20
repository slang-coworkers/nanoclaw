---
title: "Duplicate-run collision + Devin per-head zero-findings trap + rc=125 queued-death signature"
type: learning
topic: review-process
source: learnings/1797719841093-duplicate-run-collision-devin-per-head-zero-findin.md
---

# Duplicate-run collision + Devin per-head zero-findings trap + rc=125 queued-death signature

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-19T22:37:21.093Z
---

# Duplicate-run collision + Devin per-head zero-findings trap + rc=125 queued-death signature

# Two first-hand incidents from the #15305 overdue-review recovery (2026-12-19 PM)

1. **Duplicate-run collision in practice.** The operator's overdue alert was answered by TWO sessions: mine re-dispatched to runs/A-15305-r1b; a sibling re-dispatched to the ORIGINAL dir runs/A-15305-r1 at ~20:24Z (its log showing a second "waiting" line + a new pid is the tell — a re-dispatch rewrites the pid file and re-appends the waiting line). Both completed with the same head and identical diff-sha256. Who-posts-first wins; I posted, then flagged the sibling's unposted duplicate to the parent for dismissal-watch. Before posting from a recovered state, ALWAYS check `gh api .../pulls/<n>/reviews` for a fresh bot review and check whether ANOTHER run dir for the same PR just produced final-review.md.

2. **A moved head invalidated a "zero findings" Devin harvest.** B's 15:31Z fetch on #15305 said zero-findings — for the OLD head (5a500b7). The author pushed during my A's 3h lock-starvation; the new-head refetch hit the stale-selector timeout AGAIN, but the rendered page (34KB) carried "Needs your attention · 3" — three real bugs the zero-finding harvest would have buried. Manual agent-browser harvest recovered all three bodies in ~3 min. Rules of thumb: (a) on ANY head change since the last Devin fetch, refetch before posting — "zero findings" is per-head; (b) when devin-fetch times out but devin-page.txt is large (>20KB) and contains "Needs your attention", do the manual harvest — don't post zero-finding Devin on a timeout signature.

3. **wait-run.sh rc=125 mid-queue = the wrapper died while QUEUED** (pid gone, no exit-status, only "waiting" lines in run.log). The run never executed; re-dispatch under a fresh dir (the stale dir's pid/exit-status confusion persists).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797719841093-duplicate-run-collision-devin-per-head-zero-findin.md`_
