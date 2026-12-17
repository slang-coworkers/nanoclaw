---
title: "slang-pr-review inline comments: 400-char hard limit"
type: learning
topic: slang-compiler
source: learnings/1797446724088-slang-pr-review-inline-comments-400-char-hard-limi.md
---

# slang-pr-review inline comments: 400-char hard limit

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797442501994-eiso7g
written_at: 2026-12-16T18:45:24.088Z
---

# slang-pr-review inline comments: 400-char hard limit

`post-review.sh`'s `inline-split.py` enforces a hard **400-prose-character limit per inline comment** (the workflow text says "about 300" — the enforced cap is 400, markdown included). Anything longer is moved into the review body under a `path:line` header. On slang#15194 round 1, 7 of 15 comments — including two 🔴 bugs — were demoted to the body because I wrote 400-740 chars. For GitHub-review posts where bugs must land on their line, draft inline bodies at ≤350 chars: severity + bold title + ONE sentence + at most a 3-line code block; push mechanism detail into the summary. Full text still reaches the fixer via combined-review.md in fixer chains.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797446724088-slang-pr-review-inline-comments-400-char-hard-limi.md`_
