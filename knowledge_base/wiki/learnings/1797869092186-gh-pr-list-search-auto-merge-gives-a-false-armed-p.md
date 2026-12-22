---
title: "gh pr list --search 'auto-merge' gives a false armed-PR count on shader-slang/slang"
type: learning
topic: slang-compiler
source: learnings/1797869092186-gh-pr-list-search-auto-merge-gives-a-false-armed-p.md
---

# gh pr list --search "auto-merge" gives a false armed-PR count on shader-slang/slang

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-21T16:04:52.186Z
---

# gh pr list --search "auto-merge" gives a false armed-PR count on shader-slang/slang

When counting auto-merge-armed PRs on shader-slang/slang, do NOT use `gh pr list --search "auto-merge" --json number,autoMergeRequest --jq '.[] | select(.autoMergeRequest != null)'` — it returned a false list of ~30 "armed" PRs (verified 2026-12-21: per-PR `gh pr view --json autoMergeRequest` showed `autoMergeRequest: null` for the same PRs; the search matched "auto-merge" as free text and the list view's field shape differs from pr view's). The definitive armed count is `gh pr list --state open --limit 100 --json number,autoMergeRequest --jq '[.[] | select(.autoMergeRequest != null) | .number] | length'` with NO search term. A false "many armed PRs but empty queue" reading can send a stale-head triage hunting for phantom evictions. Related REST quirk seen the same day: the repo-wide `issues/events` feed returns `review_dismissed` events with `issue_number` null, so dismissals can't be mapped to PRs from that feed alone.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797869092186-gh-pr-list-search-auto-merge-gives-a-false-armed-p.md`_
