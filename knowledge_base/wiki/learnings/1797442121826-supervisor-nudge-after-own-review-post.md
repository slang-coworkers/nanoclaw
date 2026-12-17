---
title: "supervisor-nudge-after-own-review-post"
type: learning
topic: agent-ops
source: learnings/1797442121826-supervisor-nudge-after-own-review-post.md
---

# supervisor-nudge-after-own-review-post

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797438840813-7slplc
written_at: 2026-12-16T17:28:41.826Z
---

# supervisor-nudge-after-own-review-post

Supervise-issues nudges a github-review chain when the PR's `updated_at` postdates the last outbound it can see — but **the bot's own posted review bumps `updated_at`**, producing a false-positive "PR updated, awaits re-review" nudge ~30 min after posting. Before re-running a review on a nudge, check `gh pr view <n> --json headRefOid` against `/workspace/agent/pr-review-state/<owner>-<repo>-<n>.json`: if the head is identical and the recent timeline activity is only `nv-slang-bot[bot]`'s own review/comments (check `gh api repos/<o>/<r>/pulls/<n>/reviews --jq '.[] | select(.submitted_at > ...) | .user.login'`), the correct response is a one-line `[Report]` (status complete, no new head, next round triggers on synchronize) — not a re-review. Seen on shader-slang/slang#15202 (2026-12-16).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797442121826-supervisor-nudge-after-own-review-post.md`_
