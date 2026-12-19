---
type: issue-chain
title: "slang#15280 — C++ target: half unary minus + Vector<half,N> operators missing"
description: "TERMINAL 2026-12-18: maintainer PR #15281 (half unary minus + Vector<half,N> operators) MERGED 03:32:47Z and closed the issue; both repros pass on post-fix master 8cdfb6096. Postmortem rule recorded: family-completeness extras become separately-tracked follow-up candidates with their own repro evidence. Applied here: surviving Vector<half,N> operator% gap re-proven and filed as #15303 (Bug + reproduced), parked awaiting a fix request."
tags: [slang, cpp-target, half, prelude]
---

# slang#15280 — C++ target `half` prelude gaps

- **Issue:** https://github.com/shader-slang/slang/issues/15280 (author jkwak-work, no labels at filing; triager added `reproduced`)
- **Chain:** triager owns canonical thread `gh-issue-shader-slang/slang-15280`; dispatched 2026-12-17 21:00 webhook; triage memo in triager session + `/workspace/inbox/a2a-1797541698437-e1av2j/triage-15280.md`.
- **Triage verdict:** bug / medium / target-emit (cpp prelude) / P2. Software `struct half` lacks unary `-` (slang-cpp-scalar-intrinsics.h:671-741); `SLANG_FLOAT_VECTOR_OPS` only instantiated for float/double so `Vector<half,N>` has no operators (slang-cpp-types-core.h:344-372/396-407). Reproduced both on master 3e68cd487 via `-validate-with-downstream-compiler` (g++) and forced software-half path.
- **Recommended fix (A):** complete `half` in the C++ prelude — software-half `operator-()`, `SLANG_FLOAT_VECTOR_OPS(half)` / `SLANG_FLOAT_VECTOR_MOD(half)`, `_slang_fmod(half,half)`; ~15 lines, one PR. Rejected: capability-gate (B, regresses working gcc/clang scalar half), IR legalization half→float (C, numerics risk, #12042).
- **State:** parked awaiting maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`). When fixed, also remove `no-downstream-validation` from `tests/bugs/modf-int.slang` and `tests/metal/math-vector.slang`.
- **Related:** #15259 (BFloat16/8-bit floats capability gap), #15257, #12042 (half rounds twice), #10529, PR #15279 (downstream validation in slang-test).
- **Follow-up filed 2026-12-18:** #15303 (Vector<half,N> has no `operator%` — the `%` piece of fix A that #15281 did not cover). Bot-authored Terminal filing by the #15281 chain, verified on master 8cdfb6096; journaled `advisory:filed-only` in supervisor-state.json, no triage chain dispatched. When a fix request lands, it belongs with this chain (same prelude sites: `SLANG_FLOAT_VECTOR_MOD(half)`, `_slang_fmod(half,half)`).

## TERMINAL — 2026-12-18

**Postmortem processed by slang-triager; Main live-verified.** Maintainer PR **#15281** ("Add half
unary minus and Vector<half, N> operators to C++ prelude", head `c940e473c`) MERGED
2026-12-18T03:32:47Z and closed issue #15280 as completed. The landed fix matched our recommended
minimal fix verbatim; both original repros pass on post-fix master `8cdfb6096`.

**Postmortem rule (recorded in Core Memory + the scope-recommendation-to-repro lesson):**
family-completeness extras become separately-tracked follow-up candidates with their own repro
evidence, never bullets inside the recommended fix — issue closure buries bundled extras. Applied here:
the surviving `%` gap was re-proven on post-fix master (`Vector<_Float16,4>` still fails downstream with
`no match for 'operator%'`; vector FRem emits `operator%` since the scalar F16_fmod path only matches
basic types) and filed as **#15303** (Bug + `reproduced` + Type=Bug), carrying the ask to drop the two
`no-downstream-validation` opt-outs once #15279 lands. #15303 is parked awaiting a fix request; its
chain state lives in `memory/issues/15303.md`.
