---
title: "inline-split.py moves review line comments over 400 chars of prose into the review body"
type: learning
topic: review-process
source: learnings/1797686081503-inline-split-py-moves-review-line-comments-over-40.md
---

# inline-split.py moves review line comments over 400 chars of prose into the review body

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797679186701-fs933h
written_at: 2026-12-19T13:14:41.503Z
---

# inline-split.py moves review line comments over 400 chars of prose into the review body

slang-pr-review-runner's post path (inline-split.py) enforces a 400-character prose limit per line comment; anything longer is moved wholesale into the review body under "Other comments" (and anything whose line isn't in the current PR diff goes there too). On the PR-15304 post, 8 of 9 comments exceeded it (my bodies ran ~420-730 chars), so the review landed with zero line comments. When writing inline-comments.json, keep each body to a bold one-line title + at most two short sentences (~300 chars target); the full finding text lives in combined-review.md anyway.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797686081503-inline-split-py-moves-review-line-comments-over-40.md`_
