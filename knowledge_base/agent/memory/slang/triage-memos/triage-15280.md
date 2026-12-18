---
type: triage
---
# Triage: shader-slang/slang#15280 — C++ target: `half` has no unary `-` (software type), `Vector<half,N>` has no operators
Date: 2026-12-17 | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (cpp prelude)

## What's broken
`slangc -target cpp` accepts programs using scalar `half` negation and `Vector<half,N>`
arithmetic, but the emitted C++ fails to compile downstream: (1) unary `-` is missing on
the software `struct half` (the MSVC/no-native-f16 branch); (2) `Vector<half,N>` has zero
arithmetic/comparison operators on ANY compiler — `SLANG_FLOAT_VECTOR_OPS` is instantiated
only for `float`/`double`.

## Repro (VERIFIED on master 3e68cd487, fresh release build, 2026-12-17)
- vec.slang (issue repro 2): `slangc vec.slang -target cpp -entry computeMain -stage compute -validate-with-downstream-compiler -o vec.cpp` → exit 2,
  `gcc 12.2: vec.slang(8): error : no match for 'operator*' (operand types are 'Vector<_Float16, 4>' and 'Vector<_Float16, 4>')`.
- neg.slang (issue repro 1, software path simulated on Linux): emit `neg.cpp`, compile wrapper
  `#include <float.h>` (pre-include without `__STDC_WANT_IEC_60559_TYPES_EXT__` so FLT16_MIN
  stays undefined → software struct branch, exactly the MSVC configuration) → exit 2,
  `error: no match for 'operator-' (operand type is 'half')`. Matches reported MSVC C2678.

## Codebase digest (file:line)
- `half` typedef selection: prelude/slang-cpp-scalar-intrinsics.h:664-668 — `_Float16` if
  `FLT16_MIN`, `std::float16_t` if C++23, else software `struct half` :671-741 (binary ops
  :681-684, compound :685-704, comparisons :706-711 — **no unary `-`, no unary `+`**).
- Vector op macros: prelude/slang-cpp-types-core.h — `SLANG_VECTOR_UNARY_OP` :312-320,
  `SLANG_FLOAT_VECTOR_OPS` :344-355 (binary + - * /, unary -, comparisons);
  instantiations only `float` :371, `double` :372; `SLANG_FLOAT_VECTOR_MOD` :396-407
  (needs `_slang_fmod(T,T)`; overloads exist only for float/double,
  slang-cpp-scalar-intrinsics.h:1409,1413 — `F16_fmod` exists at :923).
- Why slangc accepts: `half` is a language base type with NO capability atom
  (slang-base-type-info.cpp:76; no half/f16 atom in slang-capabilities.capdef), so
  cpu_kernel_cpp/cpu_host_cpp targets grant it unconditionally. cpp emission is textual:
  slang-emit-cpp.cpp:103-104 spells `half`, :246-253 builds `Vector<half,4>`; FRem on
  scalar half → `F16_fmod` (:1969-1971), on vector types falls through to `operator%`.
  The prelude is the only owner of CPU-side operator support (CUDA precedent #13684).
- Test opt-outs: `no-downstream-validation` (kNoDownstreamValidationTestOption,
  tools/slang-test/slang-test-main.cpp:75; consumed :3777-3780, :3880-3884). In this checkout
  only tests/metal/math-vector.slang:6 carries it; SLANG_CPP_SOURCE is not yet in the
  default-add allowlist (:3800-3818) — re-check state after #15279 lands.
- Related (not duplicates): #15259 (fp8/bf16 ICE in cpp emitter), #15257 (capability
  enforcement umbrella), #12042 (half double-rounding), #10529 (cpp missing from
  `[require]` of f32tof16_), #11996 closed (half→int casts, fixed in this struct).

## Candidate approaches
### Approach A: complete `half` in the C++ prelude (RECOMMENDED)
- Where: prelude/slang-cpp-scalar-intrinsics.h (add member `half operator-() const { return half(-load()); }` in the software struct, ~after :684); prelude/slang-cpp-types-core.h (add `SLANG_FLOAT_VECTOR_OPS(half)` beside :371-372, `SLANG_FLOAT_VECTOR_MOD(half)` beside :406-407, plus 4-line `_slang_fmod(half,half)` overload in scalar-intrinsics routing through `F16_fmod`).
- Behaviour delta: scalar `-half` compiles on MSVC; `Vector<half,N>` +,-,*,/,unary -,comparisons,% compile on all compilers.
- Tradeoffs: pure prelude change, matches the file's fixed-instantiation convention (no SFINAE needed — CPU `Vector<T,N>` is a template, unlike CUDA's distinct `__half2` structs). No IR/emitter/capability changes.
- Risk: Linux CI only exercises the native `_Float16`/`float16_t` path; software-struct path needs MSVC (Windows CI) or the pre-include-`<float.h>` wrapper trick for coverage. `Vector<half,N>` % support is slightly beyond the two repros (verified: vector FRem emits `operator%`) — keep or drop per maintainer taste.
### Approach B: capability-gate `half` on the cpp target (front-end diagnostic)
- Where: capability/require machinery (core.meta.slang [require] or target check).
- Behaviour delta: early clean error instead of emitted broken C++.
- Tradeoffs: regresses scalar `half` arithmetic that works today on gcc/clang and deliberately exists in the prelude; too coarse given the prelude clearly intends to support half scalars; issue lists it only as the fallback. Risk: user backlash; conflicts with existing software-half operator work.
### Approach C: IR legalization rewriting half-vector math to float on CPU
- Where: a CPU legalize pass before emission.
- Tradeoffs: changes observable numerics (ties into #12042 double-rounding), large blast radius, duplicates what the prelude template design already provides. Not principled — prelude owns CPU operator typing (precedent #13684 for CUDA).

## Recommended path
Mechanism: the C++ prelude is the sole provider of CPU-side operator support and is missing
(1) unary minus on the software `struct half` (slang-cpp-scalar-intrinsics.h:671-741) and
(2) the `half` instantiation of the vector-operator macros (slang-cpp-types-core.h:344-372)
— verified by downstream compile of freshly emitted code on master 3e68cd487 (commands above).
Fix at the producer layer: **Approach A** — add the software-half unary minus member and
instantiate the float-vector op/mod macros for `half`. Size ~15 prelude lines + tests; one PR,
no stack.
Acceptance criteria: both issue repros pass `-validate-with-downstream-compiler` on MSVC and
gcc/clang; `no-downstream-validation` removed from tests/bugs/modf-int.slang and
tests/metal/math-vector.slang; new tests cover software-half unary minus and half-vector ops.

## Sources
- Local reads: slang-cpp-scalar-intrinsics.h, slang-cpp-types-core.h, slang-emit-cpp.cpp, slang-test-main.cpp (lines above).
- DeepWiki: half CPU support is prelude-only, no legalization exists; capability-vs-prelude boundary: fill missing C++ support when support is intended, gate only when intentionally unavailable.
- Recall: shared wiki "Slang CUDA & C++ backends codegen" (operator typing belongs in preludes, #13684); "CUDA NVRTC vs offline" (half/bf16 gating precedent).
- gh duplicate sweep 2026-12-17: no exact duplicate.
