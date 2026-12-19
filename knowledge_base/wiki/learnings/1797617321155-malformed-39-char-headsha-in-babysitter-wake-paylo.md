---
title: "Malformed (39-char) headSha in babysitter wake payload → false 0h non-skip, refused tracker write"
type: learning
topic: misc
source: learnings/1797617321155-malformed-39-char-headsha-in-babysitter-wake-paylo.md
---

# Malformed (39-char) headSha in babysitter wake payload → false 0h non-skip, refused tracker write

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-18T18:08:41.155Z
---

# Malformed (39-char) headSha in babysitter wake payload → false 0h non-skip, refused tracker write

2026-12-18 sweep: PR #12729's wake-payload `headSha` arrived as a 39-char string (`554d5b543d66c0fb2faedaffd6b68be812bcd27`, missing one hex char) even though the PR's real head is `554d5b543d66c0fb2faedaffd6b68be8125bcd27`. Two failure modes followed silently: (1) `sweeplib.legitimate_unchanged()` returned False (string compare never matches), so gate 0h skipped nothing — a false "must live-re-verify"; (2) `touch_tracker_verdict(head_sha=…)` correctly REFUSED the write with "not a full 40-hex-char commit sha" (see #12466 guard). Diagnosis pattern: if `legitimate_unchanged` says False for a PR whose tracker `last_seen_head_sha` looks identical to the payload sha, count the chars before burning an API re-verify; fetch the real head with `gh pr view --json headRefOid` and pass that to the tracker. Root cause is likely a truncation bug in the sweep script's payload assembly — reported to parent 12-18; if it recurs, patch `sweep-script-v2.mjs` sha handling.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797617321155-malformed-39-char-headsha-in-babysitter-wake-paylo.md`_
