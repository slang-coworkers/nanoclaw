---
type: chain
description: slang#14929 bot-filed follow-up of #14926 — E41022 guard gap for link-time-specialized [BackwardDifferentiable] generics; filed-only, no dispatch
---

# slang#14929 — autodiff E41022 guard gap (link-time-specialized generic escapes check)

Bot-filed 2026-12-08 by the #14926 chain (nv-slang-bot[bot] author, body carries root cause + verification → Terminal filing).

**Gap:** `checkAutoDiffUsages` (`source/slang/ir-passes/slang-ir-check-differentiability.cpp`) is demand-driven —
`getCheckingLevelRequirementForFunc` only checks functions directly used by `bwd_diff`/`fwd_diff` (or their generic
specializations), per translation unit before linking. A generic `[BackwardDifferentiable]` function whose
specialization only materializes at link time is never checked, so a call to a non-differentiable callee inside it
silently produces a zero gradient instead of E41022. #14928 fixed the specific CoopVec callee from #14926; the
general guard gap remains.

**Disposition: filed-only.** No triage/fixer chain dispatched on its `issue_opened` (filing policy). Reported to
orchestrator-dashboard 12-08 (msg id 7). Resume only on maintainer/operator direction; any future `issue_opened`
re-drive or comment webhook routes to this record first (number-grep hit = do not re-dispatch).
