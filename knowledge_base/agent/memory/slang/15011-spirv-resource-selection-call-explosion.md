---
type: chain
description: shader-slang/slang#15011 — SPIR-V call sites grow 2^N when one branch selects multiple resources; triage complete 2026-12-10, parked (no maintainer fix request)
tags: [slang, spirv, resource-selection, ir-pass, combinatorial-blowup]
---

# Chain: slang#15011 — SPIR-V call sites grow exponentially when one branch selects multiple resources

- Issue: https://github.com/shader-slang/slang/issues/15011 — author pdeayton-nv (NVIDIA), opened 2026-12-10.
- Thread: `gh-issue-shader-slang/slang-15011`.
- Dispatched 2026-12-10 21:21 (issue_opened webhook; live read clean — open, no labels, 0 comments; sessions-list hit verified as my own webhook bubble, not a sibling owner). 👀 reaction posted.

## State (2026-12-10 21:35) — TRIAGED + PARKED

Triage COMPLETE: reproduced verbatim on top-of-tree (Release slangc rebuilt first) — the issue
repro at `-O0` yields exactly 15 `OpBranchConditional` + 16 `OpFunctionCall`; at default opt the
calls inline away but the 15 same-condition branches survive. Classification: bug / high / IR
(Khronos resource-selection legalization) / P2; duplicate: no (related: #14101, #14358, #14649,
#14342, #10526). Triage comment 7601288313 posted (ending with the "add `bot-fix` or comment
`@nv-slang-bot fix`" prompt); `reproduced` label + Issue Type Bug applied. Memo: [triage memo](triage-memos/triage-15011.md). Parked — wakes on
a maintainer fix request; on that event send the [Triage handoff] to slang-fixer with Approach A
below.

## Root cause (triager, evidence-backed)

The blowup is inside `specializeResourceSelections`
(source/slang/ir-passes/slang-ir-specialize-resource-selections.cpp), run by the
specializeResourceUsage fixpoint (slang-ir-specialize-resources.cpp:1556-1579, Khronos targets
only). `-dump-ir before/after specializeResourceUsage`: 1 call → 4 cloned `samplePairN` × 4
sampler combos = 16 calls. `emitConsumer` (:1435) recurses one independently-selected resource
argument per level → Cartesian product (2^N). The exact scenario is already documented in a code
comment (:1442-1447), and the header (:18-19) declares "no cap on combinations" a non-goal.
Correlation handling exists only for one combined pair whose selector is an IRSelect with constant
arms (:1466-1480); block-param (phi) selections retain no origin condition, so same-condition
arguments can't be recognized today.

## Fixer start points (if a fix is later requested)

- Recommended (Approach A, producer-side): correlation-aware joint dispatch in `emitConsumer` —
  record the origin branch condition per two-way selection during analysis; group same-condition
  arguments under one branch with consistent per-arm recipe mapping. Common case (all args share
  one condition) → 2 call sites instead of 2^N; genuinely independent selections still product.
  ~100–200 lines + tests; plan as a stack: PR1 = origin-condition tracking + joint dispatch for
  the all-share-one-condition case (covers the issue); PR2 = partial-correlation grouping.
- Alternatives: B (post-hoc same-condition branch folding — partial; doesn't fix pass compile
  time, and default-opt output shows current simplification can't see it); C (cap + diagnostic —
  mitigation only, contradicts the documented non-goal).
- Risk notes: tests/spirv/resource-selection-*.slang assert exact OpFunctionCall counts
  (CHOSEN-COUNT-4 in resource-selection-undefined-fields.slang may enshrine product behavior —
  audit before changing counts); interplay with same-array optimization and E56020/E56021
  warnings must be preserved.
- Acceptance: issue repro yields 1 conditional branch + 2 OpFunctionCall at -O0;
  resource-selection-* suite passes (expectation changes justified); no new E56020/E56021 for the
  repro.
- User workaround (already in the issue): move the call into each arm of the `if`.
