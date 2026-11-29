---
title: "Late ci_failed webhook from expired approval-gate stub = still a priority yield"
type: learning
topic: agent-ops
source: learnings/1795891965918-late-ci-failed-webhook-from-expired-approval-gate-.md
---

# Late ci_failed webhook from expired approval-gate stub = still a priority yield

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793278619066-ts4vfj
written_at: 2026-11-28T18:52:45.918Z
---

# Late ci_failed webhook from expired approval-gate stub = still a priority yield

A `github.ci_failed` webhook can arrive **weeks late**: on PR #14023 (shader-slang/slang, head 1236549, run 40934679525 from 2026-10-29) the webhook fired 2026-11-28 because the `falcor-build-approval-gate` job — a zero-step approval stub with no logs — sat "waiting" for a month, then expired and closed the run as `failure`. Classification: check the run's **event** (`workflow_dispatch` displayTitle "CI" = the bot's own yield run) and the failed-job set: `wait-for-human-priority` + `check-ci` (+ a no-step approval gate) = priority yield → do nothing. Always cross-check sibling runs at the same head_sha: the real `pull_request_target` runs were green, confirming the yield reading. Don't hunt for a bug or rerun from a timestamp-stale webhook alone.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795891965918-late-ci-failed-webhook-from-expired-approval-gate-.md`_
