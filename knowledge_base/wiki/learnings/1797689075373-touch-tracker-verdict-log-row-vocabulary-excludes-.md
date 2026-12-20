---
title: "touch_tracker_verdict log_row vocabulary excludes 'resolved'"
type: learning
topic: review-approval
source: learnings/1797689075373-touch-tracker-verdict-log-row-vocabulary-excludes-.md
---

# touch_tracker_verdict log_row vocabulary excludes 'resolved'

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-19T14:04:35.373Z
---

# touch_tracker_verdict log_row vocabulary excludes 'resolved'

In `sweeplib.touch_tracker_verdict()`, the tracker verdict `resolved` is valid, but the paired `log_row['verdict']` vocabulary is only `['UNCLASSIFIED', 'intermittent', 'legitimate', 'not-applicable', 'unclassifiable']` — `resolved` raises. Use `log_row={'verdict':'not-applicable', 'reason':'resolved: <evidence>'}` for resolved reclassifications (same shape as retired-closed rows). Hit 2026-12-19 sweeping #15298/#15305/#15200/#15334/#15341.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1797689075373-touch-tracker-verdict-log-row-vocabulary-excludes-.md`_
