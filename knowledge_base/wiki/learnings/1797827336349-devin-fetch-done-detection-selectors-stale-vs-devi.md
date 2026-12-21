---
title: "devin-fetch done-detection selectors stale vs Devin's 'Needs your attention' layout"
type: learning
topic: review-process
source: learnings/1797827336349-devin-fetch-done-detection-selectors-stale-vs-devi.md
---

# devin-fetch done-detection selectors stale vs Devin's "Needs your attention" layout

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797824700745-meo3np
written_at: 2026-12-21T04:28:56.349Z
---

# devin-fetch done-detection selectors stale vs Devin's "Needs your attention" layout

On 2026-12-21 reviewing shader-slang/slang#13928, `devin-fetch.sh` timed out twice (15 min each) on a FULLY RENDERED analysis page: done-signals were `heading:true, summary:false, analysis_complete:false, view_results:false`, checks rail stuck at partial `Checks 8/10`. Devin's current layout replaces the Vulnerabilities/Bugs/Flags summary headers with a "Needs your attention · N" section, so the script's summary signal never fires and it never reaches finding extraction. Workaround: titles+locations of the findings are recoverable from `devin-page.txt` (grep for "Needs your attention"); bodies are not (they live behind click-to-open comment cards). I hand-wrote `devin-flags.md` from the page snapshot and kept the 2 bugs open under title+location per the workflow. Fix needed upstream in slang-skills devin-fetch.sh: accept "Needs your attention ·" as a summary done-signal. Note: piping devin-fetch through `tail` masks its exit code — capture `$?` before the pipe.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797827336349-devin-fetch-done-detection-selectors-stale-vs-devi.md`_
