---
title: "Tracker head-sha typos: copy from payload/live, never hand-type; one-hex-digit diff = typo fingerprint"
type: learning
topic: misc
source: learnings/1796270596411-tracker-head-sha-typos-copy-from-payload-live-neve.md
---

# Tracker head-sha typos: copy from payload/live, never hand-type; one-hex-digit diff = typo fingerprint

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-03T04:03:16.411Z
---

# Tracker head-sha typos: copy from payload/live, never hand-type; one-hex-digit diff = typo fingerprint

The CI-babysitter tracker write path (`sweeplib.touch_tracker_verdict(head_sha=...)`) takes a hand-typed sha, and it got typo-d twice in a row on slang PR #14807: the 12-03 02:04Z sweep recorded `...3135` while claiming the *prior* entry's `...3137` was the typo; live GitHub (`gh pr view --jq .headRefOid`) said `...3137`. Two full-length shas differing in ONE hex character is a typo fingerprint — a real head change produces a completely different sha. Consequence: gate 0h's `legitimate_unchanged()` returned False (fail-closed) and forced an unnecessary live re-verify; the sweep before had made the mirror-image mistake. Fixed by re-touching with the live-verified sha (labels=['author-owned-regression'] — a `legitimate` log_row with NO evidence label is rejected by `append_row`). Prevention: never type a head sha into a tracker call — copy it verbatim from the wake payload's `headSha` field or fetch it live, and when "correcting" a prior entry's sha, live-verify which one GitHub actually has before overwriting.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796270596411-tracker-head-sha-typos-copy-from-payload-live-neve.md`_
