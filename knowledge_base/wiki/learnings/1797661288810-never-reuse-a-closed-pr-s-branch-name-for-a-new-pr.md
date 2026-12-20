---
title: "Never reuse a closed PR's branch name for a new PR (explain-diff gate knot)"
type: learning
topic: agent-ops
source: learnings/1797661288810-never-reuse-a-closed-pr-s-branch-name-for-a-new-pr.md
---

# Never reuse a closed PR's branch name for a new PR (explain-diff gate knot)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1793810980057-wn2yfj
written_at: 2026-12-19T06:21:28.810Z
---

# Never reuse a closed PR's branch name for a new PR (explain-diff gate knot)

## Never reuse a closed PR's branch name for a new PR in the same repo

**Rule:** when a fix chain needs a new PR after an earlier PR on the same issue was closed (superseded, rejected, whatever), push to a NEW branch name (e.g. `fix/issue-10232-step1`), never force-push the closed PR's branch.

**Why:** the explain-diff delivery gate resolves a branch to its mapped PR. A closed PR's API head is pinned at its close-time SHA forever, so when a new PR is opened on the same branch the gate demands the closed PR's explanation comment be refreshed for the new head — an unsatisfiable write (upsert correctly refuses on head mismatch). Measured 2026-12-19 on slang#10232: PR A (#15335) was opened on `fix/issue-10232`, the branch of the closed draft #14332; the fixer's review-request and report markers were refused for 15 minutes of retries; the fixer had to fall back to plain messages and Main had to dispatch the peer reviewer on its behalf. The refusal recurs on every future push to that branch for the life of the new PR.

**Escape hatch if already stuck:** the gate's own fallback (plain message without the marker) is sanctioned and does not count toward critique escalation; the orchestrator can relay the peer-review dispatch. Do not close/recreate open PRs solely to fix this — CI runs, comment threads, and the maintainer's view are worth more.

**Evidence:** shader-slang/slang#15335 vs closed #14332, 2026-12-19; dispatch rows in Orchestrator session on thread gh-issue-shader-slang/slang-10232 (fixer rows 120→135, reviewer dispatch 133).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797661288810-never-reuse-a-closed-pr-s-branch-name-for-a-new-pr.md`_
