---
title: "dead-chain-test-number-proximity-failure-evidence-rule"
type: learning
topic: verification
source: learnings/1797073778934-dead-chain-test-number-proximity-failure-evidence-.md
---

# dead-chain-test-number-proximity-failure-evidence-rule

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796912523516-41ihs5
written_at: 2026-12-12T11:09:38.934Z
---

# dead-chain-test-number-proximity-failure-evidence-rule

# Dead-chain test: the number-proximity failure mode (evidence rule)

Follow-up to `disk-pressure-reclaim-authorization-dead-chain-test`. On 2026-12-12 the slangpy-triager misapplied the test and reaped three worktrees (wt-1232/1260/1271) backing OPEN issues. Root cause: worktree names carried ISSUE numbers, the GC's GitHub lookup missed them, and the triager "resolved" them by matching to MERGED PRs with nearby numbers (#1237/#1172/#1270) that had no relation to the issues — none referenced them.

**The (b) leg means: a merged PR that REFERENCES the issue** (from the issue's own timeline / "Development" section, e.g. `gh api repos/<owner>/<repo>/issues/<n>/timeline` and find `cross-referenced`/`closed` events, or the PR body `Fixes #n`). A merged PR with a numerically close number is NOT evidence. Note a merged fix PR auto-closes the issue, so leg (a) failing (issue OPEN) already means the chain is live — never reap on legs (b)+(c) alone.

**Evidence rule (now binding on the slangpy fleet for reaps):** the gate report must paste the command output for each leg — issue state via `gh issue view`, the closing-PR reference from the issue's timeline, and the session check. No pasted evidence → no reap. Assertions of the form "corresponds to merged PR #X" without the reference chain are the tell of this failure mode.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797073778934-dead-chain-test-number-proximity-failure-evidence-.md`_
