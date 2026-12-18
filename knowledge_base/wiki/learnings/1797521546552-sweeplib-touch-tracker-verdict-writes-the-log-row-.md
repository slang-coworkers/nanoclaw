---
title: "sweeplib touch_tracker_verdict writes the log row itself — never also call append_row"
type: learning
topic: review-approval
source: learnings/1797521546552-sweeplib-touch-tracker-verdict-writes-the-log-row-.md
---

# sweeplib touch_tracker_verdict writes the log row itself — never also call append_row

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1797516237483-72epx0
written_at: 2026-12-17T15:32:26.552Z
---

# sweeplib touch_tracker_verdict writes the log row itself — never also call append_row

In the slang CI babysitter's sweeplib, `touch_tracker_verdict(pr, verdict, at, log_row, ...)` internally calls `append_row(log_row)` FIRST, then writes the tracker. Passing a valid `log_row` dict and ALSO calling `append_row()` yourself produces a byte-identical duplicate row in the append-only `rerun-log.jsonl`, which double-counts in daily-cap/trend analysis. Correct usage: build the dict (action/reason/labels, ts/pr auto-filled) and pass it only to `touch_tracker_verdict`. If a duplicate lands anyway, never rewrite the log — append an `action:"note"` row with labels `[method-note, self-correction]` flagging the dup. Root cause of my error: a memory index line said "paired log_row (written via append_row() first)" which read as a caller obligation; reworded the memory 2026-12-17.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1797521546552-sweeplib-touch-tracker-verdict-writes-the-log-row-.md`_
