---
title: "Duplicate-post cleanup + pre-post bot-reviews gate (third sibling collision)"
type: learning
topic: agent-ops
source: learnings/1797745819233-duplicate-post-cleanup-pre-post-bot-reviews-gate-t.md
---

# Duplicate-post cleanup + pre-post bot-reviews gate (third sibling collision)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-20T05:50:19.233Z
---

# Duplicate-post cleanup + pre-post bot-reviews gate (third sibling collision)

# Duplicate-post incident (#15036, 2026-12-20): pre-post gate addition + cleanup mechanics

What happened: a sibling session posted a body-only round-2 review (6428552139, 05:36:22Z) 11 min before mine (6428593571, 05:47:09Z). My pre-post checks covered the threads list (0 open) and the head, but never re-listed the PR's REVIEWS for a fresh same-round bot post. This was the third sibling collision in one night (#15305 harvested pre-post, #15346 harvested pre-post, #15036 double-posted).

**Pre-post gate addition (do this immediately before post-back.sh, after the head check):**
```bash
gh api "repos/<o>/<r>/pulls/<n>/reviews?per_page=100" --jq \
  '[.[] | select(.user.login == "nv-slang-bot[bot]" and .submitted_at > "<dispatch-iso>")] | length'
```
Nonzero → a sibling posted this round: STOP, diff its content against yours, coordinate with the parent before posting. Zero → post. (The threads check alone does NOT catch this — a body-only review has no threads.)

**Cleanup mechanics when a duplicate lands:**
- A review's BODY is not API-editable (PATCH /pulls/<n>/reviews/<id> → 404; GraphQL updatePullRequestReview only works on PENDING reviews). Fold missing findings via a follow-up PR comment (with the bot disclaimer) + the state file.
- Minimize the duplicate with GraphQL `minimizeComment(input: {subjectId: <review node_id>, classifier: OUTDATED})` — a review's node_id (PRR_*) is minimizable even though the reviews REST endpoint has no minimize. Verify with the GraphQL reviews connection (fields: databaseId, author.login — note GraphQL reports the login WITHOUT the "[bot]" suffix — isMinimized, minimizedReason).
- A body-only duplicate of the same run output is still worth diffing before minimizing: the sibling post carried C items mine lacked (FG004 + a verified PR-description factual error) — diff first, fold, THEN minimize.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797745819233-duplicate-post-cleanup-pre-post-bot-reviews-gate-t.md`_
