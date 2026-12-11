---
type: triage
---
# Triage: shader-slang/slang#15023 — GLSL: `IsHelperLane()` emits `gl_HelperInvocation()`, and glslang rejects it
Date: 2026-12-10 | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (GLSL) | Duplicate: no

## What's broken
On `-target glsl`, `IsHelperLane()` emits `gl_HelperInvocation()` — an invalid call: `gl_`-prefixed identifiers are reserved, and glslang rejects the output. The `#extension GL_EXT_demote_to_helper_invocation : require` line IS already emitted, but the extension's actual function `helperInvocationEXT()` is not used. `slangc` exits 0 without `-validate-with-downstream-compiler` — silently wrong GLSL.

## Repro
helper.slang:
```slang
[shader("fragment")]
float4 main() : SV_Target { return IsHelperLane() ? float4(1) : float4(0); }
```
- `slangc helper.slang -target glsl -stage fragment -entry main` → emits `bool _S1 = gl_HelperInvocation();`, exit 0.
- adding `-validate-with-downstream-compiler` → glslang: `'gl_HelperInvocation' : identifiers starting with "gl_" are reserved`, exit 2.
- Reproduced on master `2c614dec6` with a freshly rebuilt Release `slangc` (2026-12-10).

## Codebase digest (file:line pointers)
- `source/slang/hlsl.meta.slang:19801-19817` — the `IsHelperLane()` declaration. Line 19801 already carries `__glsl_extension(GL_EXT_demote_to_helper_invocation)`; line 19808 is the bug: `case glsl: __intrinsic_asm "gl_HelperInvocation";`. HLSL / Metal / SPIRV arms are correct.
- `source/slang/emission/slang-emit-c-like.cpp` `emitIntrinsicCallExprImpl` (~:2297-2327) — an ordinary-name `__intrinsic_asm` string is emitted as `name(...)`; there is no paren-free spelling for a plain asm name, so `gl_HelperInvocation` always becomes the call `gl_HelperInvocation()`.
- Extension plumbing already works: `__glsl_extension` → IR require-extension → `GLSLSourceEmitter::_requireGLSLExtension` (`source/slang/emission/slang-emit-glsl.cpp:34-37`, `:190`); the `#extension` line is in the output today.
- glslang provides `bool helperInvocationEXT();` gated on exactly `E_GL_EXT_demote_to_helper_invocation` (`external/glslang/glslang/MachineIndependent/Initialize.cpp:5463`, `:9924`).
- Precedents for EXT-function spellings in `hlsl.meta.slang`: `traceRayEXT` (:21348), `executeCallableEXT` (:21237), `rayQueryProceedEXT` (:23005), `SetMeshOutputsEXT` (:22489).
- Test: `tests/hlsl-intrinsic/helper-lane.slang:12` bakes the wrong expectation (`//GLSL: gl_HelperInvocation()`); SIMPLE test on the glsl target. The reporter hit this while enabling `-validate-with-downstream-compiler` for glsl SIMPLE tests.
- Repo-wide grep: `gl_HelperInvocation` occurs in exactly those two places — the fix surface is complete.

## Candidate approaches
### Approach A: Fix the meta-slang GLSL spelling (recommended)
- Where: `source/slang/hlsl.meta.slang:19808` → `case glsl: __intrinsic_asm "helperInvocationEXT";` plus `tests/hlsl-intrinsic/helper-lane.slang:12` expectation → `helperInvocationEXT()`.
- Behaviour delta: GLSL output calls `helperInvocationEXT()`, accepted by glslang under the already-emitted `#extension`. HLSL/Metal/SPIRV arms untouched.
- Tradeoffs: none real; matches the established EXT-intrinsic pattern (`traceRayEXT` et al.).
- Risk: minimal — 1 source line + 1 test line.
### Approach B: Emit the bare built-in variable `gl_HelperInvocation` (no parens)
- Where: would need an emitter or template-asm change, since ordinary names always get parens appended.
- Tradeoffs: only valid where `gl_HelperInvocation` exists as a built-in variable (Vulkan GLSL / ES 3.2), not in the desktop GLSL 450 profile actually emitted; also redundant with the already-required EXT extension. More complexity, worse portability. Rejected.
### Approach C: Emitter-side special case (map `gl_HelperInvocation` → `helperInvocationEXT` in slang-emit-glsl)
- Unprincipled consumer-side patch; the producer (meta-slang spelling) is the right layer per the repo methodology. Rejected.

## Recommended path
Approach A — ~2 changed lines, no stack. Acceptance criteria: the repro compiles clean with `-validate-with-downstream-compiler`; `tests/hlsl-intrinsic/helper-lane.slang` passes with the updated GLSL expectation; HLSL/Metal/SPIRV checks in that test unchanged and passing.

## Sources
- Local repro on master `2c614dec6` (fresh Release build).
- DeepWiki: GLSL intrinsic text comes from the `__intrinsic_asm` string; extension requirements are tracked separately — nothing beyond the local evidence.
- Related but not duplicates: #4444 (original `IsHelperLane` feature, closed), #14765 (Metal helper-lane semantics).

## Label / Type notes
- Labels `GLSL`, `bug` are human-applied → left untouched per the human-triage rule. Issue reproduces on top-of-tree (`reproduced` label warranted but left to maintainers).
- Issue Type was blank → set to `Bug` per labeling policy.
