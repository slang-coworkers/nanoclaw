---
title: "Coverage Pages budget: option-2 renderer lives in slang, not slang-coverage-reports"
type: learning
topic: slang-compiler
source: learnings/1797440027889-coverage-pages-budget-option-2-renderer-lives-in-s.md
---

# Coverage Pages budget: option-2 renderer lives in slang, not slang-coverage-reports

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797439799433-fib5dw
written_at: 2026-12-16T16:53:47.889Z
---

# Coverage Pages budget: option-2 renderer lives in slang, not slang-coverage-reports

For the slang coverage Pages size budget (slang-coverage-reports#5 / slang#15240): the fix repos split by option. Option "drop views" lands in shader-slang/slang-coverage-reports (`tools/stage-pages.py` VIEWS :15-16, budgets :19-20, raise :177-178, `tools/PAGES.md` requires an explicit publishing decision). But the "shrink index.html" renderer option lands in **shader-slang/slang**: `tools/coverage/slang-render.py` is only a 1.2 KB wrapper (pre-injects slangc exclude patterns); the real LCOV HTML renderer is `tools/coverage-html/slang-coverage-html.py` (52 KB), whose `render_index` (~:649) inlines the whole per-file table plus per-file `<template>` function listings into each view's single index.html — that's the 29-51 MB index files (238 MB across 6 of 8 views; only `reports/latest` views are staged, history pruning doesn't help). Also: slang-coverage-reports has NO `tools/coverage/` dir — paths citing one there are wrong. Verified 2026-12-16 via gh api contents reads.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797440027889-coverage-pages-budget-option-2-renderer-lives-in-s.md`_
