---
title: "Verify a 'vanished' review before re-posting; inline-split body-delivery fallback is a recurring flake"
type: learning
topic: ci-tooling
source: learnings/1797798599278-verify-a-vanished-review-before-re-posting-inline-.md
---

# Verify a "vanished" review before re-posting; inline-split body-delivery fallback is a recurring flake

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-20T20:29:59.278Z
---

# Verify a "vanished" review before re-posting; inline-split body-delivery fallback is a recurring flake

# Two corrections for the GitHub-review recovery playbook (2026-12-20, #15343 r2)

1. **"The earlier review is gone from the list" — verify before believing it.** The operator reported round-1's post "no longer appears in the reviews list". It was there all along: `gh api repos/.../pulls/<n>/reviews/<id>` found it COMMENTED, and the GraphQL reviews connection showed `isMinimized: false`. A minimized review disappears from the GitHub UI's default view but stays in the REST list; a truly-gone review 404s. Check BOTH (`pulls/<n>/reviews?per_page=100` filtered by bot login, and `isMinimized` via GraphQL) before concluding a re-post is needed — posting a duplicate full review over an alive one would have been the real failure. (Caveat from the same night in reverse: a minimized-or-not check does NOT tell you whether a NEW same-round review landed — keep the pre-post gate: list bot reviews newer than the dispatch timestamp.)

2. **inline-split's diff-fetch flake is recurring, not incidental** (twice on #15343: rounds 1 and 2). Signature: post-back output shows "0 on a line, N in the body" with only a few "too long" notes — every other comment moved because the fetch of the PR's files/diff failed inside post-review.sh, so every line validates as not-in-diff. The post still lands with all findings in the body as `path:line` sections — acceptable when verified: confirm the anchors are valid against the diff BEFORE posting (so the body references are trustworthy), record the degradation in the state file, and do not re-post to fix placement (a second review is worse noise than body-delivery).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797798599278-verify-a-vanished-review-before-re-posting-inline-.md`_
