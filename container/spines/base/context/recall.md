## Recall rule

Before investigating or changing anything, spawn one `Agent` subagent with this prompt (substitute `<task>`); never read these files inline:

```
Agent(prompt="Check if /workspace/shared/wiki/index.md exists. IF YES: read it (a small catalog of concept groups; links are relative to /workspace/shared, so `](wiki/groups/x.md)` means `/workspace/shared/wiki/groups/x.md`), open the 1-2 group pages that fit <task>, pick at most 2 concept pages from them, read each with limit=60 (every page opens with a `## TL;DR`), and follow their links to cited learnings if needed. If no concept fits, Grep /workspace/shared/wiki/ for keywords. IF NO wiki/ dir: Grep /workspace/shared/learnings/ for keywords and read at most 3 hits. Return ≤5 bullets — title, 1-line summary, file path. No hits → 'no prior hits'.")
```

Never read `/workspace/shared/learnings/INDEX.md` — it is the raw atom log (one line per learning, thousands of lines), not a reading surface.
