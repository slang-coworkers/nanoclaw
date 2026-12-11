---
type: triage
---

# Triage: shader-slang/slang#14985 — `msad4` returns wrong values on every target except HLSL
Date: 2026-12-10 | bug | Severity: high (silent wrong values, 5 targets) | Priority: P2 | Component: frontend (core-module intrinsic body)

## What's broken
`msad4(reference, source, accum)` on all non-HLSL targets uses the Slang fallback body in
`source/slang/hlsl.meta.slang:14837-14858` (`[__readNone]`, `[require(cpp_cuda_glsl_hlsl_spirv_llvm, sm_4_0_version)]`,
`__target_switch { case hlsl: __intrinsic_asm "msad4"; default: <fallback> }`). The fallback is triply wrong:
(1) each result lane only ever sees ONE reference byte instead of summing one difference per reference byte;
(2) each `+=` statement is masked by a single reference byte (`mask.x`...) although its four lanes belong to
four different reference bytes; (3) the per-lane source "windows" all start at `bytesX.x` with stray `bytesY`
lanes — they are not the four consecutive source bytes of one alignment.
Bonus defect: the body shifts a scalar by a vector (`reference >> uint4(24,16,8,0)` at hlsl.meta.slang:14844),
which the GLSL emitter passes through verbatim → glslang rejects it, so `-emit-spirv-via-glsl` doesn't compile at all.
Wrong since introduction (2017-09-07, 14137cbd2; only mechanically rewrapped since). NOT a regression.

## Repro (confirmed on master fffbfae30, slangc 2026.13.1-50-g3649fb982)
- Executable reproducer from the issue: prints `16 12 8 4` (expected `10 10 10 10`).
- Microsoft documented example `msad4(0xA100B2C3, uint2(0xD7B0C372, 0x4F57C2A3), uint4(1,2,3,4))`: prints
  `163 441 53 149` (expected `153 6 92 113`).
- slang-test COMPARE_COMPUTE repro: FAIL on cpu and vk (first value 16 vs 10).
- GLSL emit contains scalar>>vector; `-emit-spirv-via-glsl -target spirv-asm` fails with the glslang error at
  hlsl.meta.slang(14844), exactly as the issue reports.

## Codebase digest
- `source/slang/hlsl.meta.slang:14837-14858` — the broken body (only place that needs a code change).
- Template for house style: `dot4add_u8packed` (hlsl.meta.slang:22427) — same `__target_switch` shape; its default
  unpacks via `unpackUint4x8ToUint32` (core.meta.slang:36208), the byte-extract idiom to copy. Explicit unroll,
  no loops, is the house style in these bodies.
- Scalar-by-vector shift is valid Slang (core.meta.slang:3395-3397 splat operator) but invalid GLSL — emitter
  passes it through verbatim (known gap, cf. tests/wgsl/bitshifts.slang / issue #14590). Fix idiom: splat the
  scalar first (`uint4(reference) >> uint4(...)`).
- Zero existing msad4 tests. Nearest test template: `tests/hlsl-intrinsic/dot-accumulate.slang` (COMPARE_COMPUTE,
  buffer-driven so nothing constant-folds).

## Candidate approaches
### Approach A: Vectorized rewrite of the fallback body (RECOMMENDED)
- Where: source/slang/hlsl.meta.slang:14837-14858 (default arm only).
- Shape: splat-shift byte extract into `refB` (4 ref bytes), `sx`, `sy` (8 src bytes); build the four sliding
  windows w0..w3 = (s0..s3),(s1..s4),(s2..s5),(s3..s6) by swizzle-construction; then
  `result = accum + sum_i (refB[i] != 0 ? abs(int(refB[i]) - int4(wI)) : 0)` — the mask is per-TERM scalar
  (correct per the HLSL def), each term is a 4-lane vector over result lanes.
- Behaviour delta: correct values on cpp/cuda/glsl/spirv/llvm; also fixes the spirv-via-glsl compile failure
  (no more scalar>>vector).
- Tradeoffs: ~15-20 lines; matches dot4add_u8packed house style; no new helpers needed.
- Risk: low — fallback arm only; HLSL path untouched; body is `[__readNone]` pure math.

### Approach B: Scalar per-lane unroll
- Where: same. Compute each result lane with 4 explicit scalar byte-extracts + abs (16 terms total).
- Tradeoffs: dead simple to review/verify against the HLSL def; more verbose (~30 lines); same perf class for a
  fallback. Equally correct; pick A for house-style consistency unless the fixer finds vector abs/select
  lowering issues on some target.

### Ruled out
- Emitting a native intrinsic per-target: CUDA has `__msad4`, but SPIR-V/GLSL/C++/LLVM have no equivalent; a
  correct fallback body must exist anyway, and one correct body covers every target. Minimal-edit patch of the
  current body: rejected — the window construction is wrong at its core (all windows start at bytesX.x), so
  there is no small edit; rewrite is cleaner.

## Recommended path (solution brief)
- Approach A. Files: `source/slang/hlsl.meta.slang:14837-14858` (default arm of `msad4`).
- Repro command: `./build/Release/bin/slang-test tests/hlsl-intrinsic/msad4.slang` (new test, below).
- Acceptance: (1) new `tests/hlsl-intrinsic/msad4.slang` COMPARE_COMPUTE passes on cpu+vk+dx12 (+cuda if
  available) with CHECK `10 10 10 10` for input 0x04030201 (buffer-driven, per the issue repro); add a second
  dispatch/buffer case asserting the Microsoft example `153 6 92 113`. (2) `-emit-spirv-via-glsl -target spirv`
  compiles a msad4 shader without the glslang scalar>>vector error. (3) HLSL/dx12 output unchanged.
- Size: ~15-20 changed lines + ~50-line test. Single PR, no stack.

## Sources
- Local code: hlsl.meta.slang:14837-14858 (body), 22427 (dot4add_u8packed), core.meta.slang:36208 (unpackUint4x8ToUint32),
  core.meta.slang:3395-3397 (splat shift). git: body born verbatim 14137cbd2 (2017-09-07).
- DeepWiki: __target_switch dispatch is per-overload (native case vs default fallback); no documented constraint
  on fallback bodies; scalar-by-vector shift is a known GLSL-emitter gap (tests/wgsl/bitshifts.slang, #14590).
- Shared learnings: core-intrinsic edits affect all targets (use plain Slang in the default arm; target-specific
  shapes only behind __target_switch cases); msad4's body is compiled at bootstrap (sensitive to core vector-splat
  overloads — build with fresh bootstrap after editing).
- Duplicates: none (searched "msad4", all states).
- Author: saipraveenb25 (MEMBER) — issue has an excellent reproducer, so the no-repro skip rule does not apply.
- Labels applied: `reproduced`; Issue Type set to Bug. NOT labeled regression (wrong since introduction).
