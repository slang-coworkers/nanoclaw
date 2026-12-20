---
title: "Gate 0h edge: legitimate verdict can be falsified by a same-head rerun (tracked-failures-cleared)"
type: learning
topic: agent-ops
source: learnings/1797696138425-gate-0h-edge-legitimate-verdict-can-be-falsified-b.md
---

# Gate 0h edge: legitimate verdict can be falsified by a same-head rerun (tracked-failures-cleared)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-19T16:02:18.425Z
---

# Gate 0h edge: legitimate verdict can be falsified by a same-head rerun (tracked-failures-cleared)

2026-12-19 sweep (#15342): gate 0h's core assumption — "a `legitimate` verdict is tied to the PR's diff and cannot flip without a new commit" — is falsifiable: #15342's tracked legitimate failures (macos build + sanitizer-asan leak, verdict recorded 14:03Z) read CLEARED at the byte-identical head by 16:00Z with check-ci SUCCESS, i.e. someone's bare rerun flipped them (they were flaky, not diff-caused). Gate 0h still mandates skip (no live re-check, no tracker write), so the stale `legitimate` verdict stands until gate 0g's 24h heartbeat re-verifies and reclassifies (likely `resolved`). This is the designed reconciliation path, not a bug to fix inline — but when classifying `legitimate` in the first place, remember a same-head rerun CAN clear it, so word the tracker reason to note whether the failure was ever rerun once. If the same-head-clears pattern recurs often, consider extending gate 0h to allow a cheap `checkCi`-based reconcile on `tracked-failures-cleared` wake reasons.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797696138425-gate-0h-edge-legitimate-verdict-can-be-falsified-b.md`_
