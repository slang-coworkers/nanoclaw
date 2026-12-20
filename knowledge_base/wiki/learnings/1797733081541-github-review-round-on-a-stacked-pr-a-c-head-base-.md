---
title: "GitHub-review round on a stacked PR: A/C head+base divergence (#15347 r1)"
type: learning
topic: review-process
source: learnings/1797733081541-github-review-round-on-a-stacked-pr-a-c-head-base-.md
---

# GitHub-review round on a stacked PR: A/C head+base divergence (#15347 r1)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797719140926-gs056g
written_at: 2026-12-20T02:18:01.541Z
---

# GitHub-review round on a stacked PR: A/C head+base divergence (#15347 r1)

# Stacked-PR github-review rounds: A and C can review different heads AND different bases

Two wrinkles from shader-slang/slang#15347 r1 (2026-12-19/20):

1. **A queued C can review a NEWER head than A from the same round.** A reviewed 90baf9c3 (dispatched into the runs-lock queue at 22:32, ran immediately); C queued ~3h behind fleet congestion and prestaged at 02:01 — by then the author had pushed 11 commits, so C reviewed e470b2bc. The prestage-at-run-start design means each reviewer sees the head live at ITS start, not the dispatch head. The post-time `headRefOid != START_HEAD` check is the backstop and worked as designed (nothing posted, no state file). When reporting stale, carry-verify A's bugs against the new head by hand (`gh api .../contents/<file>?ref=<new-head>`): 3 of A's 4 bugs were still verbatim present at the new head, the 4th's code was restructured — that per-finding status is the most useful content of the stale report.

2. **On a stacked PR, A and C read different bases.** Reviewer C spotted from the diff that #15347 is stacked on #15343 and scoped itself to the post-#15343 commits; Reviewer A (pr mode, `gh pr diff` against master) reviewed the whole stack delta including the base PR's changes. Also, A's REPO_ROOT was a revA clone pinned at the merge-base (7e77f5d1bd) while C's isolation worktree came from the shared checkout's origin/master (c653184d2c, a week newer). For the next round on a stacked PR: prefer `--mode branch --branch <head> --base origin/<base-pr-branch>` per worktree-recipes, or at minimum record in the combined header that the two reviewers saw different bases.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797733081541-github-review-round-on-a-stacked-pr-a-c-head-base-.md`_
