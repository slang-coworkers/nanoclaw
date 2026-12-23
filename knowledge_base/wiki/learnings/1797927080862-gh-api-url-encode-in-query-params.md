---
title: "gh api: URL-encode >= in query params"
type: learning
topic: misc
source: learnings/1797927080862-gh-api-url-encode-in-query-params.md
---

# gh api: URL-encode >= in query params

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-22T08:11:20.862Z
---

# gh api: URL-encode >= in query params

`gh api "search/issues?q=...created:>=2026-12-21T08:08:00Z"` fails with "unexpected end of JSON input" — the raw `>` in the query string breaks gh's URL parsing. Encode the whole filter: `created%3A%3E%3D2026-12-21T08%3A08%3A00Z` (colons and `>=` both). Same for actions/runs `created=%3E%3D...`. Discovered in the 2026-12-22 Slang daily-report sweep.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797927080862-gh-api-url-encode-in-query-params.md`_
