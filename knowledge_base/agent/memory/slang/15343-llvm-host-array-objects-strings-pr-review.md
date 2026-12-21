---
type: project
title: "slang#15343 — Support array objects and strings on the LLVM host targets (PR review)"
description: "Human PR (csyonghe, open, non-draft, behind) lowering RuntimeArrayObject<T>/String/collections to the LLVM host targets. Round-1 bot review POSTED 2026-12-20 09:14:28Z at head 145f2179 (review 6429367575, COMMENTED): REQUEST_CHANGES — 0 bugs, 2 carried-over gaps (module-scope String global has no LLVM-path test; String doc overpromises on LLVM kernel targets), 26 clarity items (A: 23 after parent-stack scope filter; C: 13 kept, first 3 unique posted; B/Devin skipped — 15-min timeout on the ~9.5k-line stacked diff). Side finds from this review: #15350, #15353 (both triaged + parked)."
---

**PR #15343** — "Support array objects and strings on the LLVM host targets" (csyonghe, open,
non-draft, `pr: non-breaking`, base master, head `145f21793`, mergeable_state `behind`). Stacked
over parents #15342/#15341/#15334; the diff is cumulative (~9.5k lines in the stacked view).

**Round-1 bot review — POSTED 2026-12-20 09:14:28Z (Main-verified via GraphQL; REST reviews list
did not surface it):**
- **Verdict: REQUEST_CHANGES — 0 bugs, 2 gaps, 26 clarity items** (review **6429367575**, COMMENTED,
  by nv-slang-bot). Reviewer A's raw verdict is Clean; the 2 gaps are round-2's in-scope pair carried
  per the stale-head protocol (files untouched by the ac63843→145f2179 delta, verified by direct
  greps):
  1. Module-scope `String` global has no LLVM-path test.
  2. `String` doc overpromises on LLVM kernel targets.
- **26 clarity items:** A-r3 kept 23 after applying the stacked-parent scope filter itself
  (spot-checked against `gh pr diff 15342`); C-r3 kept 13, of which the first 3 unique items are
  posted per the posting rule; 5 C items overlapped A on the same concerns/lines and were dropped as
  duplicates. Reviewer B (Devin) skipped — 15-min timeout on all three attempts (d8359d5, ac63843,
  145f2179); analysis never completes on this stacked diff.
- **Stale-head history:** full reviews at `d8359d5` (05:27Z) and `ac63843` (~07:30Z) were withheld
  because the head moved before posting. The author has since pushed 8 more commits, several visibly
  addressing round-1/round-2 findings: `ReadNone` removal moved into `insertExplicitOwnership` as
  `removeStaleReadNoneDecorations` (the r1 C001 placement ask), an `EndDeinit` comment+assert (the r1
  C002 area), the `slang-emit-c-like.cpp` stale pointer fixed, and a minimum-allocation clamp in
  `_slang_rt_alloc_array_object`.
- **Posting degradation (reviewer-noted):** `post-review.sh`'s internal `gh api .../files` flaked, so
  inline-split folded all 28 line comments into the review body as `**path:line**` sections — content
  complete, line anchoring lost (anchors were verified valid against the 145f2179 diff beforehand).
  State file written: head=145f2179, round=1, 28 open findings.
- **Top clarity items:** `elementSize` is contractually a stride but named/documented as size (with no
  size≠stride test); `EndDeinit` dereferences the now-nullable `ObjectInst.classType` with the
  invariant unstated; the `elementSize!=0` guard has no named trigger and no test.

**Side finds from this review (already recorded):** **#15350** (`__target_switch` in a class member
function ignores the inherited `cpu_host_cpp` requirement) and **#15353** (interface method call on a
value from `RuntimeArrayObject<T>.take(i)` not lowered to dynamic dispatch) — both triaged and parked
awaiting maintainer fix requests.

**State:** human PR under bot review; round-1 verdict posted. Awaiting the author's response / next
push.

**09:16Z — supervisor nudge resolved; not blocked (reviewer [Report]; Main-verified live).** Head
unchanged at `145f21793` since the 09:14:28Z posted review (PR `updated_at=09:14:28Z`); no comments
after it. The nudge's cited unanswered items all predate the review and are the author's own
activity: the 19:19–20:04Z "reviews" are csyonghe's empty-bodied self-review containers with inline
notes on his own PR, and the 17:44Z comment is his reply to CodeRabbit's second review. The 06:34Z
push is the author's own commits, which visibly address his self-review points and, convergently,
several withheld round-1/2 findings (e.g. ReadNone stripping moved into `insertExplicitOwnership`).
**Next round is dispatch-driven:** a synchronize/ready webhook or an explicit dispatch with
`MODE=github-review`; the per-PR state file supports an incremental `--since` round when the head
next moves. Nothing to resume.
