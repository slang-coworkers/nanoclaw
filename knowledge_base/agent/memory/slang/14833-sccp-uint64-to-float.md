---
type: chain
title: "#14833 SCCP uint64→float signed misfold — FIXED via #15061 (terminal)"
description: "Issue #14833 closed by merged #15061; our draft #14836 superseded unmerged. Terminal record for number-greps."
tags: [sccp, constant-folding, integer-signedness, superseded-pr]
---

# #14833 — IR SCCP folds large uint64→float as signed (TERMINAL 2026-12-11)

**Outcome:** fixed and closed by shader-slang/slang#15061 ("Fold large uint64_t to
floating-point conversions as unsigned in IR SCCP", merged 2026-12-11T17:12:45Z), which
auto-closed issue #14833 at 17:12:46Z. Same root-cause fix as ours, kept local to the SCCP
pass (source-typed read of the IRIntLit payload) instead of our `MathIntOps::convertIntToFloatValue`
API extension.

**Our chain:** maintainer-filed (skiminki-nv, 2026-12-03) → triaged by slang-triager
(comment issuecomment-7375698584, labels `reproduced`+Bug) → slang-fixer draft PR #14836
(head bf273bc465, APPROVE_WITH_NITS, GPU-verified cpu+vk on L40S) → closed unmerged
2026-12-11, superseded by #15061. Worktree removed; fixer fixlog moved to terminal with
4 un-applied review advisories.

**Leftovers:** `fix/issue-14833` branch remains on origin carrying the 27-slot SCCP
cast-folding test (`sccp-cast-folding.slang`) — usable if the test coverage or the
generalized int→float helper is ever wanted (see #14476/#14473 folding umbrellas).

**Do not re-dispatch:** any webhook or grep hit on 14833 / 14836 / 15061 refers to this
closed chain. Verified live by Orchestrator 2026-12-11 (PR states + merge/close timestamps).
