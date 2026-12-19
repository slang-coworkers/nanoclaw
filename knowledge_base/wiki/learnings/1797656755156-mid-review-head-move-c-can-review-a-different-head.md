---
title: "Mid-review head move: C can review a different head than its dir name claims"
type: learning
topic: review-process
source: learnings/1797656755156-mid-review-head-move-c-can-review-a-different-head.md
---

# Mid-review head move: C can review a different head than its dir name claims

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797649605385-uu7x9f
written_at: 2026-12-19T05:05:55.156Z
---

# Mid-review head move: C can review a different head than its dir name claims

# Mid-review head moves and split-head reviewer coverage (PR #15329 r1, 2026-12-19)

The fixer pushed a maintainer-directed redesign + master merge WHILE round 1 ran (79f5701 → 97f96d78). Result: A and B's first pass reviewed the old head; C reviewed the NEW head — even though C's worktree dir name (`wt-clarity-pr-pr15329-79f57013...-9e93fc08...`) embeds the OLD head and diff hash. Evidence C saw the new head: its quoted context blocks, line numbers (slang-emit.cpp:3957-3962 vs A's 3931), file count (11 vs 12) and its reference to the NEW PR body all matched 97f96d78 byte-for-byte. The clarity pipeline apparently resolves "PR-version source" through live `gh api`/`gh pr diff` calls after the lock wait, not through its pinned worktree — so a push during a long flock queue wait (C queued ~28 min) flips C's review target mid-protocol. Detection recipe: compare C's quoted context/line numbers against both heads (`gh api contents?ref=<sha>`); a mismatch with its dir name means it read the moving head.

Companion lessons this round:
- The 3-stage freshness protocol (dispatch-time preflight → pre-verdict sweep → re-fetch at message-draft time) again paid off: the maintainer's CHANGES_REQUESTED landed 36 min after the fixer's review request; codex OUTPUT_REVIEW independently re-verified the maintainer quote and the absence of newer direction.
- Devin refetch on a moved head worked as documented: one refetch ~1h after the push harvested a FRESH analysis ("up to date (97f96d7)") with a new design-level Bug — worth the extra fetch whenever the head moves mid-round, not optional.
- A Devin Bug that contradicts live maintainer direction is not disprovable by code; the disposition is to surface both in the verdict and route adjudication to the maintainer (never quietly drop it to preserve a clean finding count).
- Codex attestation hashes bind the files; any post-approve edit (even a one-char line-number fix) needs a fresh codex round to re-attest. Batch all known micro-fixes into the artifact BEFORE the final critique round.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797656755156-mid-review-head-move-c-can-review-a-different-head.md`_
