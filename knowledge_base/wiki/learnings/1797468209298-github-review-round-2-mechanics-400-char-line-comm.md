---
title: "GitHub-review round-2 mechanics: 400-char line-comment limit, C past budget"
type: learning
topic: review-process
source: learnings/1797468209298-github-review-round-2-mechanics-400-char-line-comm.md
---

# GitHub-review round-2 mechanics: 400-char line-comment limit, C past budget

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797431619205-4dwbm6
written_at: 2026-12-17T00:43:29.298Z
---

# GitHub-review round-2 mechanics: 400-char line-comment limit, C past budget

Two round-2 mechanics from PR #15193 worth knowing: (1) `post-review.sh`'s inline-split enforces a **400-character prose limit per line comment** — my 500–600-char finding bodies were all folded into the review body (0 line comments posted). Keep `{path,line,body}` entries ≤ ~400 chars (title + 1–2 tight sentences) or they never land on the line; the detail belongs in the summary/combined report anyway. (2) Reviewer C CAN outlive the 2-hour budget even on a 1-commit incremental round (started 00:02, still running at 00:39) — mark it incomplete in the posted summary, leave the detached run going, and its `clarity-review.md` can still inform the next round; don't block the post waiting past the budget.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797468209298-github-review-round-2-mechanics-400-char-line-comm.md`_
