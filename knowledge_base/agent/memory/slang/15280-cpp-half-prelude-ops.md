---
type: issue-chain
title: "slang#15280 — C++ target: half unary minus + Vector<half,N> operators missing"
description: "Triage complete 2026-12-17; verified repro on master 3e68cd487; recommended prelude fix (approach A); parked awaiting maintainer fix request"
tags: [slang, cpp-target, half, prelude]
---

# slang#15280 — C++ target `half` prelude gaps

- **Issue:** https://github.com/shader-slang/slang/issues/15280 (author jkwak-work, no labels at filing; triager added `reproduced`)
- **Chain:** triager owns canonical thread `gh-issue-shader-slang/slang-15280`; dispatched 2026-12-17 21:00 webhook; triage memo in triager session + `/workspace/inbox/a2a-1797541698437-e1av2j/triage-15280.md`.
- **Triage verdict:** bug / medium / target-emit (cpp prelude) / P2. Software `struct half` lacks unary `-` (slang-cpp-scalar-intrinsics.h:671-741); `SLANG_FLOAT_VECTOR_OPS` only instantiated for float/double so `Vector<half,N>` has no operators (slang-cpp-types-core.h:344-372/396-407). Reproduced both on master 3e68cd487 via `-validate-with-downstream-compiler` (g++) and forced software-half path.
- **Recommended fix (A):** complete `half` in the C++ prelude — software-half `operator-()`, `SLANG_FLOAT_VECTOR_OPS(half)` / `SLANG_FLOAT_VECTOR_MOD(half)`, `_slang_fmod(half,half)`; ~15 lines, one PR. Rejected: capability-gate (B, regresses working gcc/clang scalar half), IR legalization half→float (C, numerics risk, #12042).
- **State:** parked awaiting maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`). When fixed, also remove `no-downstream-validation` from `tests/bugs/modf-int.slang` and `tests/metal/math-vector.slang`.
- **Related:** #15259 (BFloat16/8-bit floats capability gap), #15257, #12042 (half rounds twice), #10529, PR #15279 (downstream validation in slang-test).
