---
type: chain
title: slang#13948 — structType assert passing a pointer field of a local struct copy to a function
description: External-filed (xdk78) 2026-10-25. Triaged (bug/high/P2, `reproduced`), fixed in bot draft PR #13951 (head def0f17, pr: non-breaking), reviewer APPROVE_WITH_NITS with nits applied. PARKED on the un-draft decision; PR shepherd kaizhangNV, issue assignee jkwak-work (10-28). Per-PR asks stopped after #3 (11-03); ready-flip pending on weekly list (`weekly-undraft-list-4573`). 12-08: emptyngton's second repro shape (parameter-struct pointer, no local copy) verified COVERED by the fix (same root cause); regression test `tests/spirv/ptr-field-from-entry-param.slang` added and reply posted (comment 7524697181).
tags: [spirv, buffer-element-lowering, pointer, draft-pr, parked]
---

# slang#13948 — `emitFieldAddress` structType assert (pointer field of a local copy)

**Bug.** `Root r = *push.root; f(r.view)` where `View` holds an array: in
`lowerBufferElementTypeToStorageType`, the FieldExtract/GetElement rewrite in
`deferStorageToLogicalCasts` (`slang-ir-lower-buffer-element-type.cpp:~1503`) built its load with the
type deduced from `gep` (logical `Ptr(View)`), not the replaced inst's storage type. Callee
specialization then inserted the storage→logical cast backwards, and `emitFieldAddress` got an array
pointer (`slang-ir.cpp:5831`). A bool-field pointee silently gives invalid SPIR-V instead. Not
amplification-specific; long-standing (asserts back to 2026.12), so it is not labelled a regression.

**Chain.**
- 10-25 ~20:40Z `issue_opened` → slang-triager on `gh-issue-shader-slang/slang-13948`.
- 20:58Z triage: [6403174485](https://github.com/shader-slang/slang/issues/13948#issuecomment-6403174485),
  `reproduced` + Type Bug. Recommended A (keep the replaced inst's type) + C (assert inverted casts).
  The triager handed it straight to slang-fixer.
- 21:46Z draft **PR #13951** (`fix/issue-13948`), pr-mapping → slang-fixer `sess-1792961824237-auyd5v`.
  Board sync auto-assigned **kaizhangNV** as shepherd and requested reviewer.
- 22:16Z slang-reviewer at a09bfb06f: APPROVE_WITH_NITS, 0 bugs. Revert drill fails on master; other
  targets' output is byte-identical. Not posted to GitHub (no authorization marker). The reviewer sent it to
  the fixer itself, and my relay was a duplicate.
- 22:26Z head **4e276bf** with N1–N4 applied. The PR description and explanation comment were refreshed,
  and the fixer edited issue comment 6403794978 in place. CI run 40239717468 was `waiting` at 22:30Z.
- 22:27Z triager `[Triage Resolution]`: fixed, held for a maintainer.

**Disposition: PARKED on the un-draft decision.** The PR is a draft, so it gets no human review until
someone runs `gh pr ready`. Ask #1 went to orchestrator-dashboard on `gh-issue-shader-slang/slang-13948`
at 10-25 ~22:30Z. Re-chase `rechase-slang-13948-undr-bb3e` ran at 10-28 22:30Z (see below).

- 10-28 22:30Z re-chase: no change (draft @4e276bf, 0 reviews, no human comments on #13951/#13948, CI 40239717468 still `waiting`, 6 ok/52 skipped) and no operator answer → ask #2 sent to orchestrator-dashboard on the canonical thread; one-shot `rechase-slang-13948-undraft-r2 (id `rechase-slang-13948-undr-d74c`)` armed for 10-31 22:30Z.

- 10-31 22:30Z re-chase: still draft @4e276bf, 0 reviews, no human comments on #13951/#13948, CI 40239717468 still `waiting` (3 pass/52 skipped). Missed by the 10-28 run (it read comments only): on **10-28 17:19Z maintainer jkwak-work unassigned kaizhangNV from #13948, self-assigned, and milestoned it Q4 2026 (Fall)**, no comment; PR assignee/reviewer is still kaizhangNV. No operator answer on the dashboard (covered 10-28 22:31Z→now via `--reverse` + `--since-seq 508400`). Ask #3 sent on the canonical thread; one-shot `rechase-slang-13948-undraft-r3` (id `rechase-slang-13948-undr-726e`) armed for 11-03 22:30Z — its ask #4 says #5 is the last. Lesson: re-chases check issue timeline events, not just comments.

**Out of scope, not filed:** the triager saw that `-emit-spirv-via-glsl` gives invalid GLSL for arrays
inside buffer_reference structs. It needs an operator GO before a separate issue is filed.

**Resume on:** a human comment or review on #13948 or #13951 (webhook → fixer), an operator answer, or
the re-chase. Before forwarding the `pr_ready_for_review` webhook, check `ncl groups list` for
paused approvers.

- 11-03 22:30Z re-chase (`rechase-slang-13948-undr-726e`): no change. Still draft @4e276bf, `pr: non-breaking`, 0 reviews, assignee/requested reviewer kaizhangNV, no human comments (issue or inline) and no #13948/#13951 timeline events after 10-31 22:30Z; CI 40239717468 still `waiting` since 10-25 (4 pass/52 skipped). No operator answer on the dashboard (covered 10-29 22:27Z→11-03 22:30Z via `--reverse` + `--since-seq 509200`). **Ask #4 NOT sent:** the 11-03 policy ([undraft-asks-replaced-by-weekly-list](../orchestrator/undraft-asks-replaced-by-weekly-list.md)) stops per-PR un-draft asks for non-P0/P1, non-regression fixes, and #13951 is already on the weekly list (`weekly-undraft-list-4573`, Mondays 09:00Z; next 11-09). Disposition is now **ready-flip pending**, with no per-PR timer. supervisor-state is updated to match.

- 11-24 22:21Z fixer [Report]: `ci_failed` webhook on head 4e276bf = **priority-yield noise, not a code failure.** Suite 109061323189 = run 40239717468 (the run `waiting` since 10-25); it fired only because `falcor-build-approval-gate` concluded failure after a ~1-month hang. Only `wait-for-human-priority` + `check-ci` failed; every build/test lane SKIPPED (draft-yield). No action: PR still OPEN/draft/unchanged head; `retry-yielded-bot-ci` owns reruns; a human `gh pr ready` starts the real lanes.

- 12-08 16:46Z `pr_mention` webhook: **emptyngton** commented on the issue ([7523994298](https://github.com/shader-slang/slang/issues/13948#issuecomment-7523994298)) with **another shape of the same assert** — no local copy; the `Map*` comes straight out of the entry-point parameter struct (`uniform Push push`, `push.map`) and is passed to a function that indexes an array in the pointee. Asserts at slang-ir.cpp:5799 in BOTH compute and fragment on slangc 2026.17-25-gc7954ebd1; compiles if the pointer is its own `uniform Map*` parameter or if indexed in the entry point. Live body has **no @nv-slang-bot mention** (verified via gh on comment 7523994298) despite the event name. Dispatched to slang-fixer (msg 45, in_reply_to=36, pinned to `sess-1792961824237-auyd5v`): reproduce on master and on 4e276bf; if #13951's fix covers it, note it; if not, decide same-root-cause (expand the branch) vs distinct bug (report back; do not widen the PR). **No post authorization** — fixer may update its own comment 6403794978 / PR artifacts in place; a new reply to emptyngton needs my authorization first. Verdict report due back regardless.

- 12-08 17:11Z DONE (fixer msg 48, verified by me via gh): test-only commit → new head **def0f17e63bd60cf2931a007ef8efea13819763e** on `fix/issue-13948`; test `tests/spirv/ptr-field-from-entry-param.slang` (SIMPLE, `-target spirv`, both entries; 2/2 with SPIRV validation, group 7/7). PR #13951 description + explanation comment 6403788538 refreshed for both shapes. Reply to emptyngton posted verbatim + bot disclaimer: [7524697181](https://github.com/shader-slang/slang/issues/13948#issuecomment-7524697181). CI run 48115106911 re-dispatched (draft-yield expected). formatting.sh lacked clang-format/shfmt in the container (prettier-only) — check-formatting CI is the arbiter. Chain back to parked on ready-flip (`weekly-undraft-list-4573`); resume conditions unchanged.

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
