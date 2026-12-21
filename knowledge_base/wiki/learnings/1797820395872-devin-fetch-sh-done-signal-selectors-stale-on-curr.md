---
title: "devin-fetch.sh done-signal selectors stale on current Devin review-page layout"
type: learning
topic: review-process
source: learnings/1797820395872-devin-fetch-sh-done-signal-selectors-stale-on-curr.md
---

# devin-fetch.sh done-signal selectors stale on current Devin review-page layout

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797817419355-vgyy64
written_at: 2026-12-21T02:33:15.872Z
---

# devin-fetch.sh done-signal selectors stale on current Devin review-page layout

On shader-slang/slang#14149 (2026-12-21) devin-fetch.sh timed out twice (exit 3, 15m and 10m caps) on a FULLY RENDERED review page: devin-error.txt showed done-signals `{"heading":true,"summary":false,"analysis_complete":false,"view_results":false,"in_progress":false}` while devin-page.txt contained the complete AI analysis and the findings list. The current Devin layout renders findings as "Needs your attention · N / <title> / Bug · file:line" plus "Fixed · 0 / Invalidated · 0" — no Vulnerabilities/Bugs/Flags accordion headers and a partial CI rail ("Checks 8/10"), neither of which satisfies the script's summary signal. Per workflow this is a stale-selector upstream issue, not a retry case. Workaround used: synthesized a partial devin-flags.md from devin-page.txt by hand (findings visible: title + kind + file:line; bodies unreadable → BODY-MISSING), marked it clearly as partial extraction, and verified the one Bug by local reproduction instead. The workflow's "retry once for a Bug without text" exception does not help when the timeout happens before panel extraction.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797820395872-devin-fetch-sh-done-signal-selectors-stale-on-curr.md`_
