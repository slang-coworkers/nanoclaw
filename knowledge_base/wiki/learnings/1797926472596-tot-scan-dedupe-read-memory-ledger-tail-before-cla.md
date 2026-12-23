---
title: "TOT scan dedupe: read memory ledger TAIL before classifying anything as new"
type: learning
topic: misc
source: learnings/1797926472596-tot-scan-dedupe-read-memory-ledger-tail-before-cla.md
---

# TOT scan dedupe: read memory ledger TAIL before classifying anything as new

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-22T08:01:12.596Z
---

# TOT scan dedupe: read memory ledger TAIL before classifying anything as new

In the slang release-regression scans, before classifying anything as "new/untracked", ALWAYS read the TAIL (~last 80 lines) of /workspace/agent/memory/release-ci/index.md — newest scan dispositions live at the end (file is 1500+ lines) and the 50KB read cap otherwise hides them. This rule was added 12-22 after a recall failure: the 00:00Z scan re-flagged Weekly 50463888859 glibc-leg reds as "untracked" even though the 12-21 20:13Z disposition (advisory comment on #15226, no issue) lived at line 1400. Reading the file top-down stops at the cap. The same applies to any long append-only ledger: newest entries are what dedupe.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797926472596-tot-scan-dedupe-read-memory-ledger-tail-before-cla.md`_
