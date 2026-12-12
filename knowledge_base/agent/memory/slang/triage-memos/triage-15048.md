---
type: triage
title: "shader-slang/slang#15048 — HitObject requires hlsl_nvapi on HLSL even with native DXR HitObject (E41012)"
---

# Triage: shader-slang/slang#15048 — HitObject spurious hlsl_nvapi E41012
Date: 2026-12-11 | bug | medium | P2 | frontend (capability inference/diagnostics)
Reporter: skallweitNV (core team). RTG label + Type=Bug already set by reporter — untouched.

## What's broken
On HLSL/DXIL, any HitObject use drags `hlsl_nvapi` into the entry point's required
capabilities, so E41012 "profile implicitly upgraded" names `hlsl_nvapi` even when the
native DXR 1.3 path (`ser_hlsl_native`, SM 6.9) is used and the emitted HLSL contains
zero NVAPI. Breaks `-warnings-as-errors` builds (slang-rhi RT tests with NVAPI disabled).

## Repro (VERIFIED 2026-12-11 on master 986e2f3d8, fresh build2/Release slangc 2026.24-2-g986e2f3d8)
```
slangc repro.slang -target hlsl -profile lib_6_9 -capability ser_hlsl_native -entry rayGenHitObject -stage raygeneration -o out.hlsl
```
All 4 rows of the issue reproduce exactly:
- HitObject + ser_hlsl_native → E41012 names `hlsl_nvapi` (the bug)
- HitObject, no capability → names `hlsl_nvapi + ser_hlsl_native`
- MaybeReorderThread(uint,uint) + ser_hlsl_native → clean
- MaybeReorderThread(uint,uint), no capability → names only `ser_hlsl_native`
Emitted HLSL confirmed native: `dx::HitObject::MakeNop()`, `.IsNop()`; no NVAPI calls.
Minimal isolations: `HitObject hit; hit.IsNop()` alone fires it; `MakeNop()` alone ALSO
still fires it (names hlsl_nvapi) despite its already-split requires.

## Codebase digest (file:line at 986e2f3d8)
- `alias ser = raytracing + GL_EXT_shader_invocation_reorder | ser_nvapi | ser_dxr | cuda`
  — source/slang/slang-capabilities.capdef:1442 (4-way disjunction of alternative impls).
  `ser_nvapi = raytracing + hlsl_nvapi` (:1428); `ser_hlsl_native : _sm_6_9` (:1432);
  `ser_dxr = raytracing + ser_hlsl_native` (:1436); concrete stage aliases exist for DXR
  only: `ser_dxr_raygen_closesthit_miss` (:2883), `ser_dxr_raygen` (:2887). No ser_nvapi_* stage aliases.
- Require inventory (hlsl.meta.slang): SPLIT already — MakeNop (:25382-25384),
  Invoke; COMBINED abstract-ser form still on — TraceRay (:24488), IsMiss/IsHit/IsNop
  (:25611/:25642/:25673), MakeMiss (~:25263), ReorderThread(uint,uint) (:27814),
  ReorderThread(HitObject,uint,uint) (:27865), ReorderThread(HitObject) (:27906).
  MaybeReorderThread wrappers use clean `[require(hlsl, ser_dxr_raygen)]` (:27943,:27954).
- Capability representation: `CapabilityStageSet` holds ONE atomSet
  (slang-capability.h:78-83); `addUnexpandedCapabilites` (slang-capability.cpp:~519)
  UNIONS all disjunction branches → requiring abstract `ser` demands hlsl_nvapi AND
  ser_hlsl_native simultaneously on HLSL.
- E41012 emitted from `validateEntryPointCapabilities` (slang-check-shader.cpp:~2039);
  addedAtoms = combined inferred − target.
- [require(A,B)] semantics (subagent-verified with live probes): B is filtered through A
  per (target,stage) BUCKET — the whole hlsl family shares one `hlsl` bucket — and
  stacked require lines union within a bucket. So MakeNop's split lines still union
  {hlsl_nvapi-leaf, ser_hlsl_native-leaf} into the shared hlsl bucket. **No
  require-line-only edit can make both native-hlsl and nvapi compiles clean.**
- ABI choice is emit-time and correct: slang-emit-hlsl.cpp:2017-2048 picks
  NvHitObject vs dx::HitObject from target caps; __target_switch specialization matches
  original caps (slang-ir-specialize-target-switch.cpp) — emitted code is right; only the
  capability requirement/warning is spurious.
- Precedent: #9777 fixed the SPIR-V twin by re-parenting NV under EXT + filtering
  alternative vendor atoms out of the upgrade warning. hlsl_nvapi and ser_hlsl_native are
  TRUE SIBLINGS under hlsl — re-parenting unavailable.

## Candidate approaches
### Approach A: sibling-branch filtering in the E41012 upgrade computation (RECOMMENDED)
- Where: validateEntryPointCapabilities / added-atom computation
  (slang-check-shader.cpp:~2039) + a slang-capability.cpp helper that, given the target
  set and the joined inferred set, drops atoms reachable only through a disjunction
  branch of a common abstract alias when another branch is already satisfied
  (here: target satisfies ser_dxr branch of `ser` → drop ser_nvapi-only atoms like
  hlsl_nvapi). Extends the #9777 alternative-atom filter precedent to sibling branches.
- Behaviour delta: E41012 (and the implicit profile upgrade) no longer adds hlsl_nvapi
  when ser_hlsl_native satisfies the SER requirement; nvapi path mirrors.
- Tradeoffs: small, localized, directly kills the reported symptom; but the joined
  CapabilitySet still over-approximates (other consumers of the joined set keep the
  union) — heuristic at the diagnostic/elevation boundary, not the representation fix.
- Risk: filter must key on abstract-alias branch membership, else it could mask genuine
  missing-capability warnings; moderate test surface.
- Size: ~60-100 lines + diagnostic tests; single PR.

### Approach B: disjunction-preserving CapabilitySet (systemic root fix)
- Where: slang-capability.h:78-93 / slang-capability.cpp — make CapabilityStageSet hold
  the "LinkedList of all disjoint sets" its comment already describes; satisfaction =
  target satisfies ≥1 branch. Root-fixes this issue, #14988's propagation half, and the
  #11997 design blocker.
- Tradeoffs: principled, fixes the whole class; but large blast radius across capability
  join/inference/satisfaction and every [require] consumer; >100 lines, likely a stack;
  design sign-off belongs to #11997 (jkwak-work assignee).
- Risk: capability-system-wide behaviour change; needs maintainer design convergence.

### Approach C: per-intrinsic require re-gating (RULED OUT)
- Converting remaining combined requires to split per-target lines (the MakeNop pattern)
  CANNOT fix this: the hlsl-family single-bucket union merges the nvapi and hlsl lines'
  second args regardless (proven: MakeNop alone still warns on master). Recording as the
  load-bearing constraint so the fixer doesn't try it.

## Recommended path
Approach A (~60-100 LOC + tests, one PR); track Approach B in #11997 (link, don't absorb).

## Sources
- Prior verified root cause: memory/issues/11997.md (2026-11-16, master cdca151fb) — same
  disjunction-union mechanism; #15048 is effectively the E41012 split-out I offered there.
- #14988 (memory/issues/14988.md): sibling symptom — E41012 upgrade is diagnostic-only and
  never reaches __target_switch matching.
- Wiki: slang-compiler-capability-check-scope-and-core-intrinsic-changes.md;
  learning 1782889962730 (E41012 static-require vs emit-time gate).
- Related PRs/commits: #9777 (SPIR-V twin fix), #11907, #9744, #12559.
