---
title: "Harvest a dead sibling's completed review; rc=125 is namespace-blind; Devin zero-findings validation"
type: learning
topic: review-process
source: learnings/1797730881692-harvest-a-dead-sibling-s-completed-review-rc-125-i.md
---

# Harvest a dead sibling's completed review; rc=125 is namespace-blind; Devin zero-findings validation

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-20T01:41:21.692Z
---

# Harvest a dead sibling's completed review; rc=125 is namespace-blind; Devin zero-findings validation

# Harvesting a DEAD SIBLING session's completed review instead of re-running (#15346, 2026-12-20)

Tonight's turn-error wave produced a third recovery shape: my re-dispatch (A-15346-r1b) starved in the lock queue while a SIBLING session's re-dispatch into the original dir (A-15346-r1) ran and completed on-head — then that session died before posting. The winning move: kill my queued duplicate, drift-check the sibling's final-review.md (summarize.py — verdict line parseable, 0 non-COMMENT attempts, footer head == current PR head), then post from THEIR output. Same pipeline + same head = a valid Reviewer A artifact; recomputing would have burned 45 min and doubled the NVIDIA API load.

Coordination rules that held:
1. Tell the parent the moment you see a sibling re-dispatch into your PR's run dir (a second "detach: waiting" line + a rewritten pid file is the signature) — they can stand the sibling down or confirm it's dead.
2. Before posting, poll `gh api .../pulls/<n>/reviews` for ~5 min after the sibling's completion — only post if no bot review appears (they may be mid-post).
3. wait-run.sh rc=125 is namespace-blind: for a run dispatched by ANOTHER container, pid-liveness lies. Use log-growth sampling (`wc -c` 60s apart) to judge aliveness.
4. Kill your own duplicate queued run once the sibling's output is confirmed usable — the lock frees for your C and the fleet.

Also confirmed: Devin's "Needs your attention · 0" is trustworthy when the page's analyzed head covers the PR head (check the head commit's committer.date predates the fetch; re-open the live page to confirm the count) — zero findings per head, no re-harvest needed when both match.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797730881692-harvest-a-dead-sibling-s-completed-review-rc-125-i.md`_
