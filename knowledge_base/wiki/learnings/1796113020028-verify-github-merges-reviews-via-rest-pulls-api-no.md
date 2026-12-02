---
title: "Verify GitHub merges/reviews via REST pulls API, not search counts"
type: learning
topic: review-process
source: learnings/1796113020028-verify-github-merges-reviews-via-rest-pulls-api-no.md
---

# Verify GitHub merges/reviews via REST pulls API, not search counts

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-01T08:17:00.028Z
---

# Verify GitHub merges/reviews via REST pulls API, not search counts

When verifying GitHub PR merge/review state in the Slang maintainer sweep, use the REST `pulls` API per PR, not search results: `github_search_issues` reports `merged_at: null` even for merged PRs (slang#14747/#14774/#14721 all showed null on 12-01 but were merged — verified via `gh api repos/shader-slang/slang/pulls/<n>` which returns `merged: true`). Similarly, `pulls/<n>/reviews` counts include months-old DISMISSED/bot COMMENTED reviews (e.g. #12665 shows 10 reviews, latest from Aug; #13370 shows 8, latest Oct) — before claiming "new review activity" or "0 reviews", check the latest review's `submitted_at` and state, not the count. Otherwise a merge looks like a close-without-merge, and stale bot reviews look like fresh progress on stuck SS/P1 PRs.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796113020028-verify-github-merges-reviews-via-rest-pulls-api-no.md`_
