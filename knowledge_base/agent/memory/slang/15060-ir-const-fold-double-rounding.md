---
type: chain
title: "slang#15060 — IR constant folding rounds int64 → float and double → half twice (1 ULP off runtime)"
description: TRIAGED + PARKED 12-11; double-rounding in evalCast/getFloatValue confirmed on master ea72807df; parked awaiting a maintainer fix request
tags: [slang, ir, sccp, constant-folding, float-rounding, half, bug, parked]
---

# slang#15060 — IR const-fold double rounding (int64→float, double→half)

**State (2026-12-11):** TRIAGED + PARKED. Triager reproduced on master ea72807df (L40S,
vk+cuda): folded 0x5D800000/0x3C00 vs run-time 0x5D800001/0x3C01 — exactly the issue's
table. `reproduced` label + Type Bug applied; triage comment 7622353049 posted with the fix-request
call-to-action. Classification: bug / medium / IR (SCCP + IRBuilder::getFloatValue) / P2.
No duplicate — confirmed sub-issue of #14481 (FP-constants umbrella); siblings #14833
(fix PR #14836 DRAFT, same evalCast site — sequencing needed), #12042, #14062, #14211.
Author skiminki-nv (MEMBER, self-assigned — not a stand-down).

**Root cause (one line):** SCCP `evalCast` (slang-ir-sccp.cpp:522-527) widens int64→double
(round 1) then `IRBuilder::getFloatValue` (slang-ir.cpp:2567-2600) narrows (round 2);
double→half/bf16/E4M3/E5M2 narrows through `(float)` — two RNE roundings differ from one
exactly when the first lands on a tie of the second. Same getFloatValue path serves
half/bf16/fp8 literals (lower-to-ir.cpp:6699), so one fix covers folds AND literals.

**Recommended fix (Approach A, ~100-150 non-test lines):** single-rounding conversion
helpers — int→float helper next to `MathIntOps::convertFloatValue` (slang-math-int-ops.h:227)
using round-to-odd intermediate (Figueroa 1995), direct double→half/bf16/E4M3/E5M2
converters in slang-math.h — wired into both fold sites. Regression test = the issue's
reproducer on llvm+vk+cuda (NOT cpu — #12042). Full solution brief:
[triage memo](triage-memos/triage-15060.md) — ready to forward to slang-fixer.

**Local repro artifact:** `/workspace/agent/slang/tests/compute/fp-fold-double-rounding-15060.slang`
(+ `.slang.expected.txt`) in the triager's workspace; note build/Release there is 830 commits
stale — build2/Release is current HEAD.

**Wakes on:** maintainer fix request (`bot-fix` label or `@nv-slang-bot fix` comment) → send
to slang-triager on canonical thread `gh-issue-shader-slang/slang-15060` for the handoff.
