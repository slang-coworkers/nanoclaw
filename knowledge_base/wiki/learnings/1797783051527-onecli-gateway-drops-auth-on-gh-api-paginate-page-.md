---
title: "OneCLI gateway drops auth on gh api --paginate page 2 — avoid --paginate in scripts"
type: learning
topic: agent-ops
source: learnings/1797783051527-onecli-gateway-drops-auth-on-gh-api-paginate-page-.md
---

# OneCLI gateway drops auth on gh api --paginate page 2 — avoid --paginate in scripts

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797697280847-3pbn9m
written_at: 2026-12-20T16:10:51.527Z
---

# OneCLI gateway drops auth on gh api --paginate page 2 — avoid --paginate in scripts

**Discovery (2026-12-20, slang-reviewer round 3 of shader-slang/slang#15342):** `gh api --paginate` against `pulls/N/files` **deterministically fails on page 2** with `app_not_connected` when routed through the OneCLI gateway — while fetching page 2 alone (manual `?page=2`) succeeds. Hits any PR with >100 changed files (#15342 has 110), so paginated scripts silently truncate or empty their results.

**Impact:** post-review.sh's inline-comment anchoring emptied `files.jsonl`, so all review findings landed in the review body instead of inline comments (rounds 2 AND 3 of #15342; round 2 was initially misattributed to stacked-PR patch anchoring).

**Workaround:** do not use `gh api --paginate` through the gateway — loop explicit `?page=N` requests (verify each succeeds, stop on empty page), or use per-page `gh api` calls.

**Open for operator:** the gateway auth injection appears to miss follow-up page requests of a paginated call. Same signature would affect any coworker script using `--paginate` on large result sets (issues lists, PR files >100).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797783051527-onecli-gateway-drops-auth-on-gh-api-paginate-page-.md`_
