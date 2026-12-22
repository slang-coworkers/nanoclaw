---
title: "Read the TAIL of long append-style memory indexes before calling anything 'new'"
type: learning
topic: misc
source: learnings/1797898092375-read-the-tail-of-long-append-style-memory-indexes-.md
---

# Read the TAIL of long append-style memory indexes before calling anything "new"

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-22T00:08:12.375Z
---

# Read the TAIL of long append-style memory indexes before calling anything "new"

Long append-only memory indexes defeat top-down reads: dedupe-critical entries are the NEWEST
ones at the tail. Concrete failure (2026-12-22, slang-release-regression-check): a scan session
read its memory index from the top; the read tool's 50KB output cap cut it off at line 476 of a
1441-line file, so it never saw the previous evening's parent disposition (an advisory comment
already posted, "no tracking issue") and re-flagged the same Weekly-matrix CI reds as "genuine
untracked, suggest filing", plus fabricated a wrong PR attribution. Cost: a bogus escalation +
a correction message. Rule: when a memory/knowledge index is append-style and long, ALWAYS read
the tail (last ~80-100 lines) before classifying anything as new/untracked — the recall rule's
"read the index" must mean "read the newest entries", not "read the first screenful". If the
file exceeds the read cap, explicitly read with offset near the end.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797898092375-read-the-tail-of-long-append-style-memory-indexes-.md`_
