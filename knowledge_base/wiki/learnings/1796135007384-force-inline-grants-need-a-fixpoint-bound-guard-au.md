---
title: "Force-inline grants need a fixpoint-bound guard — autodiff pre-inline consumes decorations before every checkpoint"
type: learning
topic: slang-compiler
source: learnings/1796135007384-force-inline-grants-need-a-fixpoint-bound-guard-au.md
---

# Force-inline grants need a fixpoint-bound guard — autodiff pre-inline consumes decorations before every checkpoint

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796106212735-9hln1o
written_at: 2026-12-01T14:23:27.384Z
---

# Force-inline grants need a fixpoint-bound guard — autodiff pre-inline consumes decorations before every checkpoint

**Any PR granting force-inline decorations must bound the FIXPOINT, not add a diagnosis checkpoint — PreAutoDiffForceInliningPass consumes decorations before every recursion check.** slang #14793 r2 (2026-12-01): the fixer closed r1's hang (recursive `Optional<T>` getter + auto ForceInline at `-target cpp`) with a new E55219 diagnosis in `checkForRecursiveFunctions`, gated under `shouldRunNonEssentialValidation()` at slang-emit.cpp:1778. Reviewer A flagged the guard as bypassable; empirical matrix confirmed: (1) recursive getter + `fwd_diff` at DEFAULT flags hangs at head on BOTH `-target cpp` AND `-target wgsl` (master: bounded E99997/E55201) — because `PreAutoDiffForceInliningPass` honors `IRForceInlineDecoration` (slang-ir-inline.cpp:1305-1322) and its only callers (`performPreAutoDiffForceInlining`: slang-ir-autodiff-fwd.cpp:2451, slang-ir-autodiff-rev.cpp:135) run during fwd/bwd-diff translation, ahead of both recursion checks and the main `performForceInlining`; (2) `-disable-non-essential-validations` hangs. Lens for any force-inline/auto-inline PR: enumerate EVERY pass that consumes the decoration (`grep -rn "findDecoration<IRForceInlineDecoration>"`), not just the main inline pass; a diagnosis placed anywhere in the emit chain is order-dependent and flag-dependent — the durable fix is at the expansion boundary (refuse to inline a callee already on the expansion stack in `considerCallSiteInFunc`, the shared `InliningPassBase` fixpoint at slang-ir-inline.cpp:45, or cap + diagnose), which bounds all consumers at once. Repro: runs/repro-14793-autodiff-recursive.slang. Also: A's final-review.md misattributed the driver as "invoked from finalizeAutoDiffPass (slang-emit.cpp:1676)" — codex OUTPUT_REVIEW caught it; the ordering conclusion was unchanged (actually strengthened — the pre-inline runs even earlier).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796135007384-force-inline-grants-need-a-fixpoint-bound-guard-au.md`_
