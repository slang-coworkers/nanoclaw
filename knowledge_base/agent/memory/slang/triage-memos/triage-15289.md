---
type: triage
title: "Triage: shader-slang/slang#15289 — fma vector/matrix HLSL arms emit double-only fma intrinsic"
---

# Triage: shader-slang/slang#15289 — HLSL: fma on float/half vectors and matrices emits the double-only fma intrinsic
Date: 2026-12-17 | bug | medium | P2 | core-module (intrinsic mapping, hlsl.meta.slang; surfaces on HLSL/DXC/FXC emit) | no duplicate

## What's broken / being requested
`fma`'s scalar overload type-dispatches on its HLSL arm (float/half -> `mad`, double -> `fma`, the
#2200 fix), but the vector and matrix overloads emit bare `__intrinsic_asm "fma"` for every `T`.
HLSL `fma` is defined for `double` operands only, so FXC and DXC reject `fma(float4,...)`,
`fma(half4,...)`, `fma(float2x2,...)`; slangc itself reports no error — the user sees it from the
downstream compiler. Same class as #14887 (type-blind HLSL intrinsic arm); third instance of the
family (scalar arm fixed, sibling overloads left behind).

## Repro (VERIFIED by me on master 3e68cd487 == origin/master, freshly rebuilt release slangc, 2026-12-17)
```bash
slangc fma_vec.slang -entry computeMain -stage compute -target hlsl -profile sm_6_2 -o out.hlsl
grep -n 'fma\|mad' out.hlsl
# 21:  return mad(a_0, b_0, c_0);          <- scalar float control: CORRECT
# 36:  output_0[int(0)] = fma(_S1, _S1, _S1).x;   <- float4: BUG (double-only intrinsic)
# 38:  output_0[int(2L)] = float(fma(h_0, h_0, h_0).x);  <- half4: BUG
# 39:  output_0[int(3L)] = fma(m_0, m_0, m_0)[int(0)][int(0)];  <- float2x2: BUG
# 40:  output_0[int(4L)] = float(fma(_S2, _S2, _S2).x);  <- double4: correct (fma is double-only)
```
Emission-level reproduction on Linux; no DXC/FXC in this container — downstream rejection follows
from HLSL fma's documented double-only overload set (issue reports DXC "no matching function" at
sm_6_2, FXC X3013 at sm_5_1). Repro source: the issue's example extended with scalar/half/matrix/
double controls; saved at memory/scratch/fma15289/fma_vec.slang.

## Codebase digest (file:line, all at master 3e68cd487)
- Scalar fma: source/slang/hlsl.meta.slang:12208-12232 — `case hlsl:` (12218-12222) does
  `if (__isFloat<T>() || __isHalf<T>()) return mad(a, b, c); else __intrinsic_asm "fma($0, $1, $2)";`
  — the shipped #2200 pattern this fix replicates.
- Vector fma: hlsl.meta.slang:12234-12252 — `case hlsl: __intrinsic_asm "fma";` (12242), unconditional in T. THE GAP.
- Matrix fma: hlsl.meta.slang:12254-12265 — `case hlsl: __intrinsic_asm "fma";` (12261), unconditional in T. THE GAP.
- mad float overloads: hlsl.meta.slang:13736-13787 — scalar (13739), vector (13759), matrix (13779),
  each with plain `case hlsl: __intrinsic_asm "mad"` (13746, 13764, 13883... i.e. 13746/13764/1383);
  generic over __BuiltinFloatingPointType so `mad(a,b,c)` resolves for half/float vectors and matrices.
- CoopVec fma: hlsl.meta.slang:34609-34620 — HLSL arm already uses `__intrinsic_asm "mad($0, $1, $2)"`;
  in-tree precedent that DXC accepts mad for the fma shape on HLSL.
- Autodiff: diff.meta.slang:2521-2546 — VECTOR_MATRIX_TERNARY_DIFF_IMPL(fma) recomputes via `fma`
  generically; DeepWiki found no pass depending on call-form, so routing to mad breaks nothing.
- Test opt-out: tests/metal/math-vector.slang:5-6 — `no-downstream-validation` on the HLSL line, but
  the in-repo TODO attributes it to FXC's `uint16_t` syntax error, NOT fma; the fma fix alone does
  NOT clear that TODO (the issue's "remove the option when fixed" claim is optimistic — DXC/sm_6_2
  validation of that line would pass on fma, full FXC validation still blocked by uint16_t).
- Duplicate check (gh): none. Related: #2200 (closed; scalar-only fix), #14887 (same class,
  determinant), #14451 (closed; integer mad->SPIR-V Fma), #13773 (SPIR-V fma fusion), #14984, #14567.

## Candidate approaches
### Approach A: mirror the scalar arm's type dispatch in the vector and matrix overloads (RECOMMENDED)
- Where: hlsl.meta.slang:12242 (vector) and 12261 (matrix) — replace each `__intrinsic_asm "fma";`
  with the scalar shape: `if (__isFloat<T>() || __isHalf<T>()) return mad(a, b, c); else __intrinsic_asm "fma($0, $1, $2)";`
- Behaviour delta: float/half vectors and matrices emit one vector-level `mad(a, b, c)` (HLSL mad has
  float/min-precision vector+matrix overloads — FXC and DXC accept); double keeps `fma` (valid:
  HLSL fma covers double1..double4 + double matrices). Scalar path byte-identical.
- Tradeoffs: + smallest diff (~6 lines + tests), exact precedent shipped in the scalar arm (12218-12222)
  and coopvec (34612); + keeps vector-level single intrinsic (better codegen than elementwise);
  − repeats the type test three times (A's cleanup variant below); mad may not be fused (#2200 note) —
  same tradeoff the scalar arm already accepted.
- Risk: low. Type tests inside __target_switch arms are folded when T is concrete (DeepWiki + scalar precedent).

### Approach B: delete the `case hlsl:` arms, reuse the elementwise default composition
- Where: hlsl.meta.slang:12242, 12261 — remove both hlsl cases; hlsl then falls to
  `default: VECTOR_MAP_TRINARY / MATRIX_MAP_TRINARY` -> elementwise scalar fma -> scalar arm (already
  type-dispatches). This is the issue's "apply the rule in one place": the rule lives ONLY in the scalar arm.
- Behaviour delta: float4 -> four scalar `mad` calls instead of one vector mad; double4 -> four scalar fma.
- Tradeoffs: + single source of truth for the HLSL rule (the issue's preferred framing); − worse codegen
  (elementwise calls; loses the valid vector-level double fma); − relies on default-arm composition that
  cpp/cuda already use, so it is proven, but changes emitted shape for double vectors that FXC/DXC accept today.
- Risk: low-medium — larger emitted-code delta for the double case; harder to justify as a strict improvement.

### Approach C: centralize with a shared HLSL-dispatch helper
- Where: new private generic helper (e.g. `__hlsl_fma`) called by all three overloads' hlsl arms.
- Behaviour delta: same as A; rule written once.
- Tradeoffs: + one place, no repetition; − new core-module surface for a 3-site rule; A's duplication is
  2 new copies of an 8-line in-tree idiom (copysign 9866-9903, scalar fma) — idiomatic beats abstracted here.
- Risk: low; slightly bigger diff than A for cosmetic gain.

## Recommended path
A. Mechanism (VERIFIED by the emission dump above): the vector (12242) and matrix (12261) fma
overloads' HLSL arms map every T to the bare `fma` intrinsic, which HLSL defines for double operands
only; #2200 fixed the scalar arm (12218-12222) and left the sibling overloads behind. Fix the producer
arm in-place, mirroring the shipped scalar shape. If the maintainer prefers the single-source-of-truth
framing, B or C implement the issue's "one place" suggestion; A is the minimal, precedent-exact choice.
Size: ~6 changed lines + tests — single small PR, no stack.

## Acceptance criteria
1. Repro command emits `mad` for float4/half4/float2x2 fma and `fma` for double4 on `-target hlsl`;
   on Windows, `-validate-with-downstream-compiler` passes at `-profile sm_6_2` (DXC) and sm_5_1 (FXC).
2. Regression test under tests/ (e.g. tests/hlsl-intrinsic/fma-vector.slang): filecheck that HLSL
   output has `mad(` and `HLSL-NOT: fma(` for float/half vector+matrix, and `fma(` retained for double;
   downstream-validated if the infra allows (SIMPLE + -target hlsl now validates downstream per #15059).
3. Scalar fma emission byte-identical; other targets' arms (glsl/spirv/metal/wgsl/llvm/cpp/cuda) untouched.
4. Nuance to tell the fixer: tests/metal/math-vector.slang's `no-downstream-validation` (line 6) stays
   until the separate FXC uint16_t blocker (TODO line 5) is fixed — do not remove it as part of this PR.

## Sources
- Local checkout master 3e68cd487 (= origin/master at triage), fresh `cmake --build --preset release --target slangc`.
- Emission repro + grep (this memo); issue's DXC/FXC outputs (Windows, not reproducible in container).
- DeepWiki Q1: type tests inside __target_switch arms fold when T is concrete — supported for
  vector/matrix overloads (scalar fma precedent). Q2: no compiler/AD dependency on vector/matrix fma
  call-form; in-repo evidence doesn't by itself prove FXC/DXC mad vector/matrix acceptance (relied on
  HLSL docs + coopvec/scalar precedents instead).
- Shared wiki: #14887 per-target-arm lesson; #14451 fma-family cross-target sweep methodology.
