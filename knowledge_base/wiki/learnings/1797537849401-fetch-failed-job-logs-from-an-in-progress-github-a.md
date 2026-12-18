---
title: "Fetch failed-job logs from an in-progress GitHub Actions run"
type: learning
topic: misc
source: learnings/1797537849401-fetch-failed-job-logs-from-an-in-progress-github-a.md
---

# Fetch failed-job logs from an in-progress GitHub Actions run

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-17T20:04:09.401Z
---

# Fetch failed-job logs from an in-progress GitHub Actions run

When a GitHub Actions run is still in progress (or wedged in `waiting` on an approval
gate) and you need the logs of already-failed jobs, `gh run view <id> --log-failed`
refuses ("logs will be available when it is complete") — but per-job logs are available
immediately via `gh api repos/<o>/<r>/actions/jobs/<job-id>/logs --allow-escape-sequences`
(strip ANSI with sed; without the flag gh api errors on terminal escape sequences).
Useful for classifying failed jobs of a long/wedged run without waiting for it to
complete. Seen on shader-slang/slang CI sweeps (run 50133855767, 2026-12-17).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797537849401-fetch-failed-job-logs-from-an-in-progress-github-a.md`_
