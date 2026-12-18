---
type: triage
---
# Triage: shader-slang/slang#15291 — __isFloat() returns true for half and double, not only for float
Date: 2026-12-17 | Category: bug (+ design question) | Severity: medium | Priority: P2 | Component: IR (peephole fold) / core-module

## What's broken
`__isFloat<T>()` (kIROp_IsFloat) folds via `isFloatingType(elementType)` — true for half AND double —
while `__isHalf<T>()` is exact (`== kIROp_HalfType`). Callers reading the name get wrong results for
half/double. Demonstrated consequence: scalar `double fma(d,d,d)` on `-target hlsl` emits `mad`
(unfused) instead of the double-only `fma` intrinsic; per #2200, `mad` is not `fma` for double.
No `__isDouble` predicate exists on ToT 3e68cd487.

## Repro (verified 2026-12-17, freshly built slangc from 3e68cd487)
- `fma_double.slang` (arg from SV_DispatchThreadID — non-constant, avoids constant-fold masking):
  `slangc -target hlsl -stage compute -entry computeMain fma_double.slang` → `mad(a_0, b_0, c_0)` ✅ bug
- float scalar → `mad` (correct/intended); probe `if (__isFloat<double>()) o[0]=1.0` → emits `1.0f` (fold true).
- Regression confirmed by git history: pre-#3525 (a16f712bb^, 2024-02) hlsl.meta.slang declared
  `double fma(double,double,double)` → HLSL `fma` intrinsic (correct for double). #3525 "Implement basic
  GLSL built-in functions" (2024-02-07) added the generic gate `__isFloat<T>() || __isHalf<T>() → mad`;
  the fold makes `__isFloat<double>` true, so double silently regressed to `mad` while float/half got fixed.

## Codebase digest (file:line pointers, ToT 3e68cd487)
- Fold: source/slang/ir-passes/slang-ir-peephole.cpp:2057-2109 shared predicate block;
  IsFloat → `isFloatingType(elementType)` at :2091 (half+double true); IsHalf exact at :2094. No IsDouble case.
- Definitions: source/slang/core.meta.slang:4056-4087 (`__isFloat_impl` = `__intrinsic_op($(kIROp_IsFloat))`,
  early-inline wrappers; no `__isDouble`).
- IR ops: source/slang/ir/slang-ir-insts.lua:3143-3146 (IsFloat/IsCoopFloat/IsHalf; no IsDouble);
  stable-names slang-ir-insts-stable-names.lua:569-570 (IsFloat=585, IsHalf=586; predicate IDs 583-589 used, 904 taken).
- Callers: `__isFloat<` — hlsl.meta.slang ×56, glsl.meta.slang ×8 (7748..8213); `__isHalf<` hlsl ×26.
- Scalar fma gate: hlsl.meta.slang:12218-12222. Vector/matrix arms had NO gate (the #15289 bug).
- Broad-meaning callers sampled: `all()` :8544-8554 (OpFUnordNotEqual for any FP), `dot` :11018-11029,
  llvm bool-cast :8564 — these intend "any floating type"; a blanket semantics flip breaks them.
- Precise-gate precedent (PR #13779): glsl.meta.slang:9404, 9429, 9466, 9512 (`__type_equals<T, double>()`).

## In-flight work (critical context)
- **PR #15293** (jkwak-work, OPEN, opened 2026-12-17T22:38Z) "Use mad for non-double fma on HLSL and add
  __isDouble": adds kIROp_IsDouble + `__isDouble<T>()` + inverts all three fma gates to
  `if (__isDouble<T>()) fma; else mad;` + tests (fma-scalar-double.slang, fma-vector-matrix.slang).
  "Fixes #15289, Related to #15291". → Covers #15291's demonstrated repro entirely, without changing
  __isFloat semantics. Touches slang-ir-peephole.cpp — any further fold change must stack on it.
- **PR #13779** (prior chain, still OPEN, unmerged): "Select HLSL fma only for double, mad for float/half"
  — same scalar gate fix via `__type_equals`; superseded in spirit by #15293 (which uses the new predicate).
- PR #15200 (open) also adds case labels to the same IsInt/IsFloat/IsHalf peephole switch — mild merge overlap.
- Prior verdict (#13773 triage class, shared wiki): __isFloat = "any floating type" is BY DESIGN; fix
  float-only-intent callers with precise gates; do NOT change __isFloat semantics.

## Candidate approaches
### A: Reporter's full proposal — make __isFloat float-only, add __isFloatingPoint for the broad meaning, audit all 64 callers
- Where: core.meta.slang:4056; peephole :2091 (exact kIROp_FloatType compare); 56+8 call sites.
- Behaviour delta: every caller's meaning changes; each of the 64 sites must be re-classified
  (sampled sites like `all()` :8544 intend ANY-float and would silently break).
- Tradeoffs: name finally matches meaning; largest blast radius; internal-breaking change to meta API.
- Risk: any missed site = reverse silent miscompile; >100 changed lines → stack territory.
### B: Keep semantics; precise predicates at float-only-intent callers (prior verdict; what PR #15293 does)
- Where: hlsl.meta.slang fma gates (in #15293); future callers use __isDouble/__type_equals.
- Behaviour delta: minimal; demonstrated repro fixed.
- Tradeoffs: the misleading name remains a trap for new callers.
- Risk: latent wrong gates remain until each caller is checked.
### C: B + documentation + one-time audit sweep (recommended)
- Where: core.meta.slang:4056 doc comment on __isFloat ("true for ANY floating type: half, float, double");
  grep-sweep the 56+8 `__isFloat<` sites for float-only-intent gates, fix any found with __isDouble/
  __type_equals (fma was one; verify no others); optionally add __isFloatingPoint as a readable alias.
- Behaviour delta: none unless the audit finds another wrong gate (then it's a real bug fixed).
- Tradeoffs: small, incremental, no silent flips; trap neutralized by naming + docs going forward.
- Risk: audit cost only; low.

## Recommended path
Mechanism: kIROp_IsFloat folds via isFloatingType (slang-ir-peephole.cpp:2091), so the #3525 fma gate
(verified by the repro above + git history) misdispatches double — but the fold itself is by-design.
- Demonstrated fma repro: already fixed by in-flight PR #15293 (by the reporter); no bot fix needed or
  requested. Re-check: after #15293 merges, re-run the repro; expect `fma(a,b,c)` for scalar double.
- Remaining ask (semantics change A): needs maintainer direction — it reverses the standing #13773-triage
  verdict and sampled callers (all():8544, dot:11018) rely on the broad meaning, so A without the full
  audit silently breaks them. Recommend C; A only if maintainers accept the 64-site audit cost.
- Acceptance for the fma facet (owned by #15293): scalar double → `fma($0,$1,$2)` in -target hlsl output;
  float/half scalar+vector+matrix → `mad`; tests fma-scalar-double.slang / fma-vector-matrix.slang pass.

## Sources
- Live: issue #15291 (jkwak-work, self-assigned, no labels, no comments at triage time); PR #15293;
  PR #13779 (open); #13773 (open, SPIR-V fma — NOT a duplicate: different backend/facet);
  #15289 (our group's parked triage, session sess-1797545374411-xgumuv); #2200 (closed).
- Shared wiki: 1792503417674 (#13773 mechanism), 1792507691855 (don't fix __isFloat itself),
  1795015209966 (constant-masking trap; __isDouble absence note — now outdated by #15293).
- DeepWiki: IsDouble recipe (insts.lua + new stable ID + core.meta.slang + peephole case);
  __type_equals precedent for exact-type gates.
- Labels applied: reproduced, regression (double facet, born #3525 2024-02-07). Type set: Bug.
