---
type: triage
---
# Triage: shader-slang/slang#15060 — IR constant folding rounds int64 → float and double → half twice

Date: 2026-12-11 | bug | Severity: medium | Priority: P2 | Component: IR (constant folding)
Author: skiminki-nv (MEMBER, self-assigned). No labels/Type at triage time. Sub-issue of #14481 (FP-constants umbrella). No duplicate.

## What's broken

IR constant folding performs float conversions with two chained round-to-nearest-even steps instead of one,
so a folded constant can be 1 ULP off the run-time result:
- int64 (>2^53 significant bits) → float: SCCP `evalCast` widens the integer to `double` (round 1), then
  `getFloatValue` narrows to float (round 2).
- double → half/bfloat16/FloatE4M3/FloatE5M2: `getFloatValue` narrows via `(float)` (round 1) then
  `FloatToHalf`/etc (round 2). int64→half chains three roundings.
Double rounding differs from single rounding exactly when the first rounding lands on a tie of the second.

## Repro (REPRODUCED on master ea72807df, L40S, 2026-12-11)

Test: `/workspace/agent/slang/tests/compute/fp-fold-double-rounding-15060.slang` (+ `.slang.expected.txt`),
the issue's reproducer with `filecheck-buffer` swapped for an `.expected.txt` compare (local slang-test build2
has no slang-llvm ⇒ no FileCheck ⇒ `filecheck-buffer` tests silently return Ignored — verified with a
deliberately-failing CHECK that "passed"). Ran:

    ./build2/Release/bin/slang-test tests/compute/fp-fold-double-rounding-15060.slang

ACTUAL on both vk and cuda: `[1568669697, 1568669696, 15361, 15360]` — run-time outputs [0] and [2] correct
(0x5D800001, 0x3C01), folded outputs [1] and [3] wrong by 1 ULP (0x5D800000, 0x3C00). Matches the issue's
table exactly. Direct `slangc -target spirv-asm` shows the folded constants `OpConstant %uint 1568669696`
and `15360` in emitted code. llvm target unavailable locally (no slang-llvm in build2); cpu excluded per the
issue (#12042 — cpu runtime double→half also double-rounds). NOTE: build/Release binaries are 830 commits
stale and that build's slang-bootstrap segfaults on core-module regen; build2/Release is current HEAD.

## Codebase digest (file:line, master ea72807df)

- `source/slang/ir-passes/slang-ir-sccp.cpp:522-527` — `SCCPContext::evalCast` int→float fold:
  `getBuilder()->getFloatValue(type, (IRFloatingPointValue)irConstant->value.intVal)` — int64→double rounds
  above 2^53 (round 1). float→float case at :510-521 reads `value.floatVal` (double), quiets sNaN, then
  getFloatValue (round 2 for narrow results).
- `source/slang/ir/slang-ir.cpp:2567-2600` — `IRBuilder::getFloatValue`. float :2580
  `FloatBitsToDouble(DoubleToFloatBits(inValue))` = single rounding (fine). half :2583
  `HalfToFloat(FloatToHalf((float)inValue))`; E4M3 :2586; E5M2 :2589; BFloat16 :2592 — all hop through
  `(float)` ⇒ double-round. double/default :2594 stores unchanged.
- `source/core/slang-math.h` — narrowing family takes ONLY float: `FloatToHalf` :245, `FloatToBFloat16` :291
  (RNE), `FloatToFloatE4M3` :317 (RNE), `FloatToFloatE5M2` :371; only `DoubleToFloatBits` :231 is
  double-aware. No double→half/bf16/fp8 helpers exist.
- `source/core/slang-math-int-ops.h:227` / `.cpp:263-298` — `MathIntOps::convertFloatValue` is float→int
  ONLY (truncating, TargetDefined flag on overflow/NaN). No int→float helper exists. This is the natural
  home for the new int→float helper (mirrors #14833 triage conclusion).
- `source/slang/lower-to-ir/slang-lower-to-ir.cpp:6696-6699` — `visitFloatingPointLiteralExpr` also calls
  `getFloatValue(type, expr->value)` ⇒ every half/bf16/fp8 literal double-rounds too. Fixing getFloatValue
  fixes SCCP folds AND literals in one site (also covers the decimal-literal half of #12042 modulo the
  parser's decimal→double step).
- Sole IR fold engine: `tryConstantFoldInst` (sccp.cpp:2260); callers peephole (:2318), specialize
  (slang-ir-specialize.cpp:529), translate (slang-ir-translate.cpp:387) — all funnel through evalCast.
  Front-end `tryConstantFoldExpr` (slang-check-expr.cpp:2586) is integer-only; not involved.
- `IRFloatingPointValue` = `double` (slang-ir.h:1042); IRFloatLit stores every width as double (compile-time
  asserted at slang-ir.cpp:2289). Representation stays; only the narrowing must be single-rounding.
- Existing tests to extend: `tests/compute/half-constant-rounding.slang` (FloatToHalf RNE edges),
  `tests/hlsl-intrinsic/substandard-fp-folding.slang` (fp8/bf16 folds), `tests/cuda/float8-finite-literals.slang`.

## Candidate approaches

### Approach A: single-rounding conversion helpers at the two fold sites (RECOMMENDED — matches the issue's Proposed direction)
- Where: new int→float helper in `source/core/slang-math-int-ops.h/.cpp` next to `convertFloatValue` (round
  64-bit magnitude to double *to odd* at 53 bits — sticky low bit — then one RNE narrow to p ≤ 51 = single
  rounding; Figueroa 1995); new direct double→half/bf16/E4M3/E5M2 converters in `source/core/slang-math.h`
  (or equivalently double→float-to-odd then existing RNE narrow); call them from
  `slang-ir-sccp.cpp:522-527` and `slang-ir.cpp:2583-2593`.
- Behaviour delta: folded int64→float, double→{half,bf16,E4M3,E5M2} and int64→half equal the exact input
  rounded once (RNE). Narrow-type literals fixed too. Helper reports overflow (like convertFloatValue's
  TargetDefined); SCCP keeps folding overflow to ±inf — matches every measured target; warn-or-not left to
  the PR (recommend silent ±inf, status quo).
- Tradeoffs: new correctly-rounded numeric code needs careful edge handling (subnormals, ties, inf/NaN,
  overflow) + dedicated unit tests; blast radius = all folded FP constants, which is the point; normal-range
  values unchanged. ~100-150 changed lines + tests — one PR, near the stack threshold.
- Risk: moderate; self-contained helpers verifiable by exhaustive/property tests vs a reference (host
  float→half is exact per value; int64→float checkable against CUDA/Vulkan runtime as in the repro).

### Approach B: skip folding when the input is not exactly representable in the intermediate
- Where: `slang-ir-sccp.cpp:510-527` only — if int64 not exact in double, or double not exact in float,
  leave the cast unfolded (runtime cast).
- Behaviour delta: correct values via runtime cast for inexact inputs; folds retained for exact ones.
- Tradeoffs: tiny diff, no new numeric code; but folded-constant availability becomes input-dependent
  (downstream passes/emitters see runtime casts), and it CANNOT fix the literal path
  (lower-to-ir:6699 — a literal must become a constant), so double→half literals keep double-rounding.
- Risk: low code risk, partial coverage, subtle folded/not-folded inconsistency.

### Approach C: round-to-odd intermediates only (minimal-diff variant of A)
- Where: `source/core/slang-math.h` + `slang-ir.cpp:2583-2593` + `slang-ir-sccp.cpp:522-527`. double→half as
  `FloatToHalf(doubleToFloatRoundToOdd(v))` (to-odd@24 then RNE@11 = single rounding); int64→float as
  int64→double-to-odd then existing `DoubleToFloatBits` RNE.
- Behaviour delta: same as A for the fold sites; reuses existing RNE narrowing helpers.
- Tradeoffs: smallest principled diff; but to-odd helpers need the same edge-case care, and a future direct
  converter may still be wanted for clarity. Same overflow question as A.
- Risk: same class as A, slightly less code.

## Recommended path

Approach A (using the round-to-odd technique inside the new helpers), fixing both call sites:
1. `MathIntOps`: add int→float-type converter with single RNE rounding + overflow report
   (`slang-math-int-ops.h:227` area).
2. `slang-math.h`: add direct double→half/bfloat16/E4M3/E5M2 converters (RNE).
3. Wire into `evalCast` (slang-ir-sccp.cpp:522-527) and `getFloatValue` (slang-ir.cpp:2583-2593).
4. Regression test = the issue's reproducer (folded vs runtime on llvm+vk+cuda; NOT cpu — #12042), extended
   to bf16/E4M3/E5M2 and one overflow case. Existing neighbors: tests/compute/half-constant-rounding.slang,
   tests/hlsl-intrinsic/substandard-fp-folding.slang.
Size: ~100-150 non-test lines — single PR, near stack threshold; split helpers (step 1+2) from wiring
(step 3) if it grows.

**Coordination:** #14833's fix PR #14836 (DRAFT, branch fix/issue-14833) edits the same evalCast lines
(signedness of the int64 read). Land-aware sequencing needed; #15060's fix subsumes the conversion path
#14836 touches, so either rebase-aware stacking or one combined evalCast rework. The issue author states
these examples don't depend on the #14833 fix.

## Sources

- Local code read at ea72807df (paths above); repro run on L40S vk+cuda (slang-test, .expected.txt compare).
- #14481 (umbrella, OPEN; #15060 confirmed in its native sub-issue list), #14833 (OPEN, reproduced; fix PR
  #14836 DRAFT), #12042 (OPEN — cpu/emit-layer double rounding + decimal literals), #14062 / #14211 (OPEN,
  reproduced, sibling sub-issues).
- Figueroa del Cueto, "When is double rounding innocuous?" (1995) — cited by the issue; arithmetic folds
  through double are provably benign (53 ≥ 2p+2 for float/half), conversions are not.
- Prior triage memory: #12042 half double-rounding (getFloatValue float hop), #14473 folding umbrella.
