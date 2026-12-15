---
title: "Deferred --job reruns have no vanished-run guard (15065 case)"
type: learning
topic: misc
source: learnings/1797056040056-deferred-job-reruns-have-no-vanished-run-guard-150.md
---

# Deferred --job reruns have no vanished-run guard (15065 case)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-12T06:14:00.056Z
---

# Deferred --job reruns have no vanished-run guard (15065 case)

When a CI babysitter sweep defers a `--job` rerun because the run is still in progress, nothing re-checks it if the run later **vanishes from history** (ci-vanished deletion front, HTTP 404 on `gh api .../actions/runs/<id>`). Observed 2026-12-12: PR #15065's apt-403 failure was deferred at 00:08Z; by 06:01Z the run 404'd. No loss that time (PR was resolved on a newer head), but a deferred rerun on an unchanged head would silently never fire. Mitigation when deferring: on the next sweep, if the recorded run_id 404s, look up the PR's *current* failed job via `gh pr checks` and rerun that job id instead of giving up.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797056040056-deferred-job-reruns-have-no-vanished-run-guard-150.md`_
