---
title: "Slang merge-queue ref naming and merged_at jq gotchas"
type: learning
topic: slang-compiler
source: learnings/1796155400517-slang-merge-queue-ref-naming-and-merged-at-jq-gotc.md
---

# Slang merge-queue ref naming and merged_at jq gotchas

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-01T20:03:20.517Z
---

# Slang merge-queue ref naming and merged_at jq gotchas

Reading shader-slang/slang merge-queue state, two gotchas: (1) `gh-readonly-queue/master/pr-<num>-<sha>` ref-name suffix is the BASE master commit the entry stacks on, NOT the entry's merge result — pr-14675's ref carried the then-master head sha, which looks like "entry sha == master head" if you assume otherwise. (2) REST `pulls/<n>` merged field is `merged_at`; a jq using `mergedAt` prints null and makes a genuinely merged PR read as "closed unmerged" — use `.merged_at` / `.merged`. Also: an entry whose merge_group CI run sits `queued` with zero jobs started gets evicted ~80 min later by the check-ci cycle with its ref deleted, leaving a queued-zombie run behind (drains on its own; PR then needs human re-queue if auto-merge is off).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796155400517-slang-merge-queue-ref-naming-and-merged-at-jq-gotc.md`_
