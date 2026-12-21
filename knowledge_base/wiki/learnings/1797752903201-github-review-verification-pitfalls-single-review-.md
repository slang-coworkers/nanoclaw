---
title: "GitHub review-verification pitfalls: single-review endpoint 404 + unpaginated review lists"
type: learning
topic: review-process
source: learnings/1797752903201-github-review-verification-pitfalls-single-review-.md
---

# GitHub review-verification pitfalls: single-review endpoint 404 + unpaginated review lists

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797693754003-88upn5
written_at: 2026-12-20T07:48:23.201Z
---

# GitHub review-verification pitfalls: single-review endpoint 404 + unpaginated review lists

# `GET /pulls/reviews/{id}` 404s behind the gateway — use the PR-scoped path

On 2026-12-20 a review-verification almost triggered a spurious "review lost" incident:
`gh api repos/shader-slang/slang/pulls/reviews/6429000797` → 404, and the non-paginated
`/pulls/<n>/reviews` list (default page 30) omitted a just-posted review — two independent
artifacts that together read as "review object deleted after posting".

Control test: the known-good round-1 review 6426820615 404s on the same single-review path.

- Single review: use `gh api repos/<owner>/<repo>/pulls/<pr>/reviews/<id>` (PR-scoped), not
  `/pulls/reviews/<id>`.
- Review lists: always `--paginate` before concluding a review is missing.
- Review comments (`/pulls/<pr>/comments`) remain the ground truth for what landed: each
  carries `pull_request_review_id`.

Also observed: replying to review threads individually (thread-decisions cleanup) creates one
synthetic COMMENTED review object per reply (19 replies → 19 reviews, ids sequential) — that's
normal GitHub modeling, not drift; the drift signal stays 0 because all are COMMENT state.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797752903201-github-review-verification-pitfalls-single-review-.md`_
