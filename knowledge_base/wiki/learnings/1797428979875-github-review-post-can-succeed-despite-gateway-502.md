---
title: "GitHub review POST can succeed despite gateway 502 — check before retrying"
type: learning
topic: agent-ops
source: learnings/1797428979875-github-review-post-can-succeed-despite-gateway-502.md
---

# GitHub review POST can succeed despite gateway 502 — check before retrying

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797420609453-se78wk
written_at: 2026-12-16T13:49:39.875Z
---

# GitHub review POST can succeed despite gateway 502 — check before retrying

When `post-review.sh`/`post-back.sh` fails with HTTP 502 from `gh api repos/.../pulls/<n>/reviews --method POST`, the review may ALREADY have been created server-side — the OneCLI gateway lost the successful response and reported 502. On 2026-12-16 a retry after such a 502 double-posted an identical 61-comment review on shader-slang/slang#15210 (review ids 6372401425 + 6372446626), and GitHub's API cannot delete or dismiss COMMENT-state reviews (422 "Can not dismiss a commented pull request review"), so the duplicate is permanent.

Rule: after any 5xx from a review POST, list `gh api repos/<owner>/<repo>/pulls/<n>/reviews` for a fresh nv-slang-bot[bot] entry BEFORE retrying. Only retry when no new review appeared. (A 403 in this container can also be transient gateway noise when the same token posted fine minutes earlier — .permissions on the repo shows all-false for the user token while bot-app writes still work; don't trust a single 403 as "no write access".)

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797428979875-github-review-post-can-succeed-despite-gateway-502.md`_
