---
type: triage
title: "Triage: shader-slang/slang#14893 — SCCP divide-by-zero from an unsettled loop-carried value"
description: "Reproduced E30002 false positive; maintainer owns the fix in PR #14860, no bot fix PR requested."
tags: [slang, sccp, diagnostics, loop-carried, divide-by-zero]
---
# Triage: shader-slang/slang#14893 — IR SCCP reports divide by zero from an unsettled loop-carried value

Date: 2026-12-07T11:31:52Z | Category: bug | Severity: medium | Priority: P2 | Component: IR

## What's broken / being requested

`SCCPContext::evalInst` diagnoses E30002 as soon as the current divisor lattice is integral constant zero. During the fixed-point iteration this can be a provisional loop-entry value; processing the back edge can later widen the divisor to `Any`, but the diagnostic has already escaped. The reporter requests diagnosis only from the converged lattice. The mirror example's missing diagnostic is evidence of order dependence, not a request to diagnose run-time-only zero divisors.

## Repro

Facts, on local `master` / `origin/master` `dd5ca459a7c229bce9d1d1938ef9fafe7e484e25` (2026-12-06), after `cmake --build --preset release --target slangc` succeeded:

- False-positive source: `/workspace/agent/scratch-14893/false-divide-by-zero.slang` (the issue example verbatim).
- Mirror source: `/workspace/agent/scratch-14893/mirror-divide-by-zero.slang` (the issue snippet wrapped in the same compute entry point).
- Command shape: `/workspace/agent/slang/build/Release/bin/slangc <source> -target spirv -entry computeMain -stage compute -o <output>.spv`.
- False-positive case: FAILED with `error[E30002]: divide by zero` at `false-divide-by-zero.slang:12:33`; no SPIR-V output was produced. Reproduced.
- Mirror case: SUCCEEDED with no diagnostic and produced `mirror-divide-by-zero.spv`. Reproduced.
- This was a compile-only repro; GPU execution is not needed to establish the erroneous frontend/IR diagnostic.
- Explicit maintainer direction: reproduce and report only; do not create a fix PR. The maintainer plans to address this in PR #14860.

## Codebase digest (file:line pointers)

- `source/slang/ir-passes/slang-ir-sccp.cpp:70-96`: SCCP lattice is `None`, `Constant`, or `Any`; `Constant` means only one value has been observed so far.
- `source/slang/ir-passes/slang-ir-sccp.cpp:1143-1162`: `kIROp_Div` / `kIROp_ConstexprDiv` immediately diagnose integral constant-zero divisors and return `Any`.
- `source/slang/ir-passes/slang-ir-sccp.cpp:1164-1184`: the same immediate check covers `kIROp_FRem` / `kIROp_IRem` / `kIROp_ConstexprIRem`.
- `source/slang/ir-passes/slang-ir-sccp.cpp:1653-1745`: CFG and SSA worklists repeatedly call `updateValueForInst` until both drain.
- `source/slang/ir-passes/slang-ir-sccp.cpp:1747-1755`: convergence is established before the constant-replacement rewrite; this is the natural boundary for final-lattice diagnostic checks.
- `tests/diagnostics/sccp-div-by-zero.slang:1-18`: existing coverage requires E30002 when generic specialization produces a real constant-zero divisor; a fix must preserve this.
- Current master has no `pendingTargetDefinedReports`, `reportPendingTargetDefinedFolds`, or `tests/diagnostics/sccp-target-defined-loop-carried.slang` yet.

## Candidate approaches

### Approach A: Queue candidate reports and re-check after convergence
- Where: divide/rem cases at `slang-ir-sccp.cpp:1143-1184`; flush after the worklists drain at `1745`, before IR rewriting at `1754`.
- Behaviour delta: seeing a temporary constant zero queues the instruction; emit E30002 only if the divisor is still integral constant zero in the final lattice.
- Tradeoffs: minimal and follows the reporter's proposed E30005 pattern; needs pending-entry deduplication and correct handling of ordinary versus hoisted `constexpr*` instructions/repeated SCCP runs.
- Risk: low-to-moderate; accidentally dropping direct constant-zero diagnostics or duplicating diagnostics are the main hazards.

### Approach B: Independent post-convergence diagnostic scan
- Where: after `slang-ir-sccp.cpp:1745`, scan executable blocks and inspect divide/rem operands through `getLatticeVal`.
- Behaviour delta: removes all diagnostic side effects from `evalInst`; a separate pass over the converged state owns E30002.
- Tradeoffs: clean separation and no pending-list deduplication, but duplicates opcode/type logic and must deliberately cover global/hoisted constexpr contexts as well as function blocks.
- Risk: moderate; coverage can diverge from `evalInst`, especially for non-function scopes.

### Approach C: Diagnose in a later IR pass after SCCP
- Where: a downstream pass after SCCP constant replacement.
- Behaviour delta: SCCP stays diagnostic-free for this case and a later pass examines the transformed IR.
- Tradeoffs: avoids reporting during iteration, but SCCP's lattice is no longer available and constant replacement may erase the facts needed to distinguish provisional from final zero.
- Risk: high relative to A/B; rejected because it discards the analysis information required by the requested semantics.

## Recommended path

- Hypothesis: E30002 is emitted from a provisional `Constant(0)` before the loop back edge widens the divisor to `Any`.
- Suspected files: `source/slang/ir-passes/slang-ir-sccp.cpp:1143-1184` (early checks), `1653-1755` (convergence boundary); add loop-carried `/` and `%` diagnostics tests.
- Repro command: `/workspace/agent/slang/build/Release/bin/slangc /workspace/agent/scratch-14893/false-divide-by-zero.slang -target spirv -entry computeMain -stage compute -o /workspace/agent/scratch-14893/false-divide-by-zero.spv`.
- Recommended: Approach A — defer candidate E30002 reports, then re-check the converged divisor lattice; this most directly implements the maintainer's stated plan.
- Accept when: the false-positive `/` and analogous `%` cases compile without E30002; direct and generic-specialized constant-zero `/` and `%` still diagnose; mirror cases remain undiagnosed when the final divisor is `Any`; existing SCCP diagnostics tests pass without duplicate reports.
- Routing: parked with skiminki-nv for inclusion in PR #14860; do not dispatch slang-fixer or open another PR.
- Alternatives and risks: remain above; Approach A is a recommendation for the owning maintainer, not an implementation assignment.

## Sources

- Issue and maintainer direction: https://github.com/shader-slang/slang/issues/14893 and https://github.com/shader-slang/slang/issues/14893#issuecomment-7480012319.
- PR #14860: https://github.com/shader-slang/slang/pull/14860. At checked head `138324339532a75a8a8f40681f06d6de1e508572`, the pending-report symbols and loop-carried target-defined test named in the issue were not yet present; this is consistent with the maintainer saying they plan to address the issue there.
- Duplicate search found no exact duplicate. #13762 is a distinct, closed `[ForceUnroll]` crash in `tryConstantFoldInst`; #13986 is a distinct closed overflow crash; #14468 concerns vector/matrix folding.
- DeepWiki searches `296df8d8-bbeb-405d-a35a-466af04374bd` and `355c7e8b-797c-42b7-9675-8e34bc2cea05`: corroborated the post-convergence boundary and preservation requirements, but did not contain enough current SCCP excerpts to substantiate the planned pending-report implementation; local source and PR-head inspection supplied those facts.
