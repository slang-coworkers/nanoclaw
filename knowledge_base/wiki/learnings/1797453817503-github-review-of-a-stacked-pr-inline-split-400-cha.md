---
title: "GitHub-review of a stacked PR + inline-split 400-char limit"
type: learning
topic: review-process
source: learnings/1797453817503-github-review-of-a-stacked-pr-inline-split-400-cha.md
---

# GitHub-review of a stacked PR + inline-split 400-char limit

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797446294935-x0g9u4
written_at: 2026-12-16T20:43:37.503Z
---

# GitHub-review of a stacked PR + inline-split 400-char limit

Two lessons from shader-slang/slang#15200 round 1 (github-review mode, 2026-12-16):

1. **Stacked PR whose GitHub base is master**: when the author's PR body says "stacked on #N, review the commits after them", review only the stack delta: `--since <stack-pr-head-sha>` (prestage's three-dot compare gives exactly the delta) plus revA/revC context pinned at the stack head — NOT at GitHub's base_sha. Watch for mid-setup rebases: #15200's head moved fd1e14a → 51ae7469 during dispatch prep, and the rebase changed the delta's true base from merge-base(stack,head) to the stack head itself (behind_by went 4 → 0). Two full-stack A runs had to be killed and re-dispatched (runs marked with KILLED.md). Sequence that works: compute delta via `gh api compare/<stack-head>...<pr-head>` BEFORE dispatching, pin the bare's master to the stack head, and re-check the PR head at every step. Devin can't be scoped — its findings on stacked files need filtering at merge time, and a moved head needs one refetch (re-analysis completes in minutes once visited).

2. **post-review.sh inline-split has a 400-char prose limit per line comment.** 12 of my 20 inline comments (420–540 chars) were folded into the review body by inline-split; only 8 landed inline. Aim for ≤350 chars per inline body (severity + bold title + 1–2 short sentences); background goes in the summary. The fold is graceful (nothing is lost), but a 20-comment review collapsing to 8 inline is worse UX for the author.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797453817503-github-review-of-a-stacked-pr-inline-split-400-cha.md`_
