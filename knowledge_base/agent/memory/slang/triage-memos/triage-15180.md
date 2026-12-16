---
type: triage
title: "Triage: shader-slang/slang#15180 — NativeString.getLength() fails on host-callable (strlen undeclared)"
description: "host-callable emits int(strlen($0)) but SLANG_LLVM prelude (slang-llvm.h) has no strlen; fix = declare+register strlen like memcpy"
---

# Triage: shader-slang/slang#15180 — `NativeString.getLength()` does not compile for `host-callable`: `strlen` is undeclared
Date: 2026-12-15 | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (CPU/LLVM path) | Duplicate: no

## What's broken
`NativeString.getLength()` works for `-target executable` and `-target shader-dll` but fails for
`-target host-callable`: downstream slang-llvm (embedded clang, `SLANG_LLVM` defined) errors
`use of undeclared identifier 'strlen'`. Reporter: csyonghe (maintainer), found via #15114;
slang-test `cpu` target uses the same path.

## Repro (REPRODUCED on Linux, master slangc 2026.13.1-50-g3649fb982, release build)
```
RWStructuredBuffer<int> outputBuffer;
[shader("compute")][numthreads(1,1,1)]
void computeMain() { NativeString s = "hello"; outputBuffer[0] = (int)s.getLength(); }
```
`slangc repro.slang -target host-callable -entry computeMain -stage compute`
→ `llvm 21.1: repro.slang(8): error : use of undeclared identifier 'strlen'` (exit 2).
shader-dll: exit 0. (Side finding: `-target executable` fails this repro with a DIFFERENT,
unrelated error — `globalParams_0` not declared — do not conflate; separate issue if reported.)

## Codebase digest (file:line pointers)
- `source/slang/core.meta.slang:2221-2257` — `struct NativeString` (`__magic_type(NativeStringType)`).
  `getLength` (:2226-2238) gated `[require(cpp_llvm)]`, `__target_switch`:
  `case cpp: __intrinsic_asm "int(strlen($0))"` (:2230); `case llvm:` manual zero-terminated scan loop
  (:2231-2236) — the llvm case already avoids strlen by design.
- `prelude/slang-cpp-prelude.h:8-23` — `#ifdef SLANG_LLVM` → `#include "slang-llvm.h"` (strlen-less);
  `#else` → `#include <string.h>` (:22).
- `prelude/slang-llvm.h:~39` — declares only `extern "C" void* memcpy(...)`; no `strlen`.
- `prelude/slang-cpp-host-prelude.h:8-12,28` — includes `<cstring>`/`<string.h>` unconditionally
  (before its SLANG_LLVM guard) → why `executable` works.
- `source/slang/slang-emit.cpp:3394-3411` — heterogeneous (Host-style) targets get
  `slang-cpp-host-prelude`; others get `slang-cpp-prelude`. host-callable = Kernel-style CPPSource
  (`source/slang/slang-code-gen.cpp:253-267`).
- `source/slang/slang-global-session.cpp:1077-1087` — only HostCallable-kind targets prefer
  `SLANG_PASS_THROUGH_LLVM` (slang-llvm); shader-dll falls to the system C++ compiler.
- `source/slang-llvm/slang-llvm.cpp:714` — slang-llvm defines `SLANG_LLVM`; `SLANG_LLVM_FUNCS` map
  (:~360-460, memcpy/memmove/memcmp/memset) is expanded into `stdc` JITDylib symbols for linking.

## Mechanism (VERIFIED by reproduction + emitted-source inspection, not hypothesis)
host-callable → kernel-style CPPSource whose only include is `slang-cpp-prelude.h` → downstream is
slang-llvm with `SLANG_LLVM` defined → prelude takes the `slang-llvm.h` branch, which declares
`memcpy` only → the `case cpp` intrinsic emits `int(strlen($0))` → undeclared identifier.
shader-dll emits identical source but is compiled by the system gcc (no `SLANG_LLVM`) →
`<string.h>` included → works. `executable` emits Host-style source with unconditional `<cstring>`
→ works. Verified via `slangc -target cpp` dump: emitted line `int32_t _S3 = (int(strlen(("hello"))));`.

## Candidate approaches
### Approach A: complete the SLANG_LLVM stdlib surface — declare + register `strlen` (RECOMMENDED)
- Where: `prelude/slang-llvm.h:~39` (beside memcpy) + `SLANG_LLVM_FUNCS` in
  `source/slang-llvm/slang-llvm.cpp:~360-460` (+ ensure strlen declaration available there for the
  C++ host implementation).
- Behaviour delta: emitted strlen under SLANG_LLVM both compiles and JIT-links.
- Tradeoffs: keeps optimized strlen; mirrors the established memcpy/memset recipe (the
  SLANG_LLVM_FUNCS comment says it exists for "functions that cannot be implemented in the prelude
  with reasonable performance"); fixes the class (any future libc call on this path follows it).
- Risk: registration half lives in libslang-llvm.so — takes effect only when slang-llvm is
  rebuilt/released; pairing new slangc with old prebuilt slang-llvm gives undefined-symbol link error
  instead. Both halves ship in the same release cycle, so in-repo risk is low.
- Size: ~4-6 lines + test.
### Approach B: make getLength strlen-free for the cpp case
- Where: `source/slang/core.meta.slang:2230` — reuse the `case llvm` scan loop for `case cpp`
  (or unify both cases).
- Behaviour delta: no strlen reference emitted at all; host-callable fixed by slangc alone
  (core module is embedded at build), zero slang-llvm version coupling.
- Tradeoffs: O(n) hand loop replaces optimized strlen on ALL cpp-family targets incl. shader-dll;
  fixes one instance, not the class.
- Risk: low; core.meta.slang is public but this is an intrinsic-body change, not ABI.
- Size: ~5-8 lines + test.
### Ruled out: include `<string.h>` in the SLANG_LLVM branch of slang-cpp-prelude.h
- slang-llvm's embedded clang has no system headers — the hand-rolled `slang-llvm.h` exists precisely
  for that reason. This is the load-bearing constraint that rules out the "just include the header" fix.

## Recommended path
Mechanism: host-callable is the only target whose downstream (slang-llvm) defines `SLANG_LLVM`,
switching the emitted prelude to the strlen-less `slang-llvm.h` while `getLength`'s `case cpp`
still emits `strlen` (verified by reproduction + `-target cpp` source dump on master).
Recommend Approach A (declare + register strlen, memcpy recipe). Acceptance criteria: the repro
compiles with `-target host-callable`; `slang-test` cpu legs using NativeString pass; a regression
test under `tests/` (e.g. a COMPARE_COMPUTE cpu-target test calling `NativeString.getLength()`)
is added. Approach B is the fallback if the maintainer prefers zero slang-llvm release coupling.

## Sources
- Repro run on local master (see Repro); emitted-source inspection.
- DeepWiki: SLANG_LLVM_FUNCS / stdc JITDylib registration recipe
  (https://deepwiki.com/search/cf4274b7-d5ec-47a6-ad50-44ea3aebea25);
  NativeString target_switch rationale (https://deepwiki.com/search/b6f153b1-960a-4594-8745-0f635b4ce31d).
- Prior failure family: #13705 (emitted C++ referencing prelude-undefined names),
  /workspace/shared/wiki/concepts/slang-backends-cuda-cpp.md; slang-llvm prebuilt-staleness trap:
  /workspace/shared/wiki/concepts/slang-tooling-llvm-target-build.md.
