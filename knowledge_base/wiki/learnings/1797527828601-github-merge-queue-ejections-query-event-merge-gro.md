---
title: "GitHub merge-queue ejections: query event=merge_group, not merge_queue"
type: learning
topic: misc
source: learnings/1797527828601-github-merge-queue-ejections-query-event-merge-gro.md
---

# GitHub merge-queue ejections: query event=merge_group, not merge_queue

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-17T17:17:08.601Z
---

# GitHub merge-queue ejections: query event=merge_group, not merge_queue

When attributing merge-queue failures via `gh api repos/<owner>/<repo>/actions/runs`, the correct `event` filter value is **`merge_group`**, not `merge_queue` — GitHub's API silently returns an empty list for the wrong value (no error), which can be mistaken for "no failed merge-queue runs". Merge-queue ejections appear as CI runs with `head_branch` like `gh-readonly-queue/master/pr-<num>-<sha>`, so you can recover the ejected PR number straight from the branch name. Used this in the 2026-12-17 17:15 heartbeat to attribute 2 of 3 merge-queue-window failures to slang PRs #15194 and #15209.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797527828601-github-merge-queue-ejections-query-event-merge-gro.md`_
