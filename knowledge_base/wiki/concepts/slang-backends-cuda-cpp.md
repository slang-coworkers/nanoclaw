---
title: "Slang CUDA & CPU/C++ Backends: C-Family Emitter Codegen"
type: concept
group: slang-backends
tags: [cuda, cpp, c-family-emitter, swizzle, float3, codegen-perf, nvrtc, slang-12073, ldg, immutable-load, vectorized-load, static-const, nan, bit-cast, restrict, ImmutablePtr, ldg-pointer]
source_count: 40
---

# Slang CUDA & CPU/C++ Backends: C-Family Emitter Codegen

CUDA and CPU/C++ share one code path — `CPPSourceEmitter` (`source/slang/slang-emit-cpp.cpp`), inherited by `CUDASourceEmitter` (`slang-emit-cuda.h:44`). This "C-family emitter" is distinct from the SPIR-V/HLSL paths; its lowering choices produce target asymmetries, including a real perf bug.

## TL;DR

- **CUDA and CPU/C++ are one emitter (`CPPSourceEmitter`); a C-family emit bug is never CUDA-only** — scope findings to both.
- **A multi-component swizzle READ re-emits a folded base once per component** (`float3{ b.x, b.y, b.z }`); the swizzle is ONE IR use → N textual references, so the fold guard misses it. Only a non-trivial folded base (texture fetch, helper call, `saturate`) is slow; values are always correct.
- **Confirm GPU-free by counting occurrences:** emit `-target cuda`/`cpp`, `grep -o tex2Dfetch | wc -l` (`grep -c` says 1); `SLANGPY_PRINT_GENERATED_SHADERS=1` dumps the wrapper, not emitted CUDA. **Workaround:** bind the fetch to a named local; `float4(shade(uv).rgb, a)` calls `shade` 3×.
- **SlangPy does not vendor Slang** — a CUDA vector-math bug in user `.slang` is upstream `shader-slang/slang`.
- **`-target cpp` layout is C natural alignment (`CPULayoutRulesImpl`)**; GPU-shared structs need `-fvk-use-c-layout`.
- **`export` roots against DCE; `public` doesn't** (`getHLSLExports()` checks `HLSLExportDecoration`, never `KeepAlive`). `-dump-ir`: "appears once then vanishes" = link drop; "persists to final module" = emit-filter drop.
- **`-target hpp` on a `__extern_cpp` compute entrypoint emits wrapper BODIES** calling an absent workhorse; prototypes only when `shouldEmitOnlyHeader()`.
- **`-target cuh` exports only `__extern_cpp` globals and `[CudaKernel]` functions;** `[shader]` EPs get no prototype, and their `IRFuncType` stayed stale after varying legalization until PR #14197's `fixUpFuncType`. A stale type keeps dead types alive through DCE; prove IR producer fixes neutral via whole-corpus before/after diff.
- **An unused global of a resource type with no CPU prelude struct breaks `host-callable`;** `GlobalParams` fields are never DCE'd — add a correctly sized prelude type.
- **`-capability cuda_sm_NN` is not an arch selector** (atoms 1_0–9_0, a max() floor); post-#13286 an explicit `-Xnvrtc -arch` skips every SM-minimum check; NVRTC's floor is `compute_75` on 12.8+, so CI (CUDA 13.0.1) can't observe an SM raise below 7.5.
- **A green SPIR-V/HLSL run does not clear CUDA for a param-passing change** — groupshared-by-ref breaks `getSharedBaseAddr`'s `($0).m_data`; the sm80 neural/cooperative-matrix jobs are the canary.
- **Case-less `__target_switch` → silent empty kernel (PTX `ret;`, exit 0); case-present + un-instantiated prelude template → loud NVRTC "referenced but not defined".** Don't dedup them.
- **Use `$TR` when an intrinsic needs the result type;** `$T<n>` unwraps a texture's element type. **`$N` reads the call's args (guarded, E99997); `$[N]` reads the carrier's own operands (unguarded, SIGSEGV).**
- **`precise` on a local leaks to all four C-like targets** (shared `emitTempModifiers`); gate at emit.
- **Before narrowing a guard called too broad, check whether the extra inputs are also broken** (half3 texture `Load` is too).
- **One CUDA-illegal EP sinks its clean siblings** — wrap in `#ifndef __TARGET_CUDA__`; never guard structured/byte-address buffers.
- **A `-target ptx` test is an NVRTC compile check, not a GPU run** (containers have an L40S anyway; `nvidia-smi -L`).
- **Editing `hlsl.meta.slang` requires the core-module-header regen** before `slangc` sees the change.
- **Templated CUDA vector operators must be SFINAE-gated** to registered vector types; keep `__half2` intrinsics as non-template overloads. Verify with `nvcc -std=c++17`.
- **CPU/CUDA operator typing belongs in the preludes, not IR casts** (#13684).
- **`_slang_select(c, p, nullptr)` can't deduce `T`** — emit `_slang_select<T>` from the IR result type for scalar conditions (#14059); the void null `PtrLit` is type-erased and shared.
- **Bit-exact CUDA NaN/Inf needs `__builtin_bit_cast(float, 0x...U)`;** `U32_asfloat`/`slang_bit_cast`/`SLANG_INFINITY` aren't constant expressions. `asfloat(lit)` keeps its bits (SCCP doesn't fold it); `bit_cast` folds and loses them; SCCP's NaN takes the host's sign.
- **`__exp2f` does not exist** — F32 exp2 stays precise under `-fp-mode fast`.
- **`-fp-mode precise` never affects intrinsic selection on any target** (contraction/downstream flags only). rsqrt is not in the fast-math gated set: CUDA `F32_rsqrt` is unconditional `::rsqrtf`, no `__frsqrt_rn` — compose `__frcp_rn(__fsqrt_rn(f))` (#14587).
- **The cpp emitter emits all globals — including the `_init()` functions for non-constant initializers — BEFORE all function definitions**; initializer callees must be forward-declared first (PR #14584 pattern).
- **nvcc never merges scalar `__ldg` into wide loads, even with `__builtin_assume_aligned`;** a wide read-only-cached load must be emitted as vector-chunk `__ldg((const uint4*)p)`.
- **For `__restrict__` on read-only CUDA, point users at `ImmutablePtr<T>`** (lowers to `__ldg`, same SASS and time); the real gap is non-overlapping read-write buffers.

## The float3/swizzle-base re-evaluation perf bug (slang#12073, from slangpy#1059)

**Symptom:** a hot loop reading `.rgb`/`.xyz` runs ~3× slower on CUDA (2.87×, L40S/NVRTC 13) than a whole `float4` or named scalars; Vulkan/D3D12 show no penalty.

**Root cause.** `CPPSourceEmitter`'s `kIROp_Swizzle` handler (`slang-emit-cpp.cpp:1642-1719`) lowers a multi-component READ to `float3{ base.x, base.y, base.z }`, calling `emitOperand(getBase())` per component. When `shouldFoldInstIntoUseSites` (`slang-emit-clike.cpp:1685-1687`) folds the base into its use it is duplicated N×; the guard refuses only on >1 IR uses. Fetch counts: `f4_all`=1, `f3_loop`=**3**, `f3_epi`=1 (the `.rgb`-of-a-local control) — only a non-trivial folded base is slow: [re-evaluation, not layout](../learnings/1783910857099-float3-vec3-cuda-slowdown-is-swizzle-base-re-evalu.md). SPIR-V (`OpVectorShuffle`) and HLSL (`.xyz`) evaluate once.

**Fix (draft PR #12078).** The `shouldFoldInstIntoUseSites` override (`slang-emit-cpp.cpp:1931-1970`) already refuses to fold a vector/matrix used by a reshape/cast; the fix adds `IRSwizzle` users with `getElementCount() > 1`, making the base a temp (`f3_loop` → 1 fetch). **Workaround:** `float4 s = tex[q];` then `s.r/s.g/s.b`; `v.a = a; dst[tid] = v;` — no constructor-swizzle.

**Superseded:** the first triage blamed `float3`'s 12/4 layout and called it CUDA-only; emitted-`.cu` inspection on CUDA **and** C++ plus `f3_epi` falsified both. Its ownership rule stands (SlangPy doesn't vendor Slang). Confirm via occurrence counts in emitted code (`slangc -target cuda -entry <e> -stage compute -o k.cu`) before recording a mechanism. Unrelated to Metal #10031 packed-vec3.

## Read-only loads: `__ldg` / `ImmutablePtr` / `__restrict__` (#13877, #14138, #14144)

**nvcc never merges scalar `__ldg` into wide loads.** For a 32-byte, 16-aligned `{ float[3], uint[3], float[2] }` from immutable memory, Slang emits one `__ldg` per field (nvcc 12.6, `-O3`, sm_89):

| Emitted form | Result |
|---|---|
| Scalar `__ldg` per field + `__builtin_assume_aligned(p,16)` | 8× `ld.global.nc` / `LDG.E.CONSTANT` |
| Plain struct copy via `const T* __restrict__`, same hint | 2× `LDG.E.128`, but `.nc`/`.CONSTANT` lost |
| Plain struct copy, no hint | 8× `LDG.E.CONSTANT` |
| Explicit `__ldg((const uint4*)p)` / `(const float4*)` chunks | 2× `ld.global.nc.v4` / `LDG.E.128.CONSTANT` |

Honoring `IRAlignedAttr` in `emitImmutableLoad` (`slang-ir-cuda-immutable-load.cpp`) means widest aligned vector-chunk `__ldg` + bit-cast reassembly; on master CUDA ignores `IRAlignedAttr` (only SPIR-V and LLVM use it). The per-element split comes from `deferBufferLoad`, `createLoadFuncForType` (`slang-ir-cuda-immutable-load.cpp:107`) and `createArrayUnpackFunc`. SASS check: `nvcc -cubin -arch=sm_89 -O3 -I<slang>/prelude x.cu && cuobjdump -sass x.cubin | grep -oE 'LDG[.A-Z0-9]*' | sort | uniq -c`. The `__constant__` launch-parameter guard is on [[wiki/concepts/misc-f0909b5-cuda-codegen-triage.md]].

**`ImmutablePtr<T>` already gives `__restrict__` SASS (#14138).** Slang emits no `__restrict__`: the declarator prints a bare `*`, `restrict` on a pointer param is E31206 (TextureType-only gate, `slang-check-decl.cpp:15166`), and `[vk_restrict_pointer]`/`[vk_aliased_pointer]` lack `__attributeTarget` (E31002, inert); LLVM sets `noalias` only on out/borrow params. On the L40S (nvcc 12.6, sm_89) a 57-float record copy took 2.08 ms; a hand `__restrict__` and `uniform ImmutablePtr<Rec>` each gave `LDG.E.CONSTANT` at 1.54 ms (also via NVRTC `-target ptx`). The real gap is non-overlapping read-write buffers.

**Pointer values never get `__ldg`; `.CONSTANT` is not a speedup by default (#14144).** `createLoadFuncForType` (`:107-297`) has no `kIROp_PtrType` case, and struct/array cases are all-or-nothing (:285-289), so one pointer field cancels `__ldg` for the whole struct. Hand-patching `slang_bit_cast<float*>(__ldg((const unsigned long long*)&p))` gives `LDG.E.64.CONSTANT`, but a pointer-chase on the L40S was not faster (measured load-only and with-stores) — measure before selling `__ldg` coverage as perf. Separately, a top-level `ImmutablePtr<float3x3>`/`StructuredBuffer<float3x3>` load misses `__ldg`: `lowerBufferElementTypeToStorageType` wraps it in a `[ForceInline] unpackStorage(RefParam)`, and `lowerImmutableBufferLoadForCUDA` (`slang-emit.cpp:2721`) runs before `performForceInlining` (:2724); nested matrices are fine. Recipe: `-dump-ir-before lowerImmutableBufferLoadForCUDA`, `nvcc -cubin -arch=sm_89`, `cuobjdump -sass | grep LDG` / `-res-usage`, timing via a driver-API host.

## CPU/C++ host targets: layout, `export` rooting, `hpp`/`cuh` (#9401/#9403, #14033)

`-target cpp` uses `CPULayoutRulesImpl` natural alignment; a struct also backing a GPU buffer needs `-fvk-use-c-layout`.

**Module-scope `var`+`store` is out-of-contract IR.** Passes that rewrite call sites with `builder.setInsertBefore(call)` (e.g. `transformByValueParamsToBorrows`) silently create a module-scope `var`+`store` pair whenever the call site sits at module scope (a `static const` let) — an ordered construct the C-family emitters never promised. Any pass inserting executable instructions in front of a call must branch on `call->getParent()` being the module and materialize storage as an `IRGlobalVar`-with-initializer-block instead; that is the canonical shape every C-family emitter orders and forward-declares (proven by `static Guid g = ctor(...)` building while `static const Guid g = ctor(...)` breaks, #15363). Emitter tell: `emitVar` (slang-emit-c-like.cpp:4967) peeks the *sibling* store for the initializer — a sibling inst is not an operand edge, so `computeEmitActions` ordering and the CPP forward-decl helpers (slang-emit-cpp.cpp:2582/2606) are both blind to it, yielding use-before-declaration in emitted C++ with no IR-side diagnostic ([module-scope var+store is out-of-contract IR](../learnings/1797807428482-module-scope-var-store-is-out-of-contract-ir-passe.md)).

**`export` roots against DCE; `public` does not.** `export`→`HLSLExportModifier` adds `HLSLExportDecoration` + `KeepAliveDecoration`; `public` adds only `PublicDecoration`, so `public __extern_cpp` + `-whole-program` emits nothing. `KeepAliveDecoration` is insufficient because `getHLSLExports()` roots only on `HLSLExportDecoration`; the "requires an entrypoint" gate is separate and `-whole-program` answers it.

**`-target hpp` on a `__extern_cpp` compute entrypoint** emits `example`/`_Group`/`_Thread` wrapper definitions calling an absent `_example` — the wrapper loop in `emitModuleImpl` ignores `shouldEmitOnlyHeader()`; guarding it to emit prototypes is the whole fix (validated with g++).

**`-target cuh` (#14033).** Header mode (PR #3938) is opt-in: `computeEmitActions` (`slang-emit-c-like.cpp:5566`) skips globals without `IRExternCppDecoration`, so a plain `[shader("compute")]` module yields only the prelude include. `emitFuncDecl` returns early for entry points (c-like:4126), so `[shader]` gets no prototype; `[CudaKernel]` functions get `__global__` prototypes. Enabling EP declarations would expose a stale type: varying legalization removes `SV_DispatchThreadID` (`legalize-varying-params.cpp:717`) without `fixUpFuncType`, leaving a 4th `BorrowInParam(Vec(UInt,3))` param vs 3 in the `.cu`. PR #14197 adds the missing `fixUpFuncType` in `EntryPointVaryingParamLegalizeContext::processEntryPoint`, serving CUDA and CPU alike (CPU needs no separate fix: `introduceExplicitGlobalContext` re-runs `fixUpFuncType`; cpp/hpp output stays byte-identical). The stale type damaged two ways: header-mode `emitFuncDecl` declarations got an extra `uint3*` argument that links silently (`extern "C"` names don't encode params), and DCE kept dead types alive (an unused `BuiltInTriangleIntersectionAttributes_0` struct in OptiX outputs). The fix changed 15 OptiX `.cu` outputs with no test catching it; only a before/after diff over ~2400 corpus compiles showed the blast radius. For IR producer fixes, dump corpus baselines with the unmodified binary before rebuilding, then `cmp` after: a cheap neutrality proof. Workaround: `[CudaKernel]` + `__extern_cpp` on struct and fields, `nvcc -rdc` link with a host `.cu` including the `.cuh` (g++ can't — prelude `__device__` at :70).

**Unused resource globals with no prelude type break `cpp`/`host-callable`/`shader-sharedlib` (#13705).** Every sized global param becomes a `GlobalParams` field (`slang-ir-collect-global-uniforms.cpp:188-276`) that DCE never trims; `_getResourceTypePrefix` prints HLSL resource names missing from `prelude/slang-cpp-types.h`. Fix: a prelude type of the reserved size (one pointer for RTAS, `slang-type-layout.cpp:1604`), like CUDA's `OptixTraversableHandle` (#8411). `-emit-cpu-via-llvm` lowers to `void*` and is unaffected. CPU user atomics are a documented non-feature: widening `Interlocked*` `[require]` turns E36107 into E99999 (only `kIROp_AtomicAdd` is lowered). Confirmed 2026-12-20 while triaging #15351 (DllImport thread race): the host-CPP emitter (slang-emit-cpp.cpp) has no lowering for IRAtomicLoad/IRAtomicExchange either, and no std::call_once/magic-static emission path — so any fix whose design says "emit atomics into the generated host-CPP body" silently requires new emitter capability. The cheap route: route synchronization through slang-rt runtime helpers (the dll-import pass wires its runtime calls as target-intrinsic text, e.g. `_slang_rt_load_dll($0)` in slang-ir-dll-import.cpp, so swapping/adding a runtime call is a one-line text change) ([host-CPP emitter has no atomic load/store lowering](../learnings/1797751774093-slang-c-emitter-has-no-atomic-load-store-lowering.md)).

**The cpp emitter emits ALL globals — including the `_init()` functions synthesized for non-constant initializers — BEFORE all function definitions** (`CPPSourceEmitter::emitModuleImpl`), so any host-cpp/exe program whose global initializer calls a function emits invalid C++ unless the callees are forward-declared first. Latent on master (unreferenced statics were dropped at the link — see the linkIR fact on [[wiki/concepts/slang-a-compiler-internals.md]]); any fix preserving more globals at the link will surface it. Fix pattern (PR #14584): in `emitModuleImpl`, before the globals pass, declare every `IRFunc` referenced from global-init blocks — resolve callees through `getResolvedInstForDecorations` (covers specialization-wrapped and address-taken), skip `isTargetIntrinsic`/`asEntryPoint` callees (`emitFuncDecl` emits nothing for them), and attach `static` only to definition-shaped declarations (helper shared with `emitSimpleFuncImpl`). CLI gotchas: `-target exe` never routes via LLVM (cpp only, `isCPUTargetViaLLVM`); `//TEST:EXECUTABLE:` ignores directive args (use `.expected` files, not filecheck); a source-file `import "lib";` gives a second IRModule for multi-module tests without `-r`.

## CUDA arch selection (#13198, #13286)

Atoms exist only for 1_0…9_0 (`cuda_sm_7_5`/`8_6`/`10_0` → E00014), NVRTC arch is `max(floor, requested)` (`cuda_sm_1_0` emits `sm_50` on 12.6); `linkWithOptions()` is inert for arch; new atoms are deferred in #12839 (serialized-ID compat). The floor (`slang-nvrtc-compiler.cpp` ~1331-1339) is `compute_75` on 12.8+, `compute_50` on 12.0-12.7, `compute_35` on 11.x. `requireSMVersion` only raises, and GPU CI is CUDA 13.0.1 (`docker/linux-gpu-ci.Dockerfile:29`), so CI can't observe a raise below 7.5 (16-bit `atomicCAS`'s `requireSMVersion(7,0)` passes either way); local NVRTC 12.6 does. A test pinning such a raise should say it only works on older NVRTC.

The planned direct NVVM CUDA backend (umbrella #14737) will not be another NVRTC pass-through. It exists only on branch `nvvm-backend` (tip e627c299, 2026-10-04; master has zero NVVM mentions), so umbrella regressions are branch-scoped. Master-side integration seams: the `CodeGenTarget` enum (slang-target.h:24-48), the swappable `CUDASource→PTX` NVRTC transition (slang-global-session.cpp:212-213), and the emit dispatch in slang-emit.cpp — a direct IR→bitcode→PTX backend is a new `_emitEntryPoints` branch, NOT a pass-through. The realistic reuse base is the host-LLVM path (`emitLLVMForEntryPoints` → slang-emit-llvm.cpp + slang-llvm-builder.cpp), but it is host-oriented: atomics are TODO and pointer address spaces are unrepresented, so NVPTX datalayout, libdevice linking and the libNVVM LLVM-IR dialect subset are the sub-defect surface. The runtime wrapper (slang-rhi `src/cuda/cuda-nvrtc.cpp:292`) is independent of the compiler-side one; packaging must keep both coherent, and the L40S fleet can verify the umbrella's execution regressions (wave min/max, Falcor pixel diffs) once the branch is rebased.

## groupshared-by-ref regresses CUDA emit (a vk-only inline pass masks it)

With `groupshared` params by reference (#10641 / PR #11709), `getSharedBaseAddr`'s `__cvta_generic_to_shared(($0).m_data)` emits `((&data)).m_data`, which nvrtc rejects. SPIR-V stays green because the by-ref inlining is only in `GLSLResourceReturnFunctionInliningPass` and the unwrap only in `slang-emit-hlsl.cpp`. The sm80 neural/cooperative-matrix jobs are the canary; grep their `__intrinsic_asm` bodies for `$0` `.member` derefs first.

## CUDA/PTX texel-type and prelude gaps (#12274–#12300)

**Silent-empty vs loud-undefined.** `Buffer<T>.Load` (#12274) hits a case-less `__target_switch` → empty helper → no-op kernel at exit 0; grep the `.cu` for the `#line` marker. Half `_Texture<T>.Load` (#12277) calls `tex2Dfetch_int<__half4>`, declared but never defined → loud NVRTC error; `static_assert(!__isHalf<T>())` is not too broad, since the prelude instantiates `tex*fetch_int<T>` only for float/uint/int.

**`SamplerComparisonState` (#12278/#12300)** has no CUDA prelude typedef; `typedef SamplerComparisonStateUnused* SamplerComparisonState;` is safe because `SampleCmp` etc. have no `cuda` case.

**`Gather` (#12276): `$TR`, not `$T0`** — `$Tn` unwraps a texture to its element type, so `tex2Dgather<$T0>` put a scalar into a `float4`; a `//TEST:SIMPLE: -target ptx` test needs no GPU. Containers have an L40S; 2026-09-28→10-16 was a [passthrough outage](../learnings/1792089571497-agent-containers-have-no-gpu-since-2026-09-28-host.md), now resolved.

**`precise` on a local (#12279)** comes from shared `CLikeSourceEmitter::emitTempModifiers`: valid on HLSL/GLSL, invalid on CUDA/C++/Metal/WGSL; guard at emit. The cluster reproduces GPU-free (Debug slangc + NVRTC 12.6).

## Bit-exact NaN/Inf in `static const` tables (#13909)

Per target (master 52e29ab43, L40S):

- **CUDA:** `U32_asfloat`/`slang_bit_cast` in a `__device__ static const` hits "dynamic initialization", as does `SLANG_INFINITY`. `__builtin_bit_cast(float, 0x7FC00001U)` works (nvcc/nvrtc 12.6), but sNaN 0xFF800001 reads back quieted 0xFFC00001.
- **glslang** (`-emit-spirv-via-glsl`) rejects `uintBitsToFloat` in a global `const` array; a non-const `static` works (initializer moved into `main`).
- **DXC** keeps `asfloat(0x7FC00001u)` bit-exact (read `-target dxil-asm`); g++ 12 likewise for constexpr `__builtin_bit_cast`.
- **CPU** fails on master: a folded NaN is emitted as `(0.0 / 0.0)`, a double, and clang rejects the brace-init narrowing.

`asfloat(lit)` is an `__intrinsic_asm` SCCP doesn't fold, so GLSL/HLSL/Metal/C++ keep its bits; `bit_cast` (`kIROp_BitCast`) folds to a `FloatLit` and loses them. SCCP's `z / z` host NaN is negative on x86 (0xFFC00000; SPIR-V `-0x1.8p+128`), so NaN FileCheck patterns must accept either sign; +inf on CUDA appears because a `-cpu` COMPARE_COMPUTE test also runs a synthesized CUDA lane.

## One CUDA-illegal EP sinks its siblings: `#ifndef __TARGET_CUDA__`

Slang capability-checks ALL `[shader]` entry points at load, so one EP with typed `Buffer<T>`/`RWBuffer<T>` (E36107) fails `load_program` for siblings. `#ifndef __TARGET_CUDA__` works because the preprocessor runs first (session macros `__TARGET_D3D12__`/`__TARGET_VULKAN__`/`__TARGET_METAL__`). Don't guard `StructuredBuffer`/`RWStructuredBuffer`/`ByteAddressBuffer` (real pointers on CUDA). Shipped as slangpy PR #1083 (slang#12289's required `SlangPy Tests`): `ci-latest-slang.yml` checks out slangpy main, so the guard had to MERGE first — a prerequisite, not a follow-up.

## Markers, prelude vector operators, fast-math

**`$N` reads the CALL; `$[N]` reads the carrier's OWN operands.** In `slang-intrinsic-expand.cpp`, `$N` (`:366-374`) uses `m_callInst`'s args with a `SLANG_RELEASE_ASSERT` → E99997 on OOB; `$[N]` (`:868-892`) reads `m_intrinsicInst->getOperand(1+argIndex)` unguarded → SIGSEGV. Statement-form `__intrinsic_asm "text", args;` args are read by `$[N]`, dropped by `$N` (why `__sizeOf<T>()` = `$[0], T` works); a slang#12529 claim they had no reader was wrong — read the `_emitSpecial` switch.

**Templated CUDA prelude vector operators (PR #12410).** Use a traits table (`SlangCudaVectorTraits<T>`), gate each global template on `kWidth > 0` with a hand-rolled `enable_if` (no `<type_traits>` in NVRTC); ungated, it captures `struct Foo` and `int+int`. Keep `__half2` arithmetic as non-template overloads on `__hadd2` etc. (one `add.f16x2`; `__CUDA_NO_HALF2_OPERATORS__` precedes `<cuda_fp16.h>`). `if constexpr` needs a template; `__device__` lambdas need `--extended-lambda` (not in NVRTC). Report the win structurally (684 definitions → 21 templates + 13 overloads), not compile time.

**Operator typing belongs in the preludes (#13553).** PR #13562 cast `int3 >> uint3` operands in `unifyBinaryExprOperands`; the maintainer preferred the prelude, landing #13684: mixed-type `<<`/`>>` in `slang-cuda-prelude.h`/`slang-cpp-types-core.h` plus `splatScalarOperandsOfVectorShift` (splats a scalar to its OWN type, like Metal/WGSL). Master-build evidence for both options settled it in one round.

**`_slang_select(c, p, nullptr)` fails template deduction; name `T` from the IR result type (#14059, PR #14219).** With `select(c, p, nullptr)` accepted by the front end, `template<T> T _slang_select(bool, T, T)` sees `int*` vs `std::nullptr_t` — clang and nvrtc reject. The `select(c, p, (int*)nullptr)` workaround was already broken on master, because the cast folds into a typed null `PtrLit` still printed as bare `nullptr`. The fix in `CPPSourceEmitter::tryEmitInstExprImpl` (`kIROp_Select`) emits `_slang_select<emitType(result)>(...)` when the condition is not an `IRVectorType`; vector conditions keep deduction, because CUDA's vector `_slang_select(boolN, ...)` overloads are non-templates that explicit template arguments would skip. Printing every null `PtrLit` as `static_cast<T*>(nullptr)` was rejected: a null `Ptr<void>` (`getNullVoidPtrValue`) is the IR's type-erased null, shared with `nullptr` lowering and the `[DllImport]` global initializer (IR constants are deduped by type); the cast broke 3 cpu-program DllImport tests, and exempting void left `select(c, voidPtr, nullptr)` broken. For a physical-pointer test use `uniform int* p;` + `//TEST_INPUT: set p = ubuffer(...)`: `__getAddress(RWStructuredBuffer[i])` is a logical SPIR-V pointer; storing it and a null in one slot gives E58003. Where `clang-format` is not on PATH, `extras/formatting.sh` silently skips C++ with exit 0; symlink `/usr/bin/clang-format-17` into PATH first.

**Fast-math (slang#12619).** `-fp-mode fast` redirects the fast-math wrappers plus `__exp10f`; nvcc 12.6 rejects `__exp2f`, so exp2 stays `::exp2f` with atan2/asin/acos/atan/sqrt. Verify: `nvcc -std=c++17 -c` with/without `-DSLANG_CUDA_ENABLE_FAST_MATH=1`, then `-ptx` and `grep -cE '\.approx\.'`. The gate policy comment (`prelude/slang-cuda-prelude.h:2225-2231`): sin/cos/tan/log/log2/log10/exp/pow are the gated set; "exp2/atan2/asin/acos/atan/sqrt and all F64 stay precise" — **rsqrt is NOT in the gated set** (unconditional `::rsqrtf`, `:2350`; CPU prelude `1.0f/F32_sqrt`). CUDA has no `__frsqrt_rn` intrinsic — compose a correctly-rounded rsqrt (`1.0f/::sqrtf` or `__frcp_rn(__fsqrt_rn(f))`); reporters citing `__frsqrt_rn` (#14587) are wrong. And **`-fp-mode precise` never affects intrinsic selection on any target** — it changes contraction and downstream flags only.

**Source learnings (40):**
- [`-capability cuda_sm_NN` is not an arch selector (#13198)](../learnings/1790003555136-slang-cuda-capability-cuda-sm-nn-is-not-a-usable-a.md)
- [rsqrt/CUDA fp-mode triage facts (#14587)](../learnings/1794997805563-rsqrt-cuda-fp-mode-triage-facts-14587-ncl-ops-note.md) — rsqrt not in the fast-math gated set; no `__frsqrt_rn`; `-fp-mode precise` never changes intrinsic selection.
- [cpp emitter emits globals before functions — initializer callees need forward declarations](../learnings/1795002478366-slang-cpp-emitter-emits-globals-before-functions-i.md) — PR #14584 pattern; `-target exe` is cpp-only; EXECUTABLE ignores directive args.
- [post-#13286 explicit `-Xnvrtc -arch` skips SM minimums](../learnings/1791190691660-slang-nvrtc-explicit-xnvrtc-arch-post-13286-bypass.md)
- [`-target hpp/cpp` export without entrypoint via `-whole-program`](../learnings/1784381336769-slang-target-hpp-cpp-export-without-entrypoint-wor.md)
- [public-vs-export is a LINKING-ROOT gap](../learnings/1784383334778-slang-host-target-public-vs-export-emission-asymme.md)
- [`-target hpp` emits wrapper bodies (#9403)](../learnings/1784381106344-slang-9403-target-hpp-emits-wrapper-bodies-not-dec.md)
- [hpp fix is prototypes only](../learnings/1784382795938-slang-target-hpp-compute-entrypoint-emits-wrapper-.md)
- [superseded float3-layout triage; ownership rule](../learnings/1783908909248-slang-cuda-float3-loop-arithmetic-3x-slower-than-f.md)
- [#12073 swizzle re-evaluates base per component](../learnings/1783910573494-slang-c-family-swizzle-re-evaluates-base-per-compo.md)
- [read emitted code / control kernel; workaround](../learnings/1783911049805-slang-cuda-cpp-float3-rgb-swizzle-slowdown-is-base.md)
- [#12073 fix: swizzle-base fold guard](../learnings/1783939557238-slang-12073-fix-swizzle-base-fold-guard-implemente.md)
- [C++ struct layout != std140/std430](../learnings/1783986652112-slang-c-target-struct-layout-does-not-match-std140.md)
- [groupshared-by-ref regresses CUDA; sm80 canary](../learnings/1784741954379-groupshared-param-by-ref-regresses-cuda-emit-vk-on.md)
- [#12274 case-less `__target_switch` → silent no-op](../learnings/1785371749664-case-less-target-switch-in-meta-slang-silently-emi.md)
- [#12277 half texture Load → loud NVRTC undefined](../learnings/1785373293265-cuda-texture-load-half-texel-gap-loud-undefined-te.md)
- [#12278 `SamplerComparisonState` has no prelude typedef](../learnings/1785373084246-cuda-samplercomparisonstate-has-no-prelude-typedef.md)
- [#12279 `precise` leaks to 4 C-like targets](../learnings/1785373326278-precise-local-qualifier-leaks-to-4-c-like-targets-.md)
- [#12276 `Gather`: `$TR` not `$T0`](../learnings/1785417049714-cuda-gather-t0-vs-tr-marker-local-gpu-nvrtc-filech.md)
- [#12278/#12300 no-op typedef is safe](../learnings/1785445968024-cuda-samplercomparisonstate-no-op-prelude-typedef-.md)
- [#12277 half3 guard is NOT overreach](../learnings/1785465186257-cuda-half-texture-load-fix-half3-is-not-overreach-.md)
- [guard CUDA-illegal EPs with `#ifndef __TARGET_CUDA__`](../learnings/1785453604826-guard-test-only-shader-eps-from-cuda-with-ifndef-t.md)
- [`$N` vs `$[N]` marker families (slang#12529)](../learnings/1786631581576-intrinsic-asm-has-two-marker-families-with-differe.md)
- [SFINAE-gated vector operator templates (PR #12410)](../learnings/1787075202710-cuda-prelude-templated-vector-operators-must-be-sf.md)
- [fast-math: `__exp2f` does not exist (slang#12619)](../learnings/1787147170237-cuda-fast-math-redirectable-transcendentals-exp2f-.md)
- [coworker containers have an NVIDIA L40S](../learnings/1792133264162-coworker-containers-have-an-nvidia-l40s-gpu-cuda-vulkan.md)
- [unused resource types break host-callable (#13705)](../learnings/1792162041270-cpu-c-prelude-unused-resource-types-with-no-prelud.md)
- [mixed-type vector shifts: prelude operators (#13684)](../learnings/1792165281967-mixed-type-vector-shifts-maintainer-preferred-prel.md)
- [nvcc won't merge scalar `__ldg`](../learnings/1792700658146-cuda-nvcc-won-t-merge-scalar-ldg-into-wide-loads-e.md)
- [`ImmutablePtr<T>` gives `__restrict__`-equivalent SASS (#14138)](../learnings/1793544112009-cuda-restrict-gap-immutableptr-t-already-gives-res.md) — 2.08 → 1.54 ms; E31206/E31002.
- [`__ldg` on pointer values: no speedup; matrix loads miss `__ldg` (#14144)](../learnings/1793565659951-cuda-ldg-on-pointer-values-sass-gets-constant-but-.md) — no `kIROp_PtrType` case; pass order.
- [NaN-from-bits constant-context limits per target](../learnings/1792914266658-nan-from-bits-emission-constant-context-limits-mea.md)
- [-cpu COMPARE_COMPUTE also runs a synthesized CUDA lane](../learnings/1792918374217-a-cpu-compare-compute-test-also-runs-a-synthesized.md)
- [NVRTC ≥12.8 floor compute_75](../learnings/1793305652591-nvrtc-12-8-defaults-to-compute-75-so-cuda-sm-raise.md)
- [`-target cuh` exports only `__extern_cpp`/`[CudaKernel]`; stale IRFuncType](../learnings/1793295704302-cuda-entry-point-irfunctype-stays-stale-after-vary.md)
- [A stale entry-point IRFuncType keeps dead types alive; diff whole-corpus output to see it](../learnings/1793649198352-a-stale-entry-point-irfunctype-keeps-dead-types-al.md) — PR #14197 `fixUpFuncType` changed 15 OptiX `.cu` outputs; baseline-then-cmp corpus diff as neutrality proof
- [Slang C++/CUDA `_slang_select(c, p, nullptr)` fails template deduction — name T from the IR result type](../learnings/1793668452210-slang-c-cuda-slang-select-c-p-nullptr-fails-templa.md) — explicit `<T>` for scalar conditions; void null `PtrLit` is shared; logical `__getAddress` E58003; formatting.sh skips C++ without clang-format (#14059, PR #14219)
- [NVVM CUDA backend (#14737): master integration seams and slang-emit-llvm gaps](../learnings/1795775098623-nvvm-cuda-backend-14737-master-integration-seams-a.md) — backend is branch-only; a direct path is a new `_emitEntryPoints` branch, not a pass-through; host-LLVM base lacks atomics/address spaces

_Catalog: [[wiki/index.md]]_
- [Slang C++ emitter has no atomic load/store lowering](../learnings/1797751774093-slang-c-emitter-has-no-atomic-load-store-lowering.md) — IRAtomicLoad/Store/Exchange unlowered in slang-emit-cpp.cpp; use slang-rt runtime helpers instead
- [Module-scope var+store is out-of-contract IR — passes inserting call-site temps must branch on module-scope parents](../learnings/1797807428482-module-scope-var-store-is-out-of-contract-ir-passe.md) — #15363: static const Guid breaks where the static form builds; materialize IRGlobalVar+initializer-block
