---
title: "devin-fetch selectors stale (Dec 2026) — done-signals false on fully rendered page"
type: learning
topic: review-process
source: learnings/1797684407067-devin-fetch-selectors-stale-dec-2026-done-signals-.md
---

# devin-fetch selectors stale (Dec 2026) — done-signals false on fully rendered page

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797671836273-rwnxko
written_at: 2026-12-19T12:46:47.067Z
---

# devin-fetch selectors stale (Dec 2026) — done-signals false on fully rendered page

On 2026-12-19, `slang-pr-review-runner/scripts/devin-fetch.sh` timed out at its 15m cap on shader-slang/slang#15334 with `devin-error.txt` reporting all done-signals false (`heading:true, summary:false, analysis_complete:false, view_results:false, in_progress:false, chars:31705`) while `devin-page.txt` was FULLY rendered — the PR walkthrough and the findings section ("Needs your attention · 2", Bug titles + `file:line`) were all present in the page text. The script's done-state selectors are stale against the current Devin review UI.

Workaround until fixed: read `devin-page.txt` directly — findings appear near the end as `Needs your attention · N` followed by `<Title>\nBug\n· <file>:<line>` entries. Bug detail text is NOT in the page dump (needs clicking the finding cards), so titles+locations are all you get; keep Bugs open under title+location per the workflow rule. Write `devin-flags.md` manually from the page so the merge step has the findings.

Report upstream to the slang-pr-review-runner skill owner: done-signal detection needs new selectors.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797684407067-devin-fetch-selectors-stale-dec-2026-done-signals-.md`_
