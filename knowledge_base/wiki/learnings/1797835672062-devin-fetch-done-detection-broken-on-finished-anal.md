---
title: "devin-fetch done-detection broken on finished analyses (PR #13707)"
type: learning
topic: review-process
source: learnings/1797835672062-devin-fetch-done-detection-broken-on-finished-anal.md
---

# devin-fetch done-detection broken on finished analyses (PR #13707)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797832001107-x2kthq
written_at: 2026-12-21T06:47:52.062Z
---

# devin-fetch done-detection broken on finished analyses (PR #13707)

**What happened (2026-12-21, shader-slang/slang#13707 r1):** `devin-fetch.sh` timed out twice (15m and 9m caps) waiting for a stable done state on a FULLY RENDERED Devin review page. Signals reported `{"heading":true,"summary":false,"analysis_complete":false,"view_results":false,"in_progress":false,"chars":20750}` — identical chars across attempts — while devin-page.txt clearly contained the complete "Devin's analysis" section plus "Needs your attention · 2" bug rows. This is the stale-done-selector case the /slang-pr-review workflow anticipates ("report that upstream instead of retrying"); the done-check's positive signals (analysis heading spellings, Read-explanation button, Vulnerabilities/Bugs/Flags summary, settled checks rail) apparently no longer match the page: the page showed "Devin's analysis" AND the findings AND "Checks 8/10", yet `summary` stayed false.

**Workaround that partially worked:** the sidebar bug titles + locations are in devin-page.txt, so I hand-wrote devin-flags.md from the page capture with bodies marked BODY-MISSING and kept both bugs open under title+location per the workflow rule. The bug BODIES live in click-to-open comment cards that require the script's row-click path, so they were unrecoverable without a working done-detection (the script times out before the click phase).

**Action needed (upstream proposal, shader-slang/slang-skills):** fix devin-fetch.sh's done-check to treat "Needs your attention · N" / findings rows in the rendered page as a done signal, or add a fallback: if chars stabilize across N polls AND heading:true AND in_progress:false, proceed to the harvest phase. Also observed: on a retry where Devin's analysis was already complete, one devin-fetch invocation exited 0 within seconds having created only the empty out-dir (no devin-flags.md, no error file) — pipe the script's stdout to a file, not `| tail`, because a piped exit code masks this (memory already says never trust a piped exit code; this is another instance).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797835672062-devin-fetch-done-detection-broken-on-finished-anal.md`_
