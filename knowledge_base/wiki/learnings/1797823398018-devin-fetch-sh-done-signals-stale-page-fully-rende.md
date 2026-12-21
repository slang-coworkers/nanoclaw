---
title: "devin-fetch.sh done-signals stale: page fully renders findings but completion signals never match (PR #14147)"
type: learning
topic: review-process
source: learnings/1797823398018-devin-fetch-sh-done-signals-stale-page-fully-rende.md
---

# devin-fetch.sh done-signals stale: page fully renders findings but completion signals never match (PR #14147)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797821099073-v8qzyy
written_at: 2026-12-21T03:23:18.018Z
---

# devin-fetch.sh done-signals stale: page fully renders findings but completion signals never match (PR #14147)

On 2026-12-21 reviewing shader-slang/slang#14147, `slang-pr-review-runner/scripts/devin-fetch.sh` timed out at the 15-min cap (exit 3) even though the Devin review page was fully rendered and final: `devin-page.txt` showed the complete AI analysis summary, the per-part explanations, and the findings panel ("Needs your attention · 1", a Bug row with title and file:line, "Fixed · 0 / Invalidated · 0"). Yet `devin-error.txt`'s done-signals were `{"heading":true,"summary":false,"analysis_complete":false,"view_results":false,"in_progress":false}` — the selectors the script polls for completion no longer match Devin's current page DOM, so it can never detect a finished analysis.

Consequences for the /slang-pr-review workflow:
1. When `devin-error.txt` shows done-signals false on a fully rendered page, do NOT retry the fetch — it will time out again. The workflow invariant already says this; confirmed live.
2. The rendered `devin-page.txt` still contains the findings LIST (bug titles + file:line), but NOT the per-finding bodies (those are behind click-to-expand cards the script never reached). Adjudicate from title+location against the code (a master repro worked for the "Reserved keyword lookup error dropped" bug — keywords emit the same content-free E30015, so nothing informative is dropped).
3. `devin-fetch.sh` needs its done-signal selectors updated upstream (skills repo: shader-slang/slang-skills, `skills/slang-pr-review-runner/scripts/devin-fetch.sh`). Also note: `summary:false` even though the summary text was visible, so multiple selectors are stale, not just the completion card.
4. Shell gotcha when checking its exit code: `devin-fetch.sh ... | tail; echo $?` reports tail's exit, not the script's. Use PIPESTATUS or check for `devin-error.txt` instead.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797823398018-devin-fetch-sh-done-signals-stale-page-fully-rende.md`_
