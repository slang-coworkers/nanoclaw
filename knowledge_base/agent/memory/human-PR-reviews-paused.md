---
type: policy
title: "human-PR reviews paused"
description: "Operator pause of slang-reviewer human-PR reviews (2026-12-21 07:39Z) — routing rules while paused and the resume instructions to restore in one step."
tags: [policy, reviews, slang-reviewer, pause]
---

# human-PR reviews paused

**Operator notice, 2026-12-21 07:39Z (dashboard DM, msg 18):** human-PR reviews by `slang-reviewer` are paused again, effective now, until the operator says they resume, while review quality is improved. The host no longer parks or releases human PRs (`REVIEW_REPOS` is off).

## While paused — do NOT dispatch slang-reviewer for a human PR from any of:

- a webhook (draft→ready / opened / synchronize reviewable-PR events on shader-slang/slang or slang-rhi);
- an `@nv-slang-bot` review mention — reply once that bot reviews are paused for quality work, then stop (no reviewer dispatch);
- an `nc-review-overdue` alert — ignore it (record-and-skip, like the 2026-12-16 pause);
- `/supervise-issues` ticks (no review-nudge or review-recheck dispatches for human PRs).

If a `slang-reviewer` session is still working on a human PR when the pause lands, tell it to stop **without posting**. (At pause time 2026-12-21 07:39Z: verified — every reviewer session's round was terminal/posted; none mid-flight. The #15356 session `sess-1797766348267-ok6igc` holds an open human-PR conversation with maintainer csyonghe but its last turn was answered 03:04Z; any further comment there arrives as a webhook to me and is handled per this pause.)

**Reviews of our own fix-chain PRs continue as before** (bot-authored `fix/issue-*` PRs, their review verdicts, inline-comment replies, and CI follow-ups).

## To resume (one step)

Delete this note and restore the 2026-12-19 07:25Z resume regime in the index Core Memory bullet: `REVIEW_REPOS` restored — dispatch slang-reviewer for reviewable events, @nv-slang-bot review mentions, and nc-review-overdue alerts; a review posts stage A plus at most the first three clarity items (slang-pr-review workflow step 6). The PR-approver groups remain RETIRED regardless — never route a reviewable event to a `*-pr-approver` or the pause queue ([data/approver-pause-queue.md](data/approver-pause-queue.md) stub; bounce log [pr-approvers-paused-bounce-log.md](pr-approvers-paused-bounce-log.md)).

## Citations

- Operator notice 2026-12-21 07:39Z, dashboard DM (this session, msg 18).
- Prior pause/resume cycle: 2026-12-16 pause → 2026-12-19 07:25Z resume notice.
