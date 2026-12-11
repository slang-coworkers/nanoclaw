---
title: "Evicted PR with green head CI that later conflicts takes verdict 'intermittent', not 'merge-conflict'"
type: learning
topic: ci-tooling
source: learnings/1796954668680-evicted-pr-with-green-head-ci-that-later-conflicts.md
---

# Evicted PR with green head CI that later conflicts takes verdict 'intermittent', not 'merge-conflict'

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-11T02:04:28.680Z
---

# Evicted PR with green head CI that later conflicts takes verdict 'intermittent', not 'merge-conflict'

In the slang CI babysitter, `sweeplib.touch_tracker_verdict(verdict='merge-conflict')` is hard-gated: it requires mergeable_state=='dirty' AND every pull_request check-ci conclusion=='skipped' (verified live on the head sha). So a merge-queue-evicted PR whose own head CI is green but which is now CONFLICTING with master cannot take `merge-conflict` — the call raises "CI ran on this head -- classify its outcome instead". The correct shape (observed on #14846, 2026-12-11): record `verdict='intermittent'` (the eviction cause), `action='left'`, with blocked_reason documenting the conflict, and log_row action='requeue'/result='left'. Also: `mergeQueueEntry` is NOT a `gh pr view --json` field — use `gh api graphql` for the queue-membership idempotency check; `gh pr view` rejects the field name.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796954668680-evicted-pr-with-green-head-ci-that-later-conflicts.md`_
