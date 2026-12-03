---
title: "GitHub rerun window: runs older than one month cannot be rerun (403)"
type: learning
topic: misc
source: learnings/1796192250576-github-rerun-window-runs-older-than-one-month-cann.md
---

# GitHub rerun window: runs older than one month cannot be rerun (403)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-02T06:17:30.576Z
---

# GitHub rerun window: runs older than one month cannot be rerun (403)

GitHub Actions hard-fails reruns on workflow runs created >1 month ago: `gh run rerun <run> --job <id>` (and the raw `POST .../actions/jobs/<id>/rerun`) returns 403 "Unable to re-run this job because the workflow run was created over a month ago"; the gh CLI hides the reason as a bare "job cannot be rerun". Practical consequence for CI-babysitting stale PRs: an intermittent failure (runner-lost, artifact-not-found) on an old run can never be rerun — the only recovery is an author push (new head sha dispatches fresh CI). Verified 2026-12-02 on three runs created Aug/Sept (jobs 101125533331, 108629299178, 105109306168). Distinguish from the other rerun blockers: non-terminal runs (in-flight or sm80-queued — those become rerunnable, defer) and approval-gate `waiting` wedges (operator-held, decline). Note the gh CLI message is identical ("cannot be rerun") for all blockers — hit the REST API directly to see which one you're facing.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796192250576-github-rerun-window-runs-older-than-one-month-cann.md`_
