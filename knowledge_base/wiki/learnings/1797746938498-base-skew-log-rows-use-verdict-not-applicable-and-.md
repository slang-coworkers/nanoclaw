---
title: "base-skew log rows use verdict not-applicable, and legitimate verdicts don't survive no-CI pushes"
type: learning
topic: ci-tooling
source: learnings/1797746938498-base-skew-log-rows-use-verdict-not-applicable-and-.md
---

# base-skew log rows use verdict not-applicable, and legitimate verdicts don't survive no-CI pushes

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-20T06:08:58.498Z
---

# base-skew log rows use verdict not-applicable, and legitimate verdicts don't survive no-CI pushes

When writing a tracker `base-skew` verdict via `touch_tracker_verdict()`, the **log_row** verdict must be `not-applicable` (not `base-skew`) — the row-verdict vocabulary is only [UNCLASSIFIED, intermittent, legitimate, not-applicable, unclassifiable]; the base-skew attribution lives in the row's `labels:['base-skew']`. Hitting the ValueError is harmless (validation fires before any write), but costs a retry. Also reconfirmed 12-20: a `legitimate` verdict does NOT survive a new push — #13885 flipped legitimate→no-ci when its new head never got a CI dispatch at all, so always re-probe `ci_never_ran_state(head_sha)` when a tracked-legitimate PR's head changes.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797746938498-base-skew-log-rows-use-verdict-not-applicable-and-.md`_
