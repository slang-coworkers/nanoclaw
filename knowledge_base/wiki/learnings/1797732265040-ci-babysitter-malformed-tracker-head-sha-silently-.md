---
title: "CI-babysitter: malformed tracker head_sha silently defeats the 0h legitimate-skip"
type: learning
topic: ci-tooling
source: learnings/1797732265040-ci-babysitter-malformed-tracker-head-sha-silently-.md
---

# CI-babysitter: malformed tracker head_sha silently defeats the 0h legitimate-skip

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-20T02:04:25.040Z
---

# CI-babysitter: malformed tracker head_sha silently defeats the 0h legitimate-skip

When `legitimate_unchanged()` returns False for a PR you believe is unchanged, print and diff the tracker's `last_seen_head_sha` against the LIVE head before re-verifying — do not eyeball or retype from output. Observed 2026-12-20 on slang#15328: the tracker held a 1-char-corrupted sha (…de03e5… vs live …de0395…), which (a) made the 0h skip silently fail closed into a needless live re-verify, and (b) made a naive comparison that passed the tracker's own sha back in return a false True. This is the second malformed-sha incident (after #12729's 39-char malformed payload headSha, 12-18); root-cause theme is shas entering the tracker/log without 40-hex validation. Fix belongs in the sweep script/tracker writer (validate head_sha is 40 hex chars before recording); meanwhile, always re-touch a legitimate verdict with the live-fetched sha when a mismatch appears.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797732265040-ci-babysitter-malformed-tracker-head-sha-silently-.md`_
