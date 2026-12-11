---
type: triage
---

# Triage: shader-slang/slang#15010 — Constant-initialized function statics emit first-use guards
Date: 2026-12-10 | enhancement | Severity: low | Priority: P3 | Component: IR (lowering; all targets) | Duplicate: no

## What's broken / being requested
Function-local `static` with a constant initializer (`static uint ticket = 5;`, `static uint table[3] = {10,20,30};`)
lowers to a module-scope backing `global_var` PLUS a `global_var bool` guard initialized to `false`, with an
`if(!guard){ init; guard=true; }` branch in the enclosing function. The init is a compile-time constant, so the
guard is pure waste: every target (SPIR-V/HLSL/GLSL/Metal/WGSL/CUDA) inherits the branch from target-independent
lowering. Output is functionally correct — this is a codegen-quality issue.

## Repro (verified on master 2c614dec6, rebuilt slangc first)
`slangc repro.slang -target spirv-asm -O0` (repro file from issue; saved at /workspace/agent/scratch/repro-15010/repro.slang)
→ two `OpVariable %_ptr_Private_bool Private` guards, `OpStore %guard %false` at entry top,
`OpBranchConditional` around `OpStore %ticket %uint_5` and around the array init. Exactly as reported.

## Codebase digest (file:line pointers)
- Guard birth: `lowerFunctionStaticVarDecl`, source/slang/lower-to-ir/slang-lower-to-ir.cpp:11846.
  - `static const` diverts at :11849 → `lowerFunctionStaticConstVarDecl` (fine, no guard).
  - Guard condition: :11889 `if (auto initExpr = decl->initExpr)` — presence only, NO constantness check.
  - Guard bool global: :11903-11907; ifElse: :11919; init lowered INLINE in the branch: :11921-11926
    (`assign(globalVal, initVal); assign(boolVal, true)`). Backing global (:11876) has NO initializer block.
  - Comment at :11887-11899 already says "at least if the initializer isn't a compile-time constant" and claims
    `moveGlobalVarInitializationToEntryPoints` optimizes the boilerplate out — it does NOT remove the guard/branch.
- `moveGlobalVarInitializationToEntryPoints`: source/slang/ir-passes/slang-ir-explicit-global-init.cpp:738,
  invoked from slang-emit.cpp:2199. Backing global skipped by `shouldExtractInitializer` (:133-150, no init block);
  guard bool extracted for non-HLSL targets and re-injected as unconditional `store guard,false` at entry tops.
  The ifElse is never removed. HLSL keeps `bool guard = false;` at module scope.
- SPIR-V: `emitGlobalVar` slang-emit-spirv.cpp:4087 → `emitOpVariable` at :4097 WITHOUT the optional Initializer
  operand (slang-emit-spirv-ops.h:570-587); all 5 call sites omit it (unused anywhere). SPIR-V DOES allow an
  Initializer on Private OpVariable (glslang emits it).
- Constantness helpers: AST-side `decl->val` only for int scalars (slang-check-decl.cpp:2375-2378 gate); IR-side
  the pass's own test `value->getParent() == module->getModuleInst()` (slang-ir-explicit-global-init.cpp:708) is
  the existing "module-scope (hoisted) constant" check and covers aggregates.
- Tests: only tests/bugs/static-var.slang (behavioral COMPARE_COMPUTE; no guard-shape checks). No tests cite #11651/#14741.

## Candidate approaches
### Approach A: skip the guard at the lowering site for compile-time-constant initializers (RECOMMENDED)
- Where: slang-lower-to-ir.cpp:11889-11930.
- Behaviour delta: when the lowered init value is a module-scope constant (hoisted inst / IRConstant), attach it as
  the backing global's initializer block (normal global-init path) and skip guard+ifElse. Non-constant init unchanged.
  `moveGlobalVarInitializationToEntryPoints` then re-injects an UNCONDITIONAL init store at entry-point tops for
  targets needing explicit init — semantically identical to the guard (each shader invocation starts at init value).
- Tradeoffs: one shared fix benefits every target; needs the constantness predicate to cover aggregates
  (arrays/matrices/structs of constants), not just IRConstant scalars.
- Risk: medium-low. Initializer-block globals are the normal path for module-scope vars, so downstream consumers
  already handle the shape; uncertainty is whether aggregate constants are hoisted to module scope at THIS point in
  lowering — if not, the check must look through the init value (or the fold moves to a small IR pass instead → B).
### Approach B: fold the guard in moveGlobalVarInitializationToEntryPoints (IR pass)
- Where: slang-ir-explicit-global-init.cpp.
- Pattern-match guard+ifElse whose init store value is a module-scope constant; rewrite to unconditional init at
  entry points, delete guard global. Tradeoffs: control-flow pattern matching is fragile; runs late/per-target;
  HLSL keeps module-scope init so needs the pass to run there too. Risk: medium.
### Approach C: SPIR-V-only OpVariable Initializer operand
- Where: slang-emit-spirv.cpp:4097. Emit Initializer for globals with constant init blocks. Does NOT remove the
  guard/branch by itself (still in IR) — insufficient alone; a nice complement to A. Risk: low.

## Recommended path
Approach A, ~40-80 changed lines + tests (single PR, no stack).
Hypothesis: constant-initialized function statics can take the ordinary initialized-global path; the guard exists
only because :11889 never checks constantness.
Suspected files: source/slang/lower-to-ir/slang-lower-to-ir.cpp:11889-11930 (primary);
source/slang/ir-passes/slang-ir-explicit-global-init.cpp:708 (existing module-scope-constant check to reuse).
Repro command: `slangc repro.slang -target spirv-asm -O0` → today shows 2 bool guards + 2 OpBranchConditional.
Acceptance criteria: repro emits no guard globals / no init branch at -O0 AND default opt, on spirv-asm and HLSL;
runtime behavior unchanged (extend tests/bugs/static-var.slang-style COMPARE_COMPUTE: result[0]=6, result[1]=37);
`slang-test tests/bugs/static-var.slang` + a new filecheck test for guard absence pass.

## Sources
- DeepWiki: lowerFunctionStaticVarDecl creates backing global_var + Ptr(Bool) guard + ifElse; guard gated on
  initExpr presence only; `static const` goes to globalConstant instead. Verified against source.
- Related issues: #11651 (closed; static-local state loss via variadic pack), #14739/#14741 (SPIR-V static-const
  array Private globals — the emitOpVariable Initializer idea), #13137 (design: separate IRGlobalVar storage from
  global init actions). Not duplicates.
- Shared learnings: wiki/concepts/slang-backends-spirv-emit-and-legalization-defects.md,
  wiki/learnings/1781713084820-spir-v-function-static-state-loss-spirv-tools-priv.md.
