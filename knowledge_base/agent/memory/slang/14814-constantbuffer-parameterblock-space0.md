---
type: issue-chain
title: slang#14814 — ConstantBuffer<ParameterBlock<T>> nested-group emit-at-space-0 (parked fix chain)
description: Bot Terminal filing (side-find of the #14732 fix chain); triaged with dispatch-ready fix sketch, parked pending human PR #14813
---

# slang#14814 — CB<PB<T>> nested-group space-0 layout collision

- **Bot Terminal filing 12-02** by the #14732 fix chain (side-find while working the
  ParameterBlock base-space option; repro + root cause in the issue body, master sha
  58de4a3cc2). Filed-only disposition — no triage dispatch fired on its `issue_opened`
  (#14548 self-echo precedent). Operator notified via tick-427 board.
- **Triaged later by slang-triager** with a dispatch-ready fix sketch
  (`triage-14814.md` on the triager's side): teach `applyOffsetToTypeLayout` to offset
  through `ParameterGroupTypeLayout` elements, both overloads
  (slang-type-layout.cpp:3683 / :3771). P1-candidate layout collision.
- **PARKED pending human PR #14813** (same bug area, shepherded by jkwak-work — he is both
  assignee and requested reviewer). Pre-authorized GO, twice re-armed (r1 ruling 12-09,
  discharged r2 12-16):
  1. #14813 merges → dispatch the fix chain from the sketch, rebased onto the merge.
  2. #14813 review converges with no direction on the nested-group bug → dispatch.
  3. Maintainer comment on #14814 → relay to Main immediately, NO dispatch.
  4. #8441 maintainer pickup → converge the chain family there, report before dispatch.
- **Recheck r2 (one-shot, 12-16 13:00Z):** hold stands — #14813 open, still **draft**, zero
  reviews / zero inline comments, frozen since 2026-12-02T12:50Z (14 days dormant);
  #14814 zero comments; #8441 no pickup. Verified live by Main (gh api) before ruling.
  **Operator stalled-review note sent to the dashboard (12-16, id 31)** per the r1
  ruling's new clause — one note, no recurrence. No further rechecks scheduled; resume
  triggers are organic webhooks (#14813 merge/review, #14814 comment, #8441 pickup).

## Citations
- Issue: https://github.com/shader-slang/slang/issues/14814
- Blocking PR: https://github.com/shader-slang/slang/pull/14813
- Parent chain: [14732-parameterblock-base-space-option.md](14732-parameterblock-base-space-option.md)
- r1 ruling: session sess-1796821864240-ik20hr seq 15 (12-09)
