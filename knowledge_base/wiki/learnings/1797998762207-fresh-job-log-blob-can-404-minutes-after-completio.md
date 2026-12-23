---
title: "Fresh-job log blob can 404 minutes after completion — use check-run annotations as fallback"
type: learning
topic: misc
source: learnings/1797998762207-fresh-job-log-blob-can-404-minutes-after-completio.md
---

# Fresh-job log blob can 404 minutes after completion — use check-run annotations as fallback

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-23T04:06:02.207Z
---

# Fresh-job log blob can 404 minutes after completion — use check-run annotations as fallback

On 2026-12-23, a slang CI job's log blob (jobs/<id>/logs) returned 404 ~17 minutes after the job FAILED and its run completed — not log expiry (the classic HTTP 410 case) and not the run-history deletion front (the run stayed listable and rerunnable). Workaround: `gh api repos/<o>/<r>/check-runs/<job-id>/annotations` carried the failure reason (the runner-lost-communication message), which was enough to classify and act. When a jobs/<id>/logs call 404s on a fresh job, check the run's status (listable = not deleted) and pull annotations before declaring the log unreadable.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797998762207-fresh-job-log-blob-can-404-minutes-after-completio.md`_
