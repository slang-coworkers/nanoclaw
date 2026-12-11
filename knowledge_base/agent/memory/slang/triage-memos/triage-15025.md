---
type: triage
title: "shader-slang/slang#15025 — GLSL: static const array over spec constant emitted as global const array (glslang rejects)"
description: "Same root cause as bot-filed #14291 (GLSL side); SPIR-V side is #14279 with open fix PR #14293. Bug, P3, target-emit/GLSL. Recommended: GLSL GlobalInstInliningContext mirroring PR #14285's WGSL hook."
tags: [issue, glsl, spec-constant, static-const, duplicate-family]
---
# Triage: shader-slang/slang#15025 — GLSL: a `static const` array that uses a specialization constant is emitted as a global `const` array, and glslang rejects it
Date: 2026-12-10 | bug | medium | P3 | target-emit (GLSL)

## What's broken
Module-scope `static const int values[2] = { N, 3 };` (N = `[vk::constant_id(0)]` spec constant) → GLSL target emits a global `const int values_0[2] = int[](N_0, 3);`. glslang rejects: `global const initializers must be constant`. `slangc` exits 0 without `-validate-with-downstream-compiler`.

## Repro (CONFIRMED on master 2c614dec65, Release slangc rebuilt today)
```
/workspace/agent/slang/build/Release/bin/slangc specarray.slang -target glsl -stage compute -entry main -validate-with-downstream-compiler
# glslang: 0(6): error : '=' : global const initializers must be constant 'const 2-element array of highp int' ; rc=2
# without validation: rc=0, emits exactly the GLSL quoted in the issue
```
Repro at /workspace/agent/scratch-15025/specarray.slang. (Direct SPIR-V compiles rc=0 but is invalid per #14279 — sibling defect, fix in open PR #14293.)

## Duplicate family
- **#14291** (OPEN, bot-filed 2026-11-04 while triaging #14279): SAME GLSL defect, struct-member repro. Same fix closes both.
- **#14279** (OPEN, regression+reproduced): SPIR-V side (`OpConstantComposite` over spec constants); fix PR **#14293** open.
- #14290 CLOSED by PR **#14300** (merged): front-end E31226 exemption — this is WHY #15025's module-scope repro now reaches GLSL emit (shape is deliberately accepted; the existing test documents that).
- Related open WGSL-side PRs: **#14285** (GlobalInstInliningContext hook + isSpecConstRateType guard), **#14764** (emit as var not const). Model for the GLSL fix.

## Codebase digest (file:line)
- Emission of the bad shape: `static const` initializer hoisted to a module-scope MakeArray value by `lowerConstantDeclCommon` (source/slang/lower-to-ir/slang-lower-to-ir.cpp:11546); emitted by `CLikeSourceEmitter::emitInstResultDecl` (source/slang/emission/slang-emit-c-like.cpp:2183, `"const "` at :2215); initializer printed by `GLSLSourceEmitter::tryEmitInstExprImpl` MakeArray/MakeArrayFromElement (source/slang/emission/slang-emit-glsl.cpp:2933-3001).
- Framework to reuse: `GlobalInstInliningContextGeneric::inlineGlobalValuesAndRemoveIfUnused` (source/slang/ir-passes/slang-ir-legalize-global-values.cpp:23; target hook `isLegalGlobalInstForTarget`) — clones illegal module-scope values into each using function. Run today by SPIR-V (slang-ir-spirv-legalize.cpp:3096) and WGSL (slang-ir-wgsl-legalize.cpp:268); NEVER by GLSL. WGSL's spec-const hook: slang-ir-wgsl-legalize.cpp:201-221 (PR #14285).
- GLSL legalization: `legalizeEntryPointsForGLSL` (source/slang/ir-passes/slang-ir-glsl-legalize.cpp) is entry-point/varying-only — no GLSL global-value legalization exists (DeepWiki-confirmed).
- Front end (do NOT touch): E31226 check in `checkVarDeclCommon` (source/slang/semantic-checking/slang-check-decl.cpp:4046, block :4070-4117); #14300's spec-const exemption at :3934; `_initExprIsRuntimeValue` :3873. Diagnostic def slang-diagnostics.lua:3495-3500.
- Test: tests/language-feature/constants/static-const-global-spec-const-init.slang currently filechecks the INVALID GLSL text and has no downstream-validation lane ("this file has no glslang, SPIR-V or Vulkan lane") — fix must update the checks and re-enable a glslang lane.

## Candidate approaches
### Approach A: GLSL global-inst inlining hook (RECOMMENDED)
- Where: new GLSL `GlobalInstInliningContext` in/beside source/slang/ir-passes/slang-ir-glsl-legalize.cpp, mirroring slang-ir-wgsl-legalize.cpp:201-221; run `inlineGlobalValuesAndRemoveIfUnused` on the GLSL arm of linkAndOptimizeIR.
- Behaviour delta: module-scope aggregates whose operands are spec-const-rate become illegal globals → cloned into each using function; GLSL gets a function-local `const int values_0[2] = int[](N_0, 3);`, which glslang ACCEPTS (only global const initializers must be constant).
- Tradeoffs: reuses the proven framework + WGSL precedent; GLSL-only blast radius; principled layer (IR legalization, not emitter patching). Slight code duplication of the aggregate if used in several functions — matches WGSL's accepted tradeoff.
- Risk: low; watch for increased register pressure in pathological cases; update the existing test's GLSL-DAG lines.

### Approach B: emit non-const global + entry-point prologue init
- Where: `moveGlobalVarInitializationToEntryPoints` (source/slang/ir-passes/slang-ir-explicit-global-init.cpp:738) — but it skips non-kernel targets (:108) and only handles IRGlobalVar, while static-const values are bare module-scope insts.
- Behaviour delta: mutable global assigned in main's prologue.
- Tradeoffs: needs conversion of static-const values into mutable globals (semantic change), plus extending a pass that currently excludes this whole target class. Also glslang requires constant initializers for ALL globals, so dropping `const` alone is insufficient.
- Risk: medium-high; larger blast radius; masks rather than fixes the representation.

### Approach C: front-end rejection (REJECTED)
- Would revert PR #14300's deliberate exemption and regress the valid HLSL path; wrong layer. Constraint that rules it out: the shape is intentionally legal Slang; only some target emissions can't express it at global scope.

## Recommended path
Approach A. Size: ~50-100 changed lines + test updates — no stack needed.
Suspected files: source/slang/ir-passes/slang-ir-glsl-legalize.cpp (add context + run), slang-ir-legalize-global-values.cpp (reuse), tests/language-feature/constants/static-const-global-spec-const-init.slang (update checks, add glslang validation lane).
Accept when: the issue's repro command exits 0 with `-validate-with-downstream-compiler`; #14291's struct-member repro compiles clean; existing test passes with a glslang lane; no GLSL slang-test regressions.

## Sources
- DeepWiki: GlobalInstInliningContext mechanics + which targets run it (WGSL yes, GLSL no equivalent); legalizeEntryPointsForGLSL pass list (no global-inst inlining on GLSL arm).
- gh: #14291/#14279/#14290 states; open PRs #14293 (SPIR-V fix), #14285/#14764 (WGSL model), #14300 (merged front-end exemption).
- Local repro on master 2c614dec65 (Release slangc rebuilt 2026-12-10): exact glslang error confirmed.
