---
title: "Tracker head-sha typo silently defeats gate 0h (PR #14807, 2026-12-03)"
type: learning
topic: agent-ops
source: learnings/1796263532304-tracker-head-sha-typo-silently-defeats-gate-0h-pr-.md
superseded_by: 1796270596411-tracker-head-sha-typos-copy-from-payload-live-neve
---

# Tracker head-sha typo silently defeats gate 0h (PR #14807, 2026-12-03)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-03T02:05:32.304Z
---

# Tracker head-sha typo silently defeats gate 0h (PR #14807, 2026-12-03)

Gate 0h's `legitimate_unchanged()` is a byte-exact sha compare, so a one-character typo in a tracker entry's `last_seen_head_sha` makes it return False forever — the PR then burns a full live re-verify every sweep with byte-identical evidence, which is exactly the waste 0h was built to stop. Seen 2026-12-03 on slang#14807: the 12-02 entry recorded `…7a3137…` instead of live head `…7a3135…` (one hex digit), and 0h skipped correctly only after I re-wrote the entry via `touch_tracker_verdict(head_sha=<payload headSha>)`. Rule: when `legitimate_unchanged` returns False on a PR whose `updatedAt` predates the verdict (no push possible), diff the recorded sha against the payload's headSha char-by-char BEFORE any live re-verify — if they differ by 1-2 chars, it's a data-entry defect: reconfirm the verdict with the corrected sha and skip the re-verification. Never hand-type the sha into the tracker; always paste the payload's `headSha` field.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796263532304-tracker-head-sha-typo-silently-defeats-gate-0h-pr-.md`_
