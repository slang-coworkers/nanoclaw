---
type: triage
---
# Triage: shader-slang/slang#15268 — rint() rounds ties away from zero on CUDA and CPU: the fallback's odd check is always false
Date: 2026-12-17 | bug | medium | P2 | frontend (core-module intrinsic, hlsl.meta.slang) | not a regression (fallback born broken in #4118, 2024-05-07)

## What's broken
`rint` is documented ties-to-even (hlsl.meta.slang:15888-15890) but on CUDA and CPU/C++ it
rounds ties away from zero. The shared `default:` fallback (hlsl.meta.slang:15906-15921)
tests oddness with `(nearest / T(2)) * T(2) != nearest` — always false: `nearest = round(x)`
is an integer-valued float, and divide-by-2 then multiply-by-2 is exact IEEE arithmetic for
every `nearest` reachable under the `abs(x - nearest) == T(0.5)` precondition (ties are
half-integers ≥ 0.5 in magnitude; no subnormal underflow, no precision loss). The tie
correction never runs, so `rint(x)` degenerates to `round(x)` = `::roundf` (ties away) via
`F32_round` (slang-cpp-scalar-intrinsics.h:148, slang-cuda-prelude.h:2221-2223).

## Repro (verified on master 8cbd5c05, this container)
- CPU: `slangc rint-ties.slang -target executable -o rint-ties.exe && ./rint-ties.exe`
  → rint(0.5)=1, rint(2.5)=3, rint(-0.5)=-1, rint(-2.5)=-3 (expected 0, 2, -0, -2).
- CUDA GPU (L40S): COMPARE_COMPUTE(targets=cuda) runtime test over the same 6 values
  → buffer = [1, 2, 3, 4, -1, -3]. Ties away from zero confirmed on real hardware.
- Emission: `slangc -target cuda` emits `if(!((nearest_0 / 2.0f * 2.0f) == nearest_0))` — dead branch verbatim.
- Label `reproduced` applied; Issue Type set to Bug.

## Codebase digest
- Fallback: source/slang/hlsl.meta.slang:15906-15921 (scalar), :15937-15938 (vector maps per-lane; no change needed).
- round mapping: F32_round = ::roundf — prelude/slang-cpp-scalar-intrinsics.h:148 (CPU), prelude/slang-cuda-prelude.h:2221 (CUDA); F64/F16 analogous.
- Per-target arms already correct: glsl roundEven, metal rint, spirv OpExtInst RoundEven, llvm llvm.roundeven.
- HLSL today hits the fallback and is right only by luck: HLSL round() is already ties-to-even.
- History: fallback introduced verbatim-broken in 997f040f4 "Support Metal math functions (#4118)" 2024-05-07; tie logic never touched since → long-standing bug, NOT a regression.
- Tests: no existing test feeds tie values to rint on any target (numerics/custom-floating-point.slang, numerics/interfaces-builtins.slang, metal/math-*.slang are compile-only or 0/1/-1 inputs). Template for the new runtime test: tests/hlsl-intrinsic/scalar-half.slang (`//TEST:COMPARE_COMPUTE(targets=cuda+cpu, filecheck-buffer=CHECK):`).
- Interaction: #14677 (OPEN, "Lower rint to round on HLSL") extracts this code verbatim into a shared `__rintFallback` and keeps HLSL `double` on it — the dead predicate would persist there. Fixing the predicate before/alongside #14677 is load-bearing; if #14677 lands first, the same one-line edit applies to `__rintFallback`.

## Candidate approaches
### Approach A: fix the parity/tie step in the shared fallback (RECOMMENDED)
- Where: source/slang/hlsl.meta.slang:15910-15918.
- Delta: inside the tie branch, replace the dead predicate with
  `nearest = T(2) * round(x * T(0.5));` (halving a tie is exact; keeps -0; reporter-verified:
  2.5→2, 3.5→4, -0.5→-0, -2.5→-2). Alternative working odd-test: `fmod(nearest, T(2)) != T(0)`
  followed by the existing increment/decrement — also fine, slightly less clean.
- Tradeoffs: ~2-3 changed lines; fixes the producer for the whole class of default-arm
  targets (HLSL, CPU/C++, CUDA, and any future one) at once; no prelude churn.
- Risk: none identified — ×0.5 and ×2 are exact for tie inputs; negative zero preserved.
- Root-cause fit: the wrong value is produced by this predicate; fix it where it is made.

### Approach B: native intrinsics per target
- Where: hlsl.meta.slang:15900-15905 (add `case hlsl: __intrinsic_asm "rint"`, add cpp/cuda
  arms routed to native `rintf`/`rint` via new F32_rint-style prelude helpers in
  slang-cpp-scalar-intrinsics.h + slang-cuda-prelude.h, mirroring F32_round; DeepWiki
  confirms this is the established pattern).
- Delta: better codegen (branch-free native call), matches how glsl/metal/spirv/llvm arms work.
- Tradeoffs: bigger diff (meta.slang arms + two prelude files + F16/F32/F64 variants);
  CUDA/C++ `rintf` follows the current rounding mode (ties-even under default
  FE_TONEAREST — fine, Slang exposes no rounding-mode control); interacts with #14677's
  choice of `round` for HLSL.
- Risk: leaves the (still broken) fallback as the safety net; HLSL profile support for
  `rint` needs checking (that's presumably why #14677 chose `round`).

## Recommended path
Mechanism: the always-false oddness test `(nearest / T(2)) * T(2) != nearest` in the shared
`rint` `default:` fallback never fires, so `rint` degenerates to ties-away `round`
(verified by CPU executable run + CUDA GPU runtime test on master 8cbd5c05, not hypothesis).
Fix: Approach A — replace the tie step with `nearest = T(2) * round(x * T(0.5));` in
hlsl.meta.slang:15910-15918. Approach B is a worthwhile codegen follow-up, not the fix.
Size: ~3 changed lines + one new runtime test — no stack needed.

Repro command: `slangc <file> -target executable` (CPU) / `slang-test <test> -api cuda` (GPU, values [0.5 1.5 2.5 3.5 -0.5 -2.5]).
Acceptance criteria: rint over those inputs returns [0, 2, 2, 4, -0, -2] on -cpu and -cuda;
new `COMPARE_COMPUTE(targets=cuda+cpu, filecheck-buffer=CHECK)` test pinned in tests/; note
the hlsl.meta.slang rebuild dance (cmake -E touch + generate_core_module_headers) after the edit.

## Sources
- Issue #15268 body (reporter's analysis — confirmed accurate at every point I checked).
- Local checkout 8cbd5c05: hlsl.meta.slang:15888-15940; prelude/slang-cpp-scalar-intrinsics.h:148; prelude/slang-cuda-prelude.h:2221-2249.
- #14677 diff (gh): __rintFallback extraction, verbatim broken predicate.
- git log -S: fallback born in 997f040f4 (2024-05-07), tie logic untouched since.
- DeepWiki: default-arm/prelude-helper pattern for native C library mapping (search ec280919).
- /workspace/shared wiki: CUDA/CPU share one C-family emitter; rsqrt __frcp_rn(__fsqrt_rn) precedent for native-intrinsic composition.
