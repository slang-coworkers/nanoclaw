---
type: triage
---

# Triage: shader-slang/slang#15021 — GLSL hull shader: patch constant function returns a struct but ends with a bare `return;`
Date: 2026-12-10 | bug | medium | P2 | target-emit (GLSL) | duplicate: no

## What's broken
Compiling a hull shader to `-target glsl` emits the patch constant function with its original
STRUCT return type (`PatchConstant_0 patchConstantFunc_0(...)`) even though the GLSL legalization
pass already rewrote every `return <struct>` into writes to `gl_TessLevelOuter`/`gl_TessLevelInner`
plus a bare `return;`. glslang rejects: "'return' : non-void function must return a value".
slangc exits 0 unless `-validate-with-downstream-compiler` is passed, so CI never caught it.

## Repro (CONFIRMED on master 2026.13.1-50-g3649fb982, rebuilt slangc first)
Repro file: /workspace/agent/scratch/hull-15021.slang (verbatim from the issue).
```
slangc /workspace/agent/scratch/hull-15021.slang -target glsl -stage hull -entry hullMain
# -> emits `PatchConstant_0 patchConstantFunc_0(PerVertex_0 patch_0[3]) { ... return; }`
slangc ... -validate-with-downstream-compiler -o /dev/null
# -> glslang: error : 'return' : non-void function must return a value
```
No GPU needed — pure GLSL text emission + glslang front-end.

## Codebase digest (verified by direct read)
- `source/slang/ir-passes/slang-ir-glsl-legalize.cpp:1318` `invokePatchConstantFuncInHullShader`,
  called per hull entry from `legalizeEntryPointsForGLSL` (:5035); runs for GLSL+SPIRV.
- :1427 the synthesized call site is already a VOID call:
  `builder.emitCallInst(builder.getVoidType(), constantFunc, ...)` — IR is internally inconsistent.
- :1464 `legalizeEntryPointReturnValueForGLSL` (:4781) → `rewriteReturnToOutputStore` (:4757-4779)
  correctly replaces `return <struct>` with stores to gl_TessLevel* globals + `emitReturn()` (void).
- **BUG: :1475 `fixUpFuncType(constantFunc);`** — the single-arg overload (slang-ir.cpp:909,
  `fixUpFuncType(func, func->getResultType())`) re-bakes the STALE struct result type.
- Correct precedent one screen up: :1431 `fixUpFuncType(entryPoint, builder.getVoidType())` for the
  hull entry point itself. Generic entry path likewise sets an explicit void type (:5105-5109).
- Emission is faithful, NOT the bug: `slang-emit-c-like.cpp:3470` prints bare `return;` for a
  VoidLit operand; :4069 `emitFuncHeaderImpl` prints the header from `func->getResultType()`.
- Why SPIRV survives: constant func is inlined into hull `main` and DCE'd; the malformed signature
  is never emitted.
- Tests listed in the issue use only `//TEST:SIMPLE(filecheck=...)`; none filecheck the emitted
  function's return type (checked: only source-level `HscOut constants(...)` decls), so the fix
  likely breaks no existing check — fixer confirms by running them.

## Candidate approaches
### Approach A: pass void to fixUpFuncType at the patch-constant site (RECOMMENDED)
- Where: slang-ir-glsl-legalize.cpp:1475 → `fixUpFuncType(constantFunc, builder.getVoidType());`
  (`builder` in scope; insert point already inside constantFunc from :1438)
- Behaviour delta: IR func type, call site (:1427) and emitted GLSL signature all become void.
- Tradeoffs: none material; exactly mirrors :1431.
- Risk: near zero; SPIRV path unaffected (function is inlined/DCE'd there).

### Approach B: void the type inside legalizeEntryPointReturnValueForGLSL
- Where: after rewriteReturnToOutputStore (:4839)
- Behaviour delta: same for this case, but also touches the main entry-point path whose params are
  stripped later (:5097-5109) — would need care not to break that flow.
- Risk: broader blast radius for zero benefit; rejected unless A uncovers a second caller.

### Approach C: emitter-side guard (REJECTED)
- Force void / emit default return in slang-emit-c-like.cpp — consumer-side patch over malformed
  IR; against repo fix-the-producer methodology.

## Recommended path
One line: `fixUpFuncType(constantFunc, builder.getVoidType())` at slang-ir-glsl-legalize.cpp:1475.
Tests: run the 6 tessellation tests named in the issue; consider adding a GLSL filecheck pinning
`void constants_0(` (or the author's downstream-validation flag once it lands). Size: ~1 line +
test lines. Acceptance: `-validate-with-downstream-compiler` on the issue repro passes glslang;
emitted signature is `void`.

## Sources
- Issue: https://github.com/shader-slang/slang/issues/15021 (author jkwak-work, labels GLSL+bug human-set)
- Local repro + code trace (this session, rebuilt slangc)
- DeepWiki: fixUpFuncType overload semantics; intended void-return invariant for the patch-constant func
- Dedupe: gh searches "patch constant return glsl" / "hull non-void return" — no dup; #15022 is a
  distinct sibling (domain shader gl_MaxPatchVertices).
