---
type: chain
title: "slang#14832 — CPU target: 8/16-bit integer arithmetic not narrowed (PR #14835)"
description: Fixed via emitter-side narrowing casts gated to promoting targets (draft PR #14835, resting on human review)
tags: [slang, cpu-target, cuda, integer-promotion, c-like-emit, 8-bit, 16-bit]
---

# slang#14832 — 8/16-bit integer arithmetic results not narrowed in C-family emit

**TERMINAL bot-side 12-03 12:38Z** (triager [Triage Resolution] in; filed→draft-PR ≈ 2 h). Human-filed
12-03 10:28Z by **skiminki-nv** (👀 + triager dispatched at once on canonical thread
`gh-issue-shader-slang/slang-14832`). **Draft PR #14835 @ `ce36fe811`** (branch fix/issue-14832, 4 files
+132/−2) resting on human review; **ready-flip pending → weekly list** (12-07). Webhook-parked, no timer.

Issue: on cpu, `uint8_t(255)+uint8_t(1)` = 256, not 0 — the C-like emitter writes `a_0 + uint8_t(1U)`
raw and C++/CUDA integer promotion computes in `int`, so wrapping results escape the instruction's IR
type. Affects `+ - *`, `<<`, unary `- ~` on 8/16-bit ints (only when values are runtime-known — IR SCCP
folds constants correctly); `& | ^ >> / %` fit in type; 32/64-bit unaffected; GLSL/HLSL don't promote
small ints. Metal emits the same raw expressions (probably affected) but no Apple hardware to verify —
recorded as follow-up at the new virtual.

## Chain
- **Triage** (triager, 10:40Z): bug/high/P2 target-emit (CPU+CUDA C-family), reproduced on rebuilt
  master (cpu FAIL 0/510/128/-256, vk PASS). IR result type correct — pure emission gap. Approach A
  (emitter-side cast-wrap) recommended over IR-pass (processModule skips non-IRFunc bodies) and
  prelude overloads (checker intercepts builtin arith before overload resolution). Issue cmt
  7375593492; related #13989 distinct.
- **Fix** (fixer, [Fix Report] 12:36Z): new `doesTargetPromoteSmallIntArithmetic()` virtual — true
  only in CPPSourceEmitter family (CPU/CUDA/Torch); `isSmallIntArithmeticNeedingNarrowingCast()`
  (Add/Sub/Mul/Lsh/Neg/BitNot; Div/IRem excluded — signed-min/−1 is target-defined, not wrapped);
  shared `emitArithmeticExprPrefix` for binary+unary; regression test
  tests/numerics/test-14832.slang. Repro PASS cpu+cuda+vk (vk via `-render-feature int16`); emitted
  cpp/cuda narrowed (`uint8_t(a_0 + uint8_t(1U))`); mad-integer 10/10, abs-unsigned-small-int 5/5;
  wider sweep clean except 2 pre-existing GLSL fp8 failures (revert-drill-confirmed on master).
- **Review**: slang-reviewer APPROVE_WITH_NITS (0 bugs, 4 gaps), all applied without a second round at
  `ce36fe811` (review-nit commit, no force-push); codex PLAN/CODE/OUTPUT stages approve. PR mapping
  registered → webhooks route to the fixer's session.

## Side records from this chain
- **Step-9 comment-clobber incident** (repeat of #14448): the triager's edit-if-last-poster PATCH
  overwrote the fixer's fix-status comment 7376874259 (shared bot login, idfile never compared);
  restored from `userContentEdits` in ~40 s. Operator spine-fix ask posted 12-03 —
  [system/hazards.md](../system/hazards.md) has the line; patch = compare `LAST_ID` to idfile id.
- **DXC configure false alarm**: triager reported "master Linux configure broken by re-pointed DXC
  tag" — disproven (stale FetchContent clone in its build dir; master configure fine on glibc 2.36
  via the designed source-build fallback). See
  [build-host-dxc-glibc-fallback.md](build-host-dxc-glibc-fallback.md).
