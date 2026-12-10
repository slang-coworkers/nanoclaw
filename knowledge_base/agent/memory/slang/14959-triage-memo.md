---
type: triage
---

# Triage: shader-slang/slang#14959 — Metal: compute entry point parameter without 'uniform' emitted in [[stage_in]] struct rejected by Metal compiler
Date: 2026-12-09 | bug | medium | P2 | frontend (root cause; Metal/WGSL/GLSL emit symptoms)

## What's broken
A compute entry-point parameter carrying ANY user semantic (`: FOO`) or a `packoffset` semantic is
classified as a *varying* input. On Metal it is packed into a `computeInput_0` struct passed as
`[[stage_in]]`, which is illegal on `[[kernel]]` functions — Metal compiler: "invalid type
'computeInput_0' of input declaration with attribute 'stage_in' in a kernel function".
The same shape is also invalid on WGSL (`@location(0)` input on `@compute`) and GLSL
(`layout(location=0) in` on compute); HLSL/CUDA pass it through. Metal is just the loudest backend.

## Repro (verified on master 9e474b4d9, Release slangc rebuilt)
```slang
[shader("compute")]
[numthreads(1,1,1)]
void computeMain(float test4 : packoffset(c4), RWStructuredBuffer<float> output)
{ output[0] = test4; }
```
`slangc repro.slang -target metal -entry computeMain -stage compute`
→ `struct computeInput_0 { float test4_0 [[user(_SLANG_ATTR)]]; };` + `[[kernel]] void computeMain(computeInput_0 _S1 [[stage_in]], ...)`.

Scope notes (verified):
- `float test4` (NO semantic) → OK on master: warning E38040, treated as uniform, lands in
  `EntryPointParams_0 constant* [[buffer(0)]]`. (Issue's "any compute parameter without uniform"
  claim is stale for the no-semantic case.)
- `uniform float test4` → OK, same constant-buffer path.
- `float test4 : FOO` → broken (same stage_in output, `[[user(FOO)]]`).
- `uint tid : SV_DispatchThreadID` → OK (`[[thread_position_in_grid]]` kernel arg).

## Codebase digest (file:line, master 9e474b4d9)
- `source/slang/semantic-checking/slang-check-shader.cpp:2689` — E38040 emitted in `validateEntryPoint`
  (fn :2058). Gate :2672: `findModifier<HLSLSemantic>()` — matches BOTH user semantics
  (`HLSLSimpleSemantic`, slang-ast-modifier.h:593) and `HLSLPackOffsetSemantic` (:584), so a
  semantic'd param skips the auto-uniform conversion (:2685 adds `HLSLUniformModifier`).
  `shouldWarnOnNonUniformParam` :2601 (compute hits default-true :2603; only Dispatch suppresses).
- `source/slang/slang-diagnostics.lua:5041` — E38040 def; :4770 — E38010 (packoffset "will be ignored").
- `source/slang/semantic-checking/slang-check-shader.cpp:2844` — E38010 warns but does NOT strip the
  packoffset semantic; param still goes varying → `[[user(_SLANG_ATTR)]]`. Warning lies.
- `source/slang/slang-parameter-binding.cpp:2963` — `computeEntryPointParameterTypeLayout`:
  `uniform` → cbuffer rules (:2972), else default → `processEntryPointVaryingParameterDecl` (:2174)
  → VaryingInput layout kind.
- `source/slang/slang-ir-entry-point-uniforms.cpp:122-200` — `isVaryingParameter` keys off VaryingInput
  layout kind; such params are never collected into EntryPointParams (:304).
- `source/slang/slang-ir-legalize-varying-params.cpp:3369` — `packStageInParameters` packs every
  VaryingInput param into `<stage>Input` struct (:3431 `computeInput_0`), re-adds VaryingInput offset
  "so Metal emitter can emit [[stage_in]]" (:3471-3473). Shared Metal (:4346)/WGSL (:5134). NO
  kernel-stage guard.
- `source/slang/emission/slang-emit-metal.cpp:231-234` — emits ` [[stage_in]]` for VaryingInput param;
  `[[user(FOO)]]` via `_emitUserSemantic` :1611.
- Test: `tests/diagnostics/entry-point-mod-errors.slang` (master: DIAGNOSTIC_TEST, metal line has
  exit-code=0, no TODO). PR #14946 (OPEN) adds `no-downstream-validation` there with
  `TODO(#14959)` — this issue is its known-failure marker.

## Candidate approaches
### Approach A: Front-end — only SV semantics exempt from auto-uniform (RECOMMENDED)
- Where: `validateEntryPoint`, slang-check-shader.cpp:2672 (and packoffset handling :2844).
- Behaviour delta: on stages that cannot have varying inputs (compute/dispatch), a param whose only
  semantic is user-defined (or an ignored packoffset) falls through to the existing auto-uniform
  conversion → constant EntryPointParams buffer + warning E38040 (same as today's no-semantic path).
  System-value semantics still exempt → existing SV kernel-arg emission unchanged.
- Tradeoffs: one-line-ish condition change; fixes Metal AND WGSL AND GLSL at the producer (repo
  philosophy: fix the phase that made the wrong shape). Changes HLSL output for `: FOO` compute params
  (currently passed through verbatim; DXC accepts but the semantic is meaningless on compute) —
  mild cross-target behaviour change, consistent language semantics per #13209/#13832 direction.
- Risk: low-medium; run full slang-test + watch entry-point/varying tests on all targets.
- Secondary: make E38010 honest — strip the packoffset semantic or fold it into the same fallthrough
  (avoid double-warning noise with E38040).

### Approach B: Front-end — hard diagnostic for varying inputs on compute
- Where: same site; emit error instead of warn-and-convert (the "Slang should report a diagnostic"
  branch of the issue; aligns with open #13209 / #13832 policy tightening).
- Tradeoffs: breaking change for HLSL code that compiles today; needs maintainer policy call.
- Risk: medium (breaking); probably a follow-up after A if maintainers want strictness.

### Approach C: Metal-emitter kernel guard
- Where: slang-emit-metal.cpp:231 / packStageInParameters — route compute varying inputs to a buffer.
- Tradeoffs: consumer-side patch; masks identical WGSL/GLSL breakage; violates "don't fix in emit
  what the front end shaped wrong". Ruled out except as stopgap.

## Recommended path
**A** — `slang-check-shader.cpp:2672`: on stages without varying inputs, exempt only params with a
*system-value* semantic from the auto-uniform conversion; user semantics + ignored packoffset fall
through to uniform + E38040. Repro: `slangc repro.slang -target metal -entry computeMain -stage compute
-validate-with-downstream-compiler`. Accept when: Metal output has test4 in `EntryPointParams_0
constant*` buffer (no stage_in struct), WGSL/GLSL outputs no location-decorated compute input,
`tests/diagnostics/entry-point-mod-errors.slang` passes with downstream Metal validation (unblocks
removal of the `no-downstream-validation` TODO in PR #14946), no regressions in
tests/compute / entry-point tests across targets.

## Related
- #13209 (OPEN) front-end doesn't enforce per-stage varying rules; #13832 (OPEN) restrict entry-point
  passing modes — the diagnostic-strictness policy siblings.
- #13271 (OPEN) / PR #13284 (DRAFT, stalled) — Metal stage_in on demoted entry-point inner functions;
  same stage_in-misuse family, different mechanism.
- No duplicate of #14959 found.

## Sources
- Local repro on master 9e474b4d9 (4 param-shape variants, 5 targets via subagent).
- DeepWiki: auto-uniform classification in validateEntryPoint; HLSLSemantic blocks the no-semantic fallback.
- gh: PR #14946 open with TODO(#14959); #13209/#13832/#13271/#13284 related.
