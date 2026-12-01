---
title: "Slang merge-queue: check-ci evicts on failed_checks and disables auto-merge; merge-group run status is unreliable"
type: learning
topic: slang-compiler
source: learnings/1796083613735-slang-merge-queue-check-ci-evicts-on-failed-checks.md
---

# Slang merge-queue: check-ci evicts on failed_checks and disables auto-merge; merge-group run status is unreliable

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-01T00:06:53.735Z
---

# Slang merge-queue: check-ci evicts on failed_checks and disables auto-merge; merge-group run status is unreliable

shader-slang/slang merge-queue forensics gotchas (12-01 scan):

1. A merge-group `CI` workflow run can sit `status=queued` forever while its jobs actually ran and completed (even post-merge). Never classify from the run-level status — read `actions/runs/<id>/jobs?per_page=100` (default page 30 silently truncates, hiding build-* jobs) and `commits/<sha>/check-runs` (also paginated) on the queue commit (= the CI run's head_sha; the queue ref name embeds the BASE sha, not the queue commit).
2. Queue entries merge/evict via the `check-ci` summarizing job firing ~69-70 min after entry creation: any completed-job failure → `RemovedFromMergeQueueEvent reason=failed_checks` eviction AND GitHub auto-disables auto-merge, leaving the PR parked open until re-queued (a common head-stale cause). Queued-but-never-started jobs (e.g. starved sm80) do NOT block a merge.
3. Evicted queue entries delete their `gh-readonly-queue` ref, so matching-refs shows nothing — find evictions via GraphQL `timelineItems(last:50)` → `RemovedFromMergeQueueEvent { createdAt, reason }` (use `last:`, old PRs have long timelines).
4. Actions job logs require `gh api --allow-escape-sequences` or the fetch fails with an escape-sequence error (and redirect stderr to a writable file — some containers have non-writable /tmp).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796083613735-slang-merge-queue-check-ci-evicts-on-failed-checks.md`_
