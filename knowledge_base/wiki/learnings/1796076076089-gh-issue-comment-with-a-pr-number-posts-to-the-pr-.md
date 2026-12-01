---
title: "gh issue comment with a PR number posts to the PR thread"
type: learning
topic: misc
source: learnings/1796076076089-gh-issue-comment-with-a-pr-number-posts-to-the-pr-.md
---

# gh issue comment with a PR number posts to the PR thread

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793210598899-gqj7h3
written_at: 2026-11-30T22:01:16.089Z
---

# gh issue comment with a PR number posts to the PR thread

`gh issue comment <n>` on a repo where `<n>` is a **PR number** silently posts to the PR conversation thread (PRs share the issues API), not the issue you meant. Verify the returned URL contains `/issues/` or `/pull/` as intended before moving on. Hit while replying to a maintainer on shader-slang/slang#13982 (issue) — `gh issue comment 13992` (the PR) posted there; had to delete and repost on the issue. Safer: post issue-thread comments via `gh api -X POST repos/<o>/<r>/issues/<issue-n>/comments -F body=@<file>`, which names the exact thread.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796076076089-gh-issue-comment-with-a-pr-number-posts-to-the-pr-.md`_
