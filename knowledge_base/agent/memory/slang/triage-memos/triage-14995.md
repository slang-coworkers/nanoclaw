---
type: triage
---
# Triage: shader-slang/slang#14995 — Reflection cannot specialize groupshared parameters with interface argument types
Date: 2026-12-10 | Category: bug | Severity: medium | Priority: P2 | Component: frontend (reflection + overload resolution) | Duplicate: no
Reporter: tangent-vector (MEMBER, core team). Reproduced on fresh top-of-tree Debug build — exact 9/9 matrix matches the report.

## What's broken
`FunctionReflection::specializeWithArgTypes` returns null for `shared<T:IFoo>(groupshared T x)` / `sharedConst<T:IFoo>(const groupshared T x)` when the argument type is the reflected interface `IFoo` (via `findTypeByName("IFoo")` or a struct field of interface type `Holder.value`). Concrete `Foo` works everywhere; non-groupshared `ordinary<T:IFoo>(T x)` works for all three types. Same in legacy/2025/2026 sessions.

## Root cause (verified by reproduction + code trace)
NOT groupshared-specific. It is (generic inference) x (interface/existential arg) x (by-ref param). `inout`/`__ref` params fail identically.

Chain:
1. `Linkage::specializeWithArgTypes` (source/slang/slang-session.cpp:730) builds bare placeholder `VarExpr` args (checked type = reflected type, isLeftValue=true, no name/declRef) and runs `CheckInvokeExprWithCheckedOperands` -> `ResolveInvoke`.
2. `ResolveInvoke` opens EVERY existential argument (source/slang/semantic-checking/slang-check-overload.cpp:3581-3584): `maybeOpenExistential` (slang-check-expr.cpp:291) rewrites the IFoo placeholder into `ExtractExistentialValueExpr` of a fresh opened type X (`ExtractExistentialType`, prints as `...This`).
3. Generic inference binds T = X (not IFoo); witness X:IFoo solves fine.
4. groupshared implies a by-ref passing mode (RefReadWrite/RefReadOnly via `getExplicitlyDeclaredParamPassingMode`, source/slang/lower-to-ir/slang-lower-to-ir.cpp:3798-3856; `HLSLGroupSharedModifier` on the ParamDecl, slang-ast-modifier.h:784). Before `CompleteOverloadCandidate`, ResolveInvoke UNDOES the opening for by-ref params (slang-check-overload.cpp:3996-4017): `arg = extractExistentialExpr->originalExpr` — restores the raw IFoo placeholder, but T stays bound to X.
5. `coerceArgToParam` (slang-check-overload.cpp:918) -> `_coerce` (slang-check-conversion.cpp:1814) must convert IFoo -> X: no subtype witness (fromIsToWitness fallback at :2506 accepts only TypeEqualityWitness) -> E30019-style mismatch diagnostic -> swallowed by the reflection sink -> null return.

Side note: surface-level `inoutF(v)` with an IFoo arg fails the same way — that is a language-semantics design question (whether by-ref existential binding should be allowed), not clearly a bug; out of scope here.

## Candidate approaches
### Approach A: skip existential opening for reflection placeholders (RECOMMENDED, ~10-15 lines)
- Where: call site slang-check-overload.cpp:3581-3584 (or inside `maybeOpenExistential`, slang-check-expr.cpp:291). Hoist static `isSpecializeWithArgTypesPlaceholder` (slang-check-expr.cpp:8022) to slang-check-impl.h.
- Behaviour delta: placeholder args keep their reflected type; inference binds T = IFoo; constraint IFoo:IFoo already solves today (proven by working `ordinary` case); no undo fires (arg is not ExtractExistentialValueExpr); coercion is identity; `checkArgumentOfGroupSharedParam` (slang-check-expr.cpp:8078) already bypasses placeholders.
- Tradeoffs: zero language-semantics change; reflection-path-only; fixes all by-ref modes on that path.
- Risk: very low — placeholders are built only by Linkage::specializeWithArgTypes.

### Approach B: bind by-ref params against the pre-open argument type
- Where: inference seeding loop, slang-check-overload.cpp:3008-3020 — look through `ExtractExistentialValueExpr::originalExpr` for by-ref params so T binds IFoo.
- Behaviour delta: also repairs surface `inoutF(v)` with interface args.
- Tradeoffs: changes SURFACE language semantics; needs maintainer decision on whether by-ref existential binding is intended.
- Risk: medium — touches overload resolution for all calls.

### Approach C: re-map T at the undo site
- Where: slang-check-overload.cpp:3996-4017.
- Tradeoffs: messy; patches a symptom after inference already committed. Not recommended.

## Recommended path
Approach A — name: skip maybeOpenExistential for specializeWithArgTypes placeholders.
Files: source/slang/semantic-checking/slang-check-overload.cpp:3581-3584 (guard) + slang-check-expr.cpp:8022 (hoist helper to slang-check-impl.h).
Repro: reflection unit test loading the issue module via ISession::loadModuleFromSourceString, then specializeWithArgTypes(1,&t) for the 3 functions x 3 types (IFoo, Holder.value, Foo) — all 9 must return non-null with int return type. Existing harness: tools/slang-unit-test/unit-test-function-reflection.cpp.
Accept when: all 9 calls resolve (legacy/2025/2026 sessions), no regressions in slang-unit-test + reflection tests.
Size: ~10-15 changed lines + test. Single PR, no stack.

## Sources
- Reproduced locally on fresh top-of-tree Debug build (checkout libslang.so was 11 days stale; rebuilt first).
- DeepWiki: confirmed placeholder design intent (typed l-values, type-only) and the open/undo invariant in ResolveInvoke.
- Duplicate search: no dup (#5378 closed 2024, different failure modes).
