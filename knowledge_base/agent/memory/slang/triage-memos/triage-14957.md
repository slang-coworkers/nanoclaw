---
type: triage
---

# Triage: shader-slang/slang#14957 — C++ CPU targets: group barriers rejected with E36107

Date: 2026-12-09 | feature-request | Severity: medium | Priority: P2 | Component: target-emit (CPU/C++) | Duplicate: no

## What's broken / being requested

On `-target cpp`, `host-callable`, `shader-sharedlib`, every group barrier
(`GroupMemoryBarrierWithGroupSync`, `AllMemoryBarrierWithGroupSync`,
`DeviceMemoryBarrierWithGroupSync`, `GroupMemoryBarrier`, …) is rejected with E36107
("uses features that are not available in 'compute' stage for 'cpu_kernel_cpp' compilation
target"). Any kernel sharing data across a group via `groupshared` + barrier cannot compile
for CPU. `docs/cpu-target.md:17` already lists it as a known limitation ("Barriers are not
supported (making these work would require an ABI change)") but no tracking issue existed —
this is it. Reporter (external, CONTRIBUTOR): 16/174 of their compute kernels fail only
because of a group barrier. Proposes splitting the `_Group` lane loop at the barrier:
pre-barrier code runs for all lanes, then post-barrier code; cross-barrier values in
per-lane arrays. Notes this KEEPS the existing `entry`/`_Group`/`_Thread` exports (i.e.
possibly no ABI change, contrary to the docs' framing).

## Repro (REPRODUCED on master 9e474b4d9, v2026.23.1-51, 2026-12-09)

```
./build/Release/bin/slangc barrier.slang -target cpp -entry k_reverse -stage compute -o out.cpp
```
barrier.slang = reporter's exact shader (groupshared float tile[64]; k_reverse with
GroupMemoryBarrierWithGroupSync). Result: E36107, note → hlsl.meta.slang:12852.
Same for `-target host-callable`. Control: identical kernel minus the barrier COMPILES OK
for cpp — the barrier is the sole blocker. (Repro files in /workspace/agent/tmp-14957/.)

## Codebase digest (file:line pointers, all verified on 9e474b4d9)

- E36107 decl: `source/slang/slang-diagnostics.lua:2768-2773`; emitted at
  `source/slang/semantic-checking/slang-check-shader.cpp:1922` (`validateEntryPointCapabilities`, fn@1885;
  joins `target->getTargetCaps()` with stage caps, diagnoses when incompatible).
- Barrier decls, all `[require(cuda_glsl_hlsl_metal_spirv_wgsl, memorybarrier)]` (hlsl.meta.slang):
  AllMemoryBarrier :8626, AllMemoryBarrierWithGroupSync :8646, DeviceMemoryBarrier :10787,
  DeviceMemoryBarrierWithGroupSync :10807, GroupMemoryBarrier :12814,
  GroupMemoryBarrierWithGroupSync :12852. `__target_switch` bodies at :12856-12866 have NO cpp case.
- Atom chain: `cuda_glsl_hlsl_metal_spirv_wgsl` = capdef:441 (excludes cpp — THE gap);
  `memorybarrier` = `sm_5_0_version` (capdef:2461) which ALREADY includes cpp (capdef:1835-1843).
  Ready-made wider alias exists: `cpp_cuda_glsl_hlsl_metal_spirv_wgsl` (capdef:369).
- cpp target caps: `TargetRequest::getTargetCaps` slang-target.cpp:99; adds `cpu_kernel_cpp`
  (:211; also for host-callable/shader-sharedlib), `cpu_host_cpp` (:234);
  `alias cpp = cpu_kernel_cpp | cpu_host_cpp` (capdef:111). Recent: #14873 split cpp into
  cpu_kernel_cpp/cpu_host_cpp atoms — error now names 'cpu_kernel_cpp'.
- CPU compute wrappers: `slang-emit-cpp.cpp` — `_emitEntryPointGroup` :2302-2337 (nested
  x/y/z loops over group size, per-lane `groupThreadID`, calls `_<entry>` once per lane,
  SEQUENTIALLY, whole body); `_Group` wrapper :2591-2609; `_Thread` :2573-2589; driver :2545-2626.
- C-like emitter HAS a case for kIROp_GroupMemoryBarrierWithGroupSync
  (slang-emit-c-like.cpp:2898-2900) that emits the literal call — on CPU that would be an
  UNDEFINED symbol; so merely widening `require` produces uncompilable C++. A real lowering
  must eliminate/lower the barrier op before C++ emission.
- IR op: slang-ir-insts.lua:1711 (`GroupMemoryBarrierWithGroupSync`, stable id 333).
- Docs limitation: docs/cpu-target.md:17 (exact line quoted above); also llvm-target.md:126 "No barriers."
- Tests: NO cpu barrier test. `tests/language-feature/execution-model/groupshared-barrier-functional.slang:8`
  uses `targets=all-cpu-llvm` with comment "barriers not available on CPU target";
  same for groupshared-multi-barrier-functional.slang. Emission-only tests exist for SPIRV.

## Candidate approaches

### Approach A: Phase-split lowering at barriers (reporter's proposal, full generality)
- Where: new IR pass (target-conditioned on CPU) splitting entry body at group-barrier ops in
  group-uniform control flow; `_emitEntryPointGroup` (slang-emit-cpp.cpp:2302) runs
  phase-by-phase: for each phase, for each lane, run phase segment. Live-across-barrier values
  → per-lane arrays. Plus widen `require` to `cpp_cuda_glsl_hlsl_metal_spirv_wgsl` (capdef:369)
  on the 6+ barrier decls, plus `case cpp:` in the target_switch (or remove op pre-emit).
- Behaviour delta: barrier kernels compile for cpp/host-callable/shader-sharedlib; sequential
  lane execution gives barrier semantics for free within a phase-synchronized schedule.
- Tradeoffs: no new runtime deps; principled (IR pass, emission stays simple — repo philosophy);
  keeps ABI (reporter's design). But barriers inside uniform loops need loop-structure-preserving
  splits (harder); `_Thread` export meaningless for barrier kernels (→ diagnostic, per reporter).
- Risk: medium-high — a real new IR pass; multi-week scope at full generality.

### Approach B: Fiber-per-lane execution
- Where: CPU runtime + emitter; lanes as fibers, barrier = fiber barrier.
- Tradeoffs: handles arbitrary control flow uniformly; but needs a fiber library on every host,
  poor WASM story, heavier runtime, actual ABI change. Reporter disfavors; no fiber infra exists
  (DeepWiki confirms none).
- Risk: high — new runtime dependency, portability.

### Approach C: Narrow first step — top-level straight-line barriers only
- Where: same as A, but the pass handles ONLY barriers at the entry point's top level
  (no CFG reconstruction); barriers in loops/conditionals keep E36107 with an improved message
  ("barriers on CPU targets are only supported at the top level of the entry point").
  Requires a CPU-only placement-validation rule AFTER widening require (capability check is
  per-decl, not per-callsite-CF).
- Tradeoffs: unblocks many real kernels cheaply; incremental path to A; but adds a new
  placement restriction to specify/test.
- Risk: medium.

### Approach D: Status quo — docs-only, issue as tracker
- The limitation is documented; maintainers may simply keep it tracked here.

## Recommended path

**Approach C as the first increment of A** — fastest correct fix, no adjacent-surface
regression, matches reporter's "even a narrower first step would help". Constraint that ruled
out a capability-only one-liner: widening `require` alone yields uncompilable C++ (undefined
`GroupMemoryBarrierWithGroupSync()` at slang-emit-c-like.cpp:2898) — a real lowering is
mandatory. Uncertain recommendation: maintainer may prefer full A directly, or D; this is a
design call (scope of first step, `_Thread` diagnostic, ABI framing in docs).

Acceptance: reporter's kernel compiles for cpp/host-callable/shader-sharedlib and runs
correctly on CPU compute; new test e.g. `tests/language-feature/execution-model/groupshared-barrier-cpu.slang`
with `//TEST:COMPARE_COMPUTE(targets=cpu, filecheck-buffer=CHECK):`; E36107 retained (better
message) for out-of-scope placements.

## Sources

- DeepWiki: no fiber/per-lane/body-split mechanism exists in CPU target; `_Group` shim runs
  groups/lanes sequentially; "ABI change" = host-visible contract (varying input + uniforms
  blob + TLS); barriers deferred in emitter design notes.
- Related issues (no duplicates): #14570 (wave intrinsics on CPU, same reporter, same E36107
  family, parked triage-only precedent), #13705 (CPU atomics E36107), #14183 (CPU atomic float),
  #13409/#14010 (Metal barrier semantics, unrelated).
- Recent capability work: #14873 (cpp atom split), #14950 (capability inference for
  target/stage switch default case).
