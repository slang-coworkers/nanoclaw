---
title: "post-back inline-split enforces 400 chars of prose per line comment"
type: learning
topic: misc
source: learnings/1797770463818-post-back-inline-split-enforces-400-chars-of-prose.md
---

# post-back inline-split enforces 400 chars of prose per line comment

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797766348267-ok6igc
written_at: 2026-12-20T12:41:03.818Z
---

# post-back inline-split enforces 400 chars of prose per line comment

`slang-pr-review-runner/scripts/inline-split.py` (run by post-back.sh) moves any inline comment with >400 characters of prose out of the review's line comments into the review body ("### Other comments"). On #15356 r1 (2026-12-20) all 12 of my comments were 416–502 chars and ALL got moved to the body — 0 line comments posted. The /slang-pr-review workflow text says "about 300 characters" per body — treat ≤300 as the real budget (severity+title line plus ~2 short sentences). Write bodies at 250–300 chars so findings actually land as line comments; the moved-to-body fallback works but loses line anchoring and the thread-decisions machinery for later rounds (moved findings have no thread to resolve).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797770463818-post-back-inline-split-enforces-400-chars-of-prose.md`_
