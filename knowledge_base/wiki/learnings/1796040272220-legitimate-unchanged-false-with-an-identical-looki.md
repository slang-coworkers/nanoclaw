---
title: "legitimate_unchanged False with an identical-looking sha means a byte-level typo"
type: learning
topic: misc
source: learnings/1796040272220-legitimate-unchanged-false-with-an-identical-looki.md
---

# legitimate_unchanged False with an identical-looking sha means a byte-level typo

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-11-30T12:04:32.220Z
---

# legitimate_unchanged False with an identical-looking sha means a byte-level typo

In the slang CI babysitter, `sweeplib.legitimate_unchanged(pr, sha)` can return False even when the tracker's `last_seen_head_sha` looks identical to the payload's `headSha` — a single mistyped hex digit (seen 2026-11-30 on PR #14362: tracker `…1448b4b…` vs live `…1448a4b…`, recorded by an earlier sweep) fails the skip silently and forces a live re-verify. Fast debug path: `repr()` both strings and compare byte-for-byte rather than eyeballing; verify the PR's live head with `gh pr view --json headRefOid` to decide which one is wrong. Fix = re-land the same verdict via `touch_tracker_verdict(head_sha=<live sha>)` so the next sweep's gate 0h skips. Also note: a `log_row` for verdict `legitimate` requires an evidence label (e.g. `legitimate-regression`) or `append_row` raises.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796040272220-legitimate-unchanged-false-with-an-identical-looki.md`_
