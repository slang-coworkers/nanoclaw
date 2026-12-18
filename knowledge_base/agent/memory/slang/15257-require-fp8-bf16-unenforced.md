---
type: triage
---
# Triage: shader-slang/slang#15257 — Capability `[require]` on FloatE4M3/FloatE5M2/BFloat16 not enforced
Date: 2026-12-17 | bug | high | P2 | frontend/capability-system | Duplicate: no (shared-cause tracker; per-target: #14766 GLSL, #14159 Metal, #14186 WGSL)

## What's broken
Type-level `[require]` attrs on the fp8/bf16 builtin types are silently satisfied on every target, so
HLSL/Metal/WGSL emit invalid code with exit 0 and GLSL/C++ hit E99999. Filed by maintainer skiminki-nv;
reproduced by me on fresh top-of-tree build (HEAD 24b858e17, rebuilt slangc).

## Repro (verified by me, build/Release/bin/slangc, rebuilt 2026-12-17)
- Issue reproducer: spirv/cuda/hlsl/metal/wgsl exit 0 (hlsl/metal emit `FloatE4M3Type`, wgsl emits `array<>`),
  glsl exit 2 `E99999 unhandled type`, cpp exit 2 `E99999 unhandled type for C/C++ emit`. Matches the issue table.
  spirv passes SLANG_RUN_SPIRV_VALIDATION=1. Files in /workspace/agent/.repro-15257/.
- Deciding experiment (user struct, same attrs): `[require(spvFloat8EXT)]` alone → E36107 on hlsl/metal/wgsl/glsl
  (and cuda). Adding the builtin's second attr `[require(cuda_sm_8_9)]` → **silent rc=0 on all six targets**.
  Same for the BFloat16 pair. => propagation and checking WORK; the joined requirement set is vacuous.

## Mechanism (verified by experiment + capdef lines, not hypothesis)
- Multiple `[require]` attrs on one decl are OR-joined into the inferred requirement set
  (source/slang/semantic-checking/slang-check-decl.cpp:23656, `getDeclaredCapabilitySet`).
- Propagation works: DeclRefType use sites reach the struct decl via `CapabilityDeclReferenceVisitor`
  (slang-check-decl.cpp:23116 `processReferencedDecl`), per-entry-point check at
  slang-check-shader.cpp:1882 `validateEntryPointCapabilities` → E36107.
- The leak is capability ALGEBRA: the public version alias `cuda_sm_8_9` (slang-capabilities.capdef:2375)
  = `_cuda_sm_8_9 | cuda_sm_8_0`, transitively `cuda_sm_6_0 = _cuda_sm_6_0 | cuda_sm_5_0 | sm_4_1` (:2360)
  and `sm_4_1_version = _sm_4_1 | _GLSL_150 | spirv_1_0 | _cuda_sm_6_0 | metal | wgsl | cpp | llvm` (:1835).
  So the OR-joined set contains atoms whose target keys cover metal/wgsl/cpp/llvm/GLSL — the set is
  `isIncompatibleWith` nothing (slang-capability.cpp:618-637 target-key-overlap test), so E36107 never fires.
  The `def _cuda_sm_8_9 : _cuda_sm_8_0` chain (:268) is CUDA-only; only the public ALIAS leaks.
- DeepWiki incorrectly claims cuda_sm_* version chains don't include other targets' baselines — refuted by
  the capdef text ("and related capabilities of other targets") and by the silent-hlsl experiment.

## Codebase digest
- Declarations: core.meta.slang:1784-1785 (FloatE4M3), 1800-1801 (FloatE5M2), 1816-1817 (BFloat16).
- Working precedents: `BuiltInTriangleIntersectionAttributes` hlsl.meta.slang:21318 (target-set + restrictive
  feature atom conjunction); `alias atomic_bfloat16 = _cuda_sm_9_0` capdef:2388 (strict CUDA-only feature alias,
  exactly the shape needed here); cooperative_matrix conjunctions hlsl.meta.slang:32545+ (restrict via 2nd atom).
- `double` is NOT capability-gated at all (BaseType, no [require]); metal/wgsl guard it in emitters (E99997) —
  different mechanism, not a precedent.

## Candidate approaches
### A (recommended): strict CUDA-only requirement atoms at the declaration site
- Where: slang-capabilities.capdef (add ~2 feature aliases, `alias cuda_fp8 = _cuda_sm_8_9;` /
  `alias cuda_bfloat16 = _cuda_sm_8_0;`, precedent atomic_bfloat16:2388) + core.meta.slang:1785/1801/1817
  (swap `cuda_sm_8_9`→strict alias, `cuda_sm_8_0`→strict alias).
- Behaviour delta: hlsl/metal/wgsl/glsl/cpp get E36107 at the type use; spirv unchanged; cuda rc=0
  (low profiles get existing E41012 implicit-upgrade warning, observed with -profile sm_5_0).
- Verified by experiment: user struct with `[require(spvFloat8EXT)] [require(_cuda_sm_8_9)]` → E36107 on
  hlsl/metal/wgsl/glsl, rc=0 on spirv+cuda. Same for `_cuda_sm_8_0`/`spvBFloat16KHR` pair. The public alias
  avoids the E36113 internal-name warning that raw `_cuda_sm_8_9` triggers.
- Tradeoffs: names 3 decl attrs only; class-wide (any use of these types); no checker change.
- Risk: low. Must confirm spirv/cuda outputs of the real reproducer stay valid (acceptance below), and
  no meta-module warning leaks from the new alias (public alias avoids E36113).
- Size: ~15 changed lines → single PR, no stack.
### B: stop cross-target leakage in public cuda_sm_* version aliases (capdef)
- Wrong layer: "[Version]" aliases are a deliberate cross-target equivalence design for profile requirements;
  changing them rejects currently-valid programs using `[require(sm_4_1)]`-class atoms. Ruled out.
### C: tighten CapabilitySet::isIncompatibleWith to also fail on absent feature atoms
- Wrong layer: OR-alternatives are flattened into one atom set; the checker cannot know the intended
  alternative grouping, so stricter checks would break legitimate OR requirements. Producer (the attr atoms)
  makes the bad state.

## Recommended path
Mechanism: OR-joining `spvFloat8EXT` with the cross-target public alias `cuda_sm_8_9`/`cuda_sm_8_0` produces a
requirement set whose target keys cover every target, so `validateEntryPointCapabilities`' target-key check can
never fail (verified by user-struct experiments above on fresh master build; command: slangc uc.slang -entry
computeMain -stage compute -target hlsl).
Approach A. Files: slang-capabilities.capdef (+2 aliases near :2388), core.meta.slang:1785,1801,1817.
Repro: slangc test.slang -entry computeMain -stage compute -target <hlsl|metal|wgsl|glsl|cpp> -o out (issue body).
Accept when: all five unsupported targets give a capability diagnostic at the FloatE4M3/FloatE5M2/BFloat16 use
site; `spirv` output still passes SLANG_RUN_SPIRV_VALIDATION=1; `cuda` still compiles the reproducer rc=0;
existing test suites (incl. tests/hlsl-intrinsic/scalar-fp8.slang) unaffected.
Recommended: strict-feature-alias at the decl site — it fixes the class at the producer, keeps the checker and
version-alias design untouched, and is already proven by experiment.
Follow-ups (NOT in scope of the fix): (1) same vacuous single `[require(cuda_sm_8_0)]` on hlsl.meta.slang:30783;
(2) globals not referenced by any entry point are never target-checked (family #13995);
(3) emitter-side unhandled-type diagnostics instead of E99999/garbage for exotic types (#14159/#14186/#14766).

## Sources
- Issue body + per-target issues #14766, #14159, #14186 (linked in body).
- Shared wiki: struct-field-and-type-capability-gating (#10232/PR #14332), capability-inference concept pages.
- Local experiments (fresh build at 24b858e17), capdef/meta.slang line reads, two explore subagents.
