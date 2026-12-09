---
type: triage
title: "Triage #14912 — SM 6.10 CoopMat DXIL tests and Vulkan Reduce2x2"
description: "Initialize the HLSL GetLength temporary; use the small 32x32 Reduce2x2 test reshape unless the existing shape-gate PR is preferred"
tags: [hlsl, dxil, vulkan, cooperative-matrix, test-infra, triage]
---
# Triage: shader-slang/slang#14912 — Re-enable four disabled SM 6.10 cooperative matrix DXIL tests and fix reduce.slang.3 (vk)
Date: 2026-12-08T02:49:26Z | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (HLSL) + CI (Vulkan test)

## What's broken / being requested
1. Four SM 6.10 DXIL compile variants are disabled because Slang's HLSL makes DXC's
   `dx.op.linAlgMatrixLength` consume an `undef` cooperative-matrix value. Re-enable
   `comparison.slang.1`, `length.slang.2`, `mod.slang.2`, and `mod1.slang.2` after fixing the producer.
2. `reduce.slang.3 (vk)` declares the 8x8 half subgroup accumulator result of `Reduce2x2`; affected
   devices expose neither that fixed shape nor fine enough flexible-dimension granularity. Make the
   subtest device-valid while preserving useful reduction coverage.
Duplicate: the Vulkan half is the same problem as #14684, which already has open draft PR #14685.
The DXIL half has no duplicate found. PR #14899 is still open; its current head leaves these four
DXIL lines disabled, so this fix can remain based on master and rebase after that PR.

## Repro and verification in this pass
- Rebuilt `slangc` and `slang-test` successfully at HEAD `0a1cba04e3f0fdec1fd2ee7c252f66e3a21f123b`
  on 2026-12-08T01:47:00Z before testing.
- All four direct DXIL invocations stopped before DXC with `failed to load downstream compiler 'dxc'`
  / `dxil library not found` (exit 2). This is an environment limitation, NOT a reproduction of the
  reported validator error; no `reproduced` label was applied.
- Current-HLSL generation was confirmed directly for all four tests. `length.slang:30` emits an
  uninitialized matrix followed by `_S1.Length()`. The other tests reach the same static helper from
  `hlsl.meta.slang:32342`, `:32358`, `:32373`, and `:32392`; generated comparison/mod functions also
  contain `_S2.Length()` / `_S3.Length()` on default-constructed matrices.
- `./build/Release/bin/slang-test tests/cooperative-matrix/reduce.slang` passed 4/4 on this L40S
  (12 ignored), including `.3 (vk)`, without validation layers engaged. This does not refute the
  report: #14684's prior L40S reproduction proved the exact VUID with a real validation layer and
  showed that layers-off passes. No new `reproduced`/`not reproduced` label is warranted here.
- Issue Type was blank and has been set to `Bug`. Existing human `bug` label was left untouched;
  there is no confirmed regression indicator.

## Codebase digest (file:line pointers)
- `source/slang/hlsl.meta.slang:30570-30584`: instance `getCount()` uses HLSL `__intrinsic_asm ".Length"`.
- `source/slang/hlsl.meta.slang:30637-30653`: static `GetLength()` shares HLSL/CUDA cases and executes
  `This tmp; return tmp.getCount();`; this is the producer of the uninitialized HLSL receiver.
- `source/slang/hlsl.meta.slang:30331-30345`, `:30383-30420`: scalar construction and `clear()` already
  provide a real initialization path; HLSL fill emits `$0 = $0.Splat($1)`.
- `source/slang/hlsl.meta.slang:32339-32404`: modulo and comparison loops call static `GetLength()`.
- `tests/cooperative-matrix/{comparison,length,mod,mod1}.slang`: disabled DXIL directives are at
  lines 3, 4, 4, and 4 respectively. The `-DBAB` mod/mod1 lines do not exercise the separate unsupported
  structured-buffer Store overload, so E36107 is out of scope here.
- `source/slang/hlsl.meta.slang:30778-30790`: `Reduce2x2` returns `CoopMat<T,S,M/2,N/2,Accumulator>`
  through `OpCooperativeMatrixReduceNV`; there is no compiler-time device-shape knowledge to fix.
- `tests/cooperative-matrix/reduce.slang:45-56`: TEST_MODE=3 loads 16x16 and therefore declares 8x8.
  Its input has only 256 halves and load/store share stride 16; a 32x32 reshape must enlarge the input
  and use load stride 32 while retaining output stride 16 (the 16x16 result still fits 256 halves).
- `tests/expected-failure-github.txt:22-27`: the reduce VVL failure is currently expected and points
  to #14684; remove this entry when the fixed test is valid.
- `external/slang-rhi/include/slang-rhi.h:2622-2632`, `:4159-4162`: shape descriptor and query API.
- `external/slang-rhi/src/vulkan/vk-device.cpp:2543-2700`: query checks fixed and flexible properties;
  flexible shapes must meet or exceed and be multiples of M/N/K granularity.
- `tools/render-test/options.cpp:140-159` and `render-test-main.cpp:2158-2165`: current harness supports
  named feature gates only, returning `SLANG_E_NOT_AVAILABLE` to skip; no shape gate exists on master.

## Candidate approaches
### Approach A: initialize the HLSL GetLength receiver (recommended for DXIL)
- Where: `source/slang/hlsl.meta.slang:30643-30646`.
- Behaviour delta: construct/fill the temporary (for example `This tmp = This(T(0));`) before
  `tmp.getCount()`, splitting HLSL from CUDA if avoiding an unnecessary CUDA change. Every static
  GetLength caller receives a defined matrix operand instead of `undef`.
- Tradeoffs: one central core-module change; no emitter/IR redesign and no hard-coded length formula.
  A splat may add setup instructions until downstream optimization, so inspect DXIL as well as compile
  success. Do not also initialize modulo's `ret` unless DXC proves a second error after this fix.
- Risk: low; the change directly removes the invalid uninitialized read, but DXC validation is still
  required to prove no cascading uninitialized-value diagnostic remains.

### Approach B: use an existing instance receiver in arithmetic/comparison loops
- Where: `source/slang/hlsl.meta.slang:32339-32404` and static `GetLength()` at `:30639`.
- Behaviour delta: HLSL loops could call `this.getCount()` instead of manufacturing a temporary.
- Tradeoffs: avoids temporaries in these callers, but standalone `CoopMat<...>.GetLength()` still needs
  Approach A or a new type-only form. Repeating target switches across loops increases blast radius.
- Risk: medium as a standalone fix because it leaves `length.slang` broken; useful only as a later cleanup.

### Approach C: add a type-only HLSL Length intrinsic/emitter path
- Where: new intrinsic handling plus HLSL emission, rather than the current meta-source receiver form.
- Behaviour delta: emit a type-qualified query without any matrix value.
- Tradeoffs: potentially cleanest generated code, but neither local source nor DeepWiki establishes a
  DXC-supported static/type-qualified `Length()` API. Slang must not replace this with `M*N` or subgroup
  size because per-thread length is implementation-dependent.
- Risk: high/unproven; ruled out until DXC documents and accepts such an API.

### Approach D: reshape Reduce2x2 test to 32x32 -> 16x16 (recommended for #14912 Vulkan)
- Where: `tests/cooperative-matrix/reduce.slang:24-25`, `:45-56`; remove
  `tests/expected-failure-github.txt:22-27`.
- Behaviour delta: only TEST_MODE=3 loads a 32x32 input with stride 32 and stores its 16x16 result with
  stride 16; input storage grows to 1024 halves. Affected devices whose flexible granularity is 16
  can represent both 32x32 and 16x16, while the same 2x2 reduction and expected 3/7/11/15 values remain.
- Tradeoffs: smallest test-only change and no harness API. It no longer covers an 8x8 result and may
  skip on a hypothetical reductions-capable device that cannot represent 32x32; it must not be applied
  uniformly to TEST_MODE=0-2.
- Risk: low on the reported devices; buffer size/stride mistakes are the main implementation hazard.

### Approach E: reuse the existing per-shape render-test gate
- Where: open draft PR #14685 (head `7c910beff2b9969b5eef32981ca717de78f1d957`), which adds
  `-require-coopmat-shape`, queries `IDevice::isCooperativeMatrixSupported`, and gates both input/result.
- Behaviour delta: `.3` skips only where 8x8 is unsupported and still executes 8x8 where supported.
- Tradeoffs: most faithful runtime coverage and already implemented, but adds 326 lines across 8 files;
  the draft is old, dirty/conflicted, and has no human review. Rebasing it also requires removing the
  new expected-failure entry. Do not open a second implementation of the same gate.
- Risk: medium integration/coordination risk; conservative K matching can skip some otherwise usable devices.

## Recommended path
1. DXIL: initialize only the HLSL `GetLength()` temporary at `source/slang/hlsl.meta.slang:30643-30646`;
   re-enable the four existing `DISABLE_TEST:SIMPLE(filecheck=DXIL)` directives. Leave CUDA unchanged.
2. Vulkan judgment call: use the issue-endorsed 32x32 TEST_MODE=3 reshape for this small follow-up,
   with a 1024-half input, load stride 32, and output stride 16; remove the expected-failure entry.
3. Existing draft #14685 already owns the alternative per-shape gate for #14684. Do not duplicate that
   gate; parent/maintainer can later prefer/rebase it and discard the reshape without blocking this fix.
4. Repro: `build/Release/bin/slang-test tests/cooperative-matrix/comparison.slang tests/cooperative-matrix/length.slang tests/cooperative-matrix/mod.slang tests/cooperative-matrix/mod1.slang`
   using DXC 1.10.2611, with no `tests/require-sm80.txt` skip list.
5. Repro: `build/Release/bin/slang-test tests/cooperative-matrix/reduce.slang -enable-debug-layers true`
   on an affected reductions-capable Vulkan device, confirming the layer actually loaded.
6. Accept when all four DXIL variants compile, the four reduce variants pass (or the documented shape
   gate skips only unsupported 8x8), the expected-failure entry is gone, and no structured-buffer Store
   scope expansion is needed. If DXC next diagnoses modulo's `ret`, fix that producer only with the new
   failing evidence.
7. Maintainer direction (skallweitNV, comment 7510526471): new DXC has built-in `<dx/linalg.h>`;
   acceptance must include a no-`-I` DXC 1.10.2611 compile and must not treat an `-I`-dependent pass as
   proof of the built-in-header path. Older-DXC compatibility remains #14899 scope.

## Sources
- Local source and generated-HLSL inspection at HEAD `0a1cba04e3f0fdec1fd2ee7c252f66e3a21f123b`.
- Prior reproduction and solution history: #14684 comments 7056193274 and 7057711353;
  `/workspace/agent/memory/issues/triage-14684.md`.
- Existing alternative implementation: draft PR #14685 and its explanation comment 7057493671.
- Maintainer direction: [skallweitNV comment 7510526471](https://github.com/shader-slang/slang/issues/14912#issuecomment-7510526471) — new DXC builds in `<dx/linalg.h>` and needs no `-I` argument.
- PR #14899 and correction comment 7499596309 establish the four-test DXIL context.
- DeepWiki Q&A: no evidenced type-only HLSL receiver-free Length mechanism; Splat/fill is the established
  object-initialization path. Reduce2x2 shape support remains runtime/device-specific; the existing
  feature gate alone is insufficient.
- Shared recall: `/workspace/shared/wiki/learnings/1795230053647-vulkan-validation-layer-repro-on-the-l40s-wire-the.md`;
  `/workspace/shared/wiki/learnings/1783725139961-slang-12059-hlsl-coopmat-fill-splat-dot-form-intri.md`.
