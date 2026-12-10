---
type: triage
title: "Triage: shader-slang/slang#14972 — NVRTC validation of neural-autodiff-constexpr-crash tests is slow"
description: CI-stability investigation; NVRTC ~90s on 48K-line unrolled neural autodiff CUDA; workaround merged in #14973
tags: [cuda, nvrtc, slang-test, neural, autodiff, ci-stability]
---

# Triage: shader-slang/slang#14972 — NVRTC validation of neural-autodiff-constexpr-crash tests is slow

Date: 2026-12-09 | Category: bug (CI perf/flake) | Severity: medium | Priority: P3 | Component: target-emit CUDA / CI
Reporter: jkwak-work (maintainer, self-assigned). Label: CI Stability (human-applied — do not touch).

## What's broken / being requested
slang-test's CUDA downstream validation (NVRTC) of `tests/bugs/neural-autodiff-constexpr-crash-full.slang`
takes ~2 min; test-server RPC timeout is 120s → flake on Linux aarch64 release runners. Workaround
(`no-downstream-validation` on both neural-autodiff-constexpr-crash tests) merged same day in PR #14973
(5725c1be). Open question: why is NVRTC slow; can Slang emit smaller code; remove the opt-out when acceptable.

## Repro (measured 2026-12-09, x86_64, NVRTC 12.6.85, checkout da542fb42 — predates #14973)
- `./build/Release/bin/slangc tests/bugs/neural-autodiff-constexpr-crash-full.slang -target cuda -experimental-feature -o full.cu`
  → **48,280 lines / 1,173,237 B, 4.7 s** emit.
- NVRTC compile of that exact source with slang's flags (`-DSLANG_CUDA_ENABLE_HALF -I/usr/local/cuda/include -std=c++17 -w -arch=compute_60`): **rc=0, 90.6 s**.
- slang-test on the full test: **1m48s total** (~103s ≈ NVRTC + overhead).
- Sibling 2-layer `neural-autodiff-constexpr-crash.slang`: 36,250 lines / 812,610 B, emit 3.0 s, NVRTC **86.5 s**.
- Prelude-only source (9,047-line `slang-cuda-prelude.h` include + trivial kernel): **0.1 s** → prelude cost is nil; PCH (#12622) can't help here.

## Codebase digest (file:line pointers)
- Test: tests/bugs/neural-autodiff-constexpr-crash-full.slang (103 lines, 4-layer MLP 2→128→128→128→3, `import slang.neural`, bwd_diff).
- Emitted-body composition: WaveTangledVector_0/_1 structs lines 76–15762; FFLayer_0 at 47249; s_apply_runWaveMLP_0 47520; __kernel__backward 48043 → ~47K of 48K lines are fully-unrolled specialized autodiff/vector code.
- slang.neural library: source/standard-modules/neural/ = 7,418 lines / 21 files, all `__include`d by neural.slang ([ExperimentalModule]).
- Opt-out mechanism: tools/slang-test/slang-test-main.cpp:73 (`no-downstream-validation`), :3825-3860 (`_shouldAddDownstreamValidationOption`, CUDA-only auto-add), :3905-3906 (application in runSimpleTest).
- Validation compile: source/slang/slang-code-gen.cpp:1277-1345 (`validateEmittedSourceWithDownstream`; compiles full emitted source to PTX, result discarded), caller :1437-1439.
- NVRTC driver: source/compiler-core/slang-nvrtc-compiler.cpp:1514 (nvrtcCompileProgram); flags at :1304-1426 (`--use_fast_math` conditional, `-DSLANG_CUDA_ENABLE_HALF`, `-I`, `-std=c++17`, `-w`, `-arch=compute_XX`); PCH `-pch` (12.8+) :1486-1492 include-form only.
- 120s timeout: test-server RPC connection timeout, tools/slang-test/test-context.h:187-200 (env override SLANG_TEST_RPC_TIMEOUT_MS).
- CI: .github/workflows/ci-slang-test.yml:225-232 + ci-slang-test-container.yml:180-187 pass `-validate-with-downstream-compiler true` only for release jobs. Enabled by #14945; NVRTC on nogpu jobs by #14961.
- Policy doc for opt-out: tools/slang-test/README.md:332-350. 6 other tests already opt out (2 with TODOs #12627, #14453).

## Candidate approaches
### Approach A: shrink emitted CUDA in slang.neural / autodiff (root cause)
- Where: source/standard-modules/neural/ (constexpr-unrolled 128-wide WaveTangledVector/FFLayer) + IR unroll/inline passes.
- Behaviour delta: smaller source → faster NVRTC for everyone.
- Tradeoffs: unrolling is by design for tensor-core MMA static shapes; a library/IR redesign; affects codegen quality for all neural users.
- Risk: high blast radius; maintainer design decision.
### Approach B: cheaper validation compile (NVRTC flags)
- Where: slang-code-gen.cpp:1277-1345 / slang-nvrtc-compiler.cpp cmdline.
- Fact: NVRTC 12.6 rejects `--optimization-level` (measured) — no -O0 path. `--split-compile=N` exists in 12.x but untested here; PCH irrelevant (prelude 0.1s).
- Tradeoffs: reduced validation coverage if semantics change; likely small win since time is in parsing/semantics of 48K lines, not opt.
- Risk: low-medium; needs measurement first.
### Approach C: accept the opt-out as long-term (status quo)
- #14973 merged; flake gone. Cost: neural CUDA output is never NVRTC-validated in CI → real NVRTC rejections could go unnoticed. README policy says remove opt-out when fixed.

## Recommended path
Park as maintainer-owned investigation (jkwak-work self-assigned). The data answers the open question:
NVRTC time ≈ linear-ish in the ~40-48K lines of unrolled autodiff code (86.5s @36K, 90.6s @48K; prelude 0.1s).
The only principled long-term fix is A (emit smaller code), a neural-library design question — not a quick fixer task.
If a cheap win is wanted, measure B's `--split-compile` before writing code. Do NOT hand to slang-fixer without a
maintainer fix request.

## Sources
- Measurements: this session (slangc Release + ctypes NVRTC 12.6.85 driver; scripts in /workspace/agent/tmp/nvrtc14972/).
- Related: #12622 (NVRTC PCH, closed), #14215 (validation feature umbrella, open), #14945 (validation default-on), #14961 (NVRTC on nogpu), #14973 (workaround, merged). No duplicates.
- Shared learnings: NVRTC PCH findings; slang never forwards -O to NVRTC; `-target ptx` = NVRTC compile check.
