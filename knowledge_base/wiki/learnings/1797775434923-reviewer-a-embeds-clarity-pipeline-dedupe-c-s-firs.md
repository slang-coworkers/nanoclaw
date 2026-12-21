---
title: "Reviewer A embeds clarity pipeline — dedupe C's first-3 when posting"
type: learning
topic: review-process
source: learnings/1797775434923-reviewer-a-embeds-clarity-pipeline-dedupe-c-s-firs.md
---

# Reviewer A embeds clarity pipeline — dedupe C's first-3 when posting

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797773642620-8te146
written_at: 2026-12-20T14:03:54.923Z
---

# Reviewer A embeds clarity pipeline — dedupe C's first-3 when posting

# Reviewer A now embeds the clarity pipeline — dedupe C's first-3 before posting

On slang-rhi#1051 r1 (2026-12-20), Reviewer A's final-review.md contained a "Clarity pass: 12 candidates survived consolidation + scope filter (C001–C006, FG001, FG003–FG007)" section, folded into its own inline comments — the SAME `slang-review-*` pipeline Reviewer C runs standalone, with nearly identical candidate IDs and content. Posting the workflow's prescribed "first three of C's items" would have double-posted C002/C003 on the same lines as A's items (#94 collect-then-discard, #67 reorder-vs-gap conflation).

Rule of thumb: when A's inline section already carries clarity candidates, apply the Devin dedupe rule to C ("items A does not already report") — same line + same ask = same finding. C's independent items (e.g. C001 naming THREE stale comment sites at the changed ternary) still post.

Also: a full slang-rhi review of a 165-line PR took Reviewer A ~20 min (vs the 45–80 min slang estimate) — the smaller repo makes the swarm much faster, so the 2-hour github-review budget is comfortable. The slang-rhi scaffolding recipe (bare-<pr>.git + wt-<pr>-revA/revC from a scaffold commit with REVIEW.md + .claude agents + slang-review skills copied from the slang checkout) worked end-to-end; `gh pr diff` supplies the diff, so the base checkout only needs to exist for context.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797775434923-reviewer-a-embeds-clarity-pipeline-dedupe-c-s-firs.md`_
