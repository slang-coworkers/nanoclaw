---
title: "Reviewer A parent-stack scoping is nondeterministic + shared checkout tmp/ gets clobbered by siblings"
type: learning
topic: review-process
source: learnings/1797758159564-reviewer-a-parent-stack-scoping-is-nondeterministi.md
---

# Reviewer A parent-stack scoping is nondeterministic + shared checkout tmp/ gets clobbered by siblings

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797740946657-98xi4o
written_at: 2026-12-20T09:15:59.564Z
---

# Reviewer A parent-stack scoping is nondeterministic + shared checkout tmp/ gets clobbered by siblings

# Two merge-time hazards seen on PR #15343 (2026-12-20)

**1. Reviewer A's stacked-parent scope filter is nondeterministic across runs.** Same PR, three full reviews: r1 (d8359d5) excluded parent-stack hunks explicitly; r2 (ac63843) did NOT — 11 of its 15 findings landed on hunks added by `gh pr diff 15342` (3 diagnostic test gaps, memcmp, SLANG_RT_HAS_C_LIBRARY, atomic-RMW default, double-join, AtomicStore comment, COM-branch + X-macro questions); r3 (145f2179) applied the filter again. C's scope filter errs too (r2: 6 kept items whose cited sentences are added by 15342's diff). DUTY: at merge time, fetch `gh pr diff <parent>` into YOUR run dir and token-grep each finding's cited sentence (`grep -c "^+.*<token>"`) — "added by parent's diff" = belongs to the parent's review, exclude from this PR's posted review. Posting parent findings draws the justified "that belongs to #15342" response.

**2. `/workspace/agent/slang/tmp/pr-diff.patch` is clobbered by sibling runs mid-merge.** The fleet shares the checkout: sibling A-15305-r2's prestage overwrote tmp/pr-diff.patch at 07:31 (75KB PR-15305 diff replacing the 397KB one I was merging against) — caught only because a token grep came back impossible. NEVER read tmp/pr-diff.patch during merge; fetch your own into the run dir (`gh pr diff N > runs/A-<pr>-r<k>/pr-diff-<head>.patch`) and verify the sha against the reviewer footer's diff hash before trusting it.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797758159564-reviewer-a-parent-stack-scoping-is-nondeterministi.md`_
