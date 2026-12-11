---
type: triage
---

# Triage: shader-slang/slang#15003 — HLSL: Slang omits zero initialization for a file-scope `static` in SPIR-V
Date: 2026-12-10 | bug | high | P2 | target-emit (SPIR-V); same root shape in Metal/CUDA/C++

## What's broken
File-scope `static uint value;` (no explicit initializer) loses HLSL/Slang-mandated zero-init.
Reproduced on master 2c614dec6: `slangc repro.hlsl -target spirv-asm` → at -O0
`%value = OpVariable %_ptr_Private_uint Private` with NO Initializer operand (SPIR-V: Private
initial content undefined); at default opt spirv-tools PrivateToLocalPass demotes it to Function
storage (still no init). Same bug in pure-Slang variant → not HLSL-specific. With explicit
`= 0` the existing machinery works (store at entry via moveGlobalVarInitializationToEntryPoints).
HLSL/GLSL/WGSL targets are fine (target-language zero-init); Metal/CUDA/C++ have the same
uninitialized-read shape via KernelContext demotion (uninitialized stack struct field).

## Repro
```
cat > repro.hlsl <<'EOF2'
static uint value;
RWStructuredBuffer<uint> outputBuffer;
[numthreads(1,1,1)]
void main(uint3 tid : SV_DispatchThreadID){ if(tid.x!=0) value=7; outputBuffer[tid.x]=value; }
EOF2
slangc repro.hlsl -target spirv-asm -O0   # => OpVariable %_ptr_Private_uint Private, no Initializer
slangc repro.hlsl -target spirv-asm       # => Function storage, no init (post spirv-opt demote)
```
Working artifacts: /tmp/gh15003/ and /tmp/gh15003-targets/ (per-target outputs).

## Codebase digest
- Frontend: `lowerGlobalVarDecl` emits an IR init block ONLY for explicit initializers —
  source/slang/lower-to-ir/slang-lower-to-ir.cpp:11744-11763 (`createGlobalVarStorage` 11668,
  `beginGlobalVarInitializer` 11693). Deprecated `-zero-initialize` synthesized AST default-init
  (slang-check-decl.cpp:4064-4067, `constructDefaultInitExprForType` 3727; option slang-options.cpp:1391-1403).
- `moveGlobalVarInitializationToEntryPoints` ignores init-less globals:
  source/slang/ir-passes/slang-ir-explicit-global-init.cpp:135-137 (`shouldExtractInitializer` bails on
  `!globalVar->getFirstBlock()`); SPIR-V `isInitializerRequiredByTarget`=true (108-114) so explicit
  inits are moved to entry-point stores — by emit time virtually no SPIR-V global has an init block.
  Invoked in `linkAndOptimizeIR` source/slang/slang-emit.cpp:2199.
- SPIR-V emitter never passes an Initializer operand: `emitGlobalVar`
  source/slang/emission/slang-emit-spirv.cpp:4087-4108; optional `initializer` param of
  `emitOpVariable` slang-emit-spirv-ops.h:570-587 unused at all 5 call sites. Storage class from
  address space: ThreadLocal→Private (slang-emit-spirv.cpp:1616-1617; default assigned in
  slang-ir-spirv-legalize.cpp:959/986).
- Vendored spirv-tools PrivateToLocalPass carries the Initializer operand along when demoting
  (external/spirv-tools/source/opt/private_to_local_pass.cpp:116-142) — so an emitted OpConstantNull
  survives demotion to Function storage (initializers legal for Function/Private per
  val/validate_memory.cpp:540-572). Registered in source/slang-glslang/slang-glslang.cpp:348,375,427,476.
- No existing pass materializes implicit zero-init (emitDefaultConstruct slang-ir.cpp:4273 unused here).
- Tests: none cover read-before-write of init-less file-scope static; closest
  tests/diagnostics/uninitialized-globals.slang (warns on uninit reads — tension with zero-init semantics),
  tests/spirv/matrix-bool-lowering.slang, tests/bugs/static-var.slang (function-scope, explicit init).

## Candidate approaches
### Approach A: SPIR-V emitter emits OpConstantNull Initializer (RECOMMENDED)
- Where: slang-emit-spirv.cpp:4087 emitGlobalVar — when `globalVar->getFirstBlock()==nullptr` and
  storage class is Private (and Function), pass emitOpConstantNull(pointee type) as `initializer`.
- Behaviour delta: init-less Private globals zero-initialized, matching language semantics + DXC output.
- Tradeoffs: ~10-20 lines + 1 regression test; matches DXC; survives spirv-opt demotion.
  MUST gate by storage class: do NOT zero-init Workgroup/groupshared (HLSL groupshared is explicitly
  undefined) and watch IRActualGlobalRate globals (excluded from init moves, slang-ir-explicit-global-init.cpp:141).
- Risk: low; SPIR-V-only — does NOT fix the same uninitialized-read shape on Metal/CUDA/C++.

### Approach B: producer-side — synthesize implicit zero-init for init-less file-scope statics
- Where: slang-lower-to-ir.cpp:11744-11763 (emit default-construct init block when initExpr==nullptr),
  or AST level like deprecated -zero-initialize.
- Behaviour delta: every GlobalVar carries init; kernel targets turn it into entry-point stores;
  fixes SPIR-V + Metal + CUDA + C++ uniformly.
- Tradeoffs: bigger blast radius — changes IR for all globals/targets, HLSL textual output gains `= 0`,
  interacts with design issue #13137 and the uninitialized-globals diagnostic test; per-entry-point
  duplication semantics with multiple entry points.
- Risk: medium-high.

### Approach C: IR pass before SPIR-V legalization materializing zero-init for init-less globals
- Middle ground; yields per-entry-point stores rather than DXC-style Initializer operand; more code than A.

## Recommended path
Approach A (SPIR-V emitter OpConstantNull initializer for init-less Private globals), ~10-20 changed
lines + regression test (e.g. tests/bugs/gh-15003-static-global-zero-init.slang, SIMPLE filecheck for
`OpVariable %_ptr_Private_uint Private %null` at -O0, or COMPARE_COMPUTE targets=vk). Flag to the
maintainer: Metal/CUDA/C++ KernelContext demotion has the same uninitialized-read shape — likely a
follow-up issue; the broader uniform fix is Approach B anchored on #13137.

## Sources
- Related: #13137 (design: separate IRGlobalVar storage from init actions), #14739/PR#14741 (static
  const array demotion), #13435 (uninit read family), #11651 (function-static state loss). No true dupe.
- DeepWiki: confirmed IRGlobalVar-without-blocks means "no initializer represented", not zero-init.
