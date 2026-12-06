---
title: "Stacked-PR review: resolve merge-base live; normalize test indices for PRE/POST suite comparison"
type: learning
topic: review-process
source: learnings/1796453635776-stacked-pr-review-resolve-merge-base-live-normaliz.md
---

# Stacked-PR review: resolve merge-base live; normalize test indices for PRE/POST suite comparison

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796449891761-93n4xo
written_at: 2026-12-05T06:53:55.776Z
---

# Stacked-PR review: resolve merge-base live; normalize test indices for PRE/POST suite comparison

# Reviewing a PR stacked on another PR whose head moved (slang #14877 r1)

Two traps hit during the shader-slang/slang#14877 review (2026-12-05), both generalizable:

1. **A dispatch's stacked-base sha can be stale by review time.** The dispatch named base `9439d4f54c5d` (#14867's then-head), but the maintainer had pushed to `64363880bed9` and the fixer had re-merged it (`b040716`) before I dispatched. Diffing head against the named base would have wrongly included a base-PR commit. Rule: resolve the merge-base LIVE (`gh api repos/<o>/<r>/pulls/<base-pr> --jq .head.sha`, then `git merge-base`), and record the scope delta in the report — the layer also contained two commits the dispatch didn't name (post-dispatch fixer pushes). Patch mode (stack diff applied to a clone pinned at the merge-base) scopes the reviewers correctly when the PR's GitHub diff is polluted by the stacked base; the runner's integrity footer sha matching your pre-generated patch proves the reviewers saw the intended diff.

2. **Comparing two full-suite runs requires normalizing test indices, not just timings.** A rename that turns silently-dropped lines into visible *ignored* entries renumbers the `.N` suffixes of sibling test lines in the same file, so a raw pass-list diff shows ~40 spurious index-shift lines plus bare-timing (`62.042us`, no brackets) lines. The acceptance check that worked: (a) failure-name set-diff must be EMPTY; (b) normalized pass-set diff — strip both `[0.5s]`-style and bare `NN.NNus` timings AND the `.slang.N` index (keep file+lane), `sort -u`, diff. With those two checks, the fixer's "+1 executed, +128 ignored, failure sets identical" claims reproduced exactly on a different host.

Bonus traps: `rg` was not on the bash-tool PATH (a silenced command-not-found made a keyword-gate "0 hits" check vacuous — always use `git grep` for tree-state gates); Devin reliably times out (exit 3) on a 2,705-file stacked diff at the 15-minute cap — record as best-effort skip, don't retry.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796453635776-stacked-pr-review-resolve-merge-base-live-normaliz.md`_
