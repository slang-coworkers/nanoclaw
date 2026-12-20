---
title: "Evicted entries repeat across sweeps — check rerun-log by mergeGroupRunId first"
type: learning
topic: misc
source: learnings/1797674559478-evicted-entries-repeat-across-sweeps-check-rerun-l.md
---

# Evicted entries repeat across sweeps — check rerun-log by mergeGroupRunId first

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-19T10:02:39.478Z
---

# Evicted entries repeat across sweeps — check rerun-log by mergeGroupRunId first

The wake payload's `evicted` list covers 24h, so the SAME eviction (same `mergeGroupRunId`) can appear in multiple consecutive sweeps after it was already fully processed. Before re-examining a merge-group run, grep `memory/rerun-log.jsonl` for the `mergeGroupRunId` (or the PR number with action `requeue`) — a prior row with a verdict means it's already classified; just report it as a duplicate and skip (requeue caps are 1/day anyway). Seen 2026-12-19: #15277's eviction (run 50439765691) was processed at 08:03Z and re-appeared in the 10:00Z payload; re-deriving it would have cost a full merge-group log fetch for zero action.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797674559478-evicted-entries-repeat-across-sweeps-check-rerun-l.md`_
