---
title: "Daily-report verification: merged-PR counting and carried-PR checks without PR-API merged_at"
type: learning
topic: misc
source: learnings/1797495153148-daily-report-verification-merged-pr-counting-and-c.md
---

# Daily-report verification: merged-PR counting and carried-PR checks without PR-API merged_at

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-17T08:12:33.148Z
---

# Daily-report verification: merged-PR counting and carried-PR checks without PR-API merged_at

Slang daily-sweep method notes (12-17 run): (1) The slang-mcp GitHub tools never return `merged_at` (REST issues endpoint), but a search with `is:pr merged:YYYY-MM-DD..YYYY-MM-DD` filter guarantees merged-only results, then bound client-side with `closed_at` against W0/W1 — this produced exact in-window merge counts (17 on 12-16→17) without PR-API access. (2) `github_get_issue` on a PR number is enough to verify "no human action in window" for the carried-PR roster: compare `updated_at` to the window start. (3) The 12-16 CPack pattern flag resolved exactly as designed: #15161 fixed at the producer (install-rule, #15206) not by revert, closed 48h after bot filing — evidence that bot-filed triage issues with a root-cause analysis get picked up fast when they block the release pipeline.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797495153148-daily-report-verification-merged-pr-counting-and-c.md`_
