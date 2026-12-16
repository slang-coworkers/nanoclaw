---
type: triage
---
# Triage: shader-slang/slang#15183 — A `static const` in a function that is initialized from a parameter compiles and reads a wrong value
Date: 2026-12-15 | bug | high | P2 | frontend (checker) with lowering involvement | duplicate: no (sibling class: #13435)

## What's broken / being requested
A function-local `static const int kLocal = x * 2;` where `x` is an enclosing-function parameter is
accepted with only `warning[E41033]: use of uninitialized value of type ''`; the compiled program
prints `twice(3)=1 twice(4)=1` instead of erroring (expected per issue) or printing 7/9. Reported by
csyonghe on master @ ee5122670 (Win11/MSVC); found while working on #15107.

## Repro (verified on fresh build, HEAD 12cd7048a, 2026-12-15)
File /workspace/agent/.repro-15183/twice2.slang (issue body shape):
```
int twice(int x) { static const int kLocal = x * 2; return kLocal + 1; }
export __extern_cpp int main() { printf("twice(3)=%d twice(4)=%d\n", twice(3), twice(4)); return 0; }
```
`build/Release/bin/slangc twice2.slang -target executable -o twice2 && ./twice2`
→ `warning[E41033] ... type ''` at 9:33, then `twice(3)=1 twice(4)=1`. Same warning on `-target spirv-asm`
(front-end bug; wrong value observable on CPU/executable).

## Codebase digest (verified by repro + `-dump-ir`; mechanism verified end-to-end)
1. **Checker gap (root cause):** `checkVarDeclCommon` (source/slang/semantic-checking/slang-check-decl.cpp:4114;
   `isStaticConst` :4141) folds the initializer via `_validateCircularVarDefinition` (:4168; `x*2` yields null),
   but the only rejection — E31226 `static-const-global-non-constant-init` (slang-diagnostics.lua:3537) — is
   gated `if (isStaticConst && isGlobalDecl(varDecl) && ...)` at :4180-4185, so function-local `static const`
   silently bypasses it. Second gap: `_initExprIsRuntimeValue` (:3948; DeclRefExpr case :3979-3997) flags mutable
   globals and impure calls only — a reference to an enclosing-function param/local returns false, so widening
   the gate alone is not enough.
2. **Lowering makes invalid cross-scope IR:** `visitVarDecl` → `isFunctionStaticVarDecl`
   (slang/lower-to-ir/slang-lower-to-ir.cpp:851) → `lowerFunctionStaticConstVarDecl` (:12254) →
   `lowerConstantDeclCommon` (:11954), which inserts at module scope (:11976) yet lowers the initializer there
   (:12027) producing module-scope `load(proxyVar)` / `mul` referencing an in-function param proxy var. Verified
   in `-dump-ir` (`### LOWER-TO-IR`: module-scope `let %1 = load(%2)` where `%2 = var` lives inside `twice`).
3. **Link-time re-homing produces the wrong value:** `cloneGlobalConstantImpl` (slang/ir-passes/slang-ir-link.cpp:659)
   + `addHoistableInst` (slang/ir/slang-ir.cpp:1806) relocate the cloned init into `twice`'s entry block BEFORE the
   `store(proxy, x)` prologue; `replaceGlobalConstants` (slang-ir-link.cpp:2755, run at slang-emit.cpp:1220) splices
   it into uses → kLocal = 0*2 → returns 1 for every call.
4. **E41033 `type ''`:** `checkForUsingUninitializedValues` (slang-lower-to-ir.cpp:16501 →
   slang/ir-passes/slang-ir-use-uninitialized-values.cpp:1620, diagnose :1330) catches the cross-scope read; the
   inst is the nameless param-storage var, and its `Ptr(Int)` type prints '' because `getTypeNameHint`
   (slang/ir/slang-ir.cpp:32 → slang-ir-util.cpp:865) has no pointer case.

## Candidate approaches
### Approach A (recommended): front-end diagnostic for runtime-dependent function-local `static const` initializers
- Where: slang-check-decl.cpp:4180 (extend the non-constant-init gate to function-local `static const`) +
  `_initExprIsRuntimeValue` :3948 (classify references to enclosing-function params/locals as runtime values).
- Behaviour delta: `static const int kLocal = x*2;` → error like E31226 ("initializer of a static const cannot
  use a parameter/local"), matching the issue's expected behavior; silent miscompile eliminated at the producer.
- Tradeoffs: small (~20-40 lines + tests); must not regress #14267 per-thread initializers
  (tests/cpu-program/static-const-initializer-calls-function.slang) — scope the check to param/local DeclRefs,
  not blanket "must be constant". Fix the phase that makes the bad shape (front end validates user code).
- Risk: low. Same fix can cover siblings #15177 (mutable global in initializer → internal error today) and
  #13435's direct-reference variant; coordinate wording.
### Approach B: assert/error at lowering
- Where: slang-lower-to-ir.cpp:11954-12041 — reject or SLANG_RELEASE_ASSERT when a function-local static const
  initializer doesn't fold and references non-global IR.
- Behaviour delta: internal-error instead of miscompile; but diagnostics belong in the front end (repo
  methodology), and the message can't name the user-level rule. Not preferred.
### Approach C: make it legal (C++-style per-call / lazy-init semantics)
- Where: lowering + all backends.
- Behaviour delta: prints 7/9. A language design change (Slang models function-local static const as a
  module-scope compile-time constant, HLSL-style; SPIR-V/WGSL have no lazy init). Ruled out by the issue's own
  expected behavior and cross-target cost.

## Recommended path
Mechanism: the checker never rejects a function-local `static const` initializer that references enclosing
function params/locals (E31226 gate is `isGlobalDecl`-only, slang-check-decl.cpp:4180; `_initExprIsRuntimeValue`
:3948 misses param/local refs — verified by `-dump-ir` + fresh-build repro above); lowering then hoists it to
module scope producing cross-scope IR, and link-time re-homing reads the param store's garbage.
Fix: Approach A. Repro: `slangc twice2.slang -target executable -o twice2 && ./twice2`.
Accept when: the sample errors with a diagnostic naming the static const initializer rule; existing
constants/static-const tests (incl. static-const-initializer-calls-function.slang) stay green.
Size: ~20-40 changed lines + 1-2 test files (a diag test like tests/language-feature/constants/static-const-*.slang).

## Sources
- Fresh-build repro + IR dump: /workspace/agent/.repro-15183/ (twice2.slang, ir-dump.txt)
- Shared wiki: concepts/slang-language-scope-lookup-and-declaration-checking.md (#13435, PR #13718 open —
  lookup-boundary for local *types*, does NOT cover direct function-body static const);
  concepts/slang-compiler-ir-phis-and-global-value-placement.md (global-value placement machinery).
- DeepWiki: function-local static const lowers to module-scope globalConstant (compile-time semantics);
  #14267/#14150 are the calls-in-initializer family.
- Siblings in the static-const-initializer bug family: #13435, #14453, #15177, #15181, #14280, #15025.
