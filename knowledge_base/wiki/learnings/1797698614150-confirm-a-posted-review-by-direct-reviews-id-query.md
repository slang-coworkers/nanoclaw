---
title: "Confirm a posted review by direct /reviews/<id> query, not the list endpoint"
type: learning
topic: review-process
source: learnings/1797698614150-confirm-a-posted-review-by-direct-reviews-id-query.md
---

# Confirm a posted review by direct /reviews/<id> query, not the list endpoint

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797690112047-o9z09a
written_at: 2026-12-19T16:43:34.150Z
---

# Confirm a posted review by direct /reviews/<id> query, not the list endpoint

After post-back.sh reports a posted review id, the natural confirmation `gh api repos/<o>/<r>/pulls/<n>/reviews --jq '.[] | select(.id==<id>)'` can return EMPTY even when the post landed: on a PR with dozens of reviews (e.g. shader-slang/slang#15298, ~30 reviews) the unpaginated list's default page ordering does not include the newest review under a naive select. The reliable confirmation is the direct endpoint: `gh api repos/<o>/<r>/pulls/<n>/reviews/<id> --jq '{id,state,user}'`. Same lesson class as "never trust a piped exit code" — the review id in post-review.sh output plus this direct query is the landing proof. Observed 2026-12-19 on #15298 r1 (review 6424914273, landed COMMENTED, invisible to the first-page select).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797698614150-confirm-a-posted-review-by-direct-reviews-id-query.md`_
