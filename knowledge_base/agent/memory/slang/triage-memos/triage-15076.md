---
type: triage
title: "Triage: shader-slang/slang#15076 — Generic inference fails for sized-to-unsized structured-buffer arguments"
---
# Triage: shader-slang/slang#15076 — Generic inference fails for sized-to-unsized structured-buffer arguments
Date: 2026-12-12 | Category: bug | Severity: medium | Priority: P2 | Component: frontend (generic inference / semantic checking)

## What's broken
`first(input)` where `input: StructuredBuffer<uint>` and `first<T>(__UnsizedStructuredBuffer<T> buffer)` fails inference with E30439 (`generic-parameter-could-not-be-inferred`). `first<uint>(input)` compiles, so the sized→unsized coercion exists but inference (unification) can't see through it.

## Repro (CONFIRMED on master 2fe4b3bdc, rebuilt slangc)
```
StructuredBuffer<uint> input;
RWStructuredBuffer<uint> output;
T first<T>(__UnsizedStructuredBuffer<T> buffer) { return buffer[0]; }
[shader("compute")][numthreads(1,1,1)]
void main() { output[0] = first(input); }
```
`slangc repro.slang -target hlsl -entry main` → E30439 naming `T`. With `first<uint>(input)` → clean compile. Also seen with `__UnsizedByteAddressBuffer` presumably (same bridge pattern); not separately repro'd.

## Codebase digest
- Both buffer types are sibling `__magic_type` structs from one meta loop: `source/slang/hlsl.meta.slang:6690-6695` (unsized deliberately drops `: IArray<T>` — no inheritance edge between sized and unsized).
- The only bridge is the unsized type's ctor: `__intrinsic_op(kIROp_SizedBufferToUnsizedBuffer) __implicit_conversion(kConversionCost_GenericParamUpcast) __init(StructuredBuffer<T,L> buffer)` — `hlsl.meta.slang:6701-6705`. User-defined implicit-conversion ctor, NOT a subtype witness (pattern shared with `__UnsizedByteAddressBuffer`).
- Inference seeds constraints via `TryUnifyTypes` (`slang-check-constraint.cpp:4398`, called from `slang-check-overload.cpp:3047`). For differing DeclRefTypes, `TryUnifyTypesByStructuralMatch` (`slang-check-constraint.cpp:3922`) only walks declared inheritance facets (:3978-4006) → returns false → T unsolved → E30439.
- Implicit conversions are never consulted during unification — flagged as TODO at `slang-check-overload.cpp:3026-3036`. Only `_coerce`-based coercion solving exists, and only for explicit `TypeCoercionConstraintDecl`s (`findTypeCoercionWitnessForSubstitutedConstraint`, `slang-check-constraint.cpp:466-551`).
- When T is explicit, `_coerce` initializer path applies the ctor: `slang-check-conversion.cpp:2756-3155` (cost `kConversionCost_GenericParamUpcast` = 1, `slang-ast-support-types.h:95`).
- Machinery landed wholesale in e3e5e4a15 (#14630, 2026-11-20); inference through an unsized param plausibly never worked → not a regression.
- Tests: `tests/language-feature/unsized-buffers/` (conversions.slang, generic-layout.slang — infers from a SIZED param only; matrix-conversion.slang). No test covers inference through an unsized param.

## Candidate approaches
### Approach A: Ctor-driven unification fallback (general)
- Where: `TryUnifyTypes` (`slang-check-constraint.cpp:~4680`, last-resort before `return false`) — when direct unification fails and the target DeclRefType has `__implicit_conversion` ctors, unify the argument type against each such ctor's parameter type. Mirrors the existing hint pattern (vector/scalar hint :4579-4618, uniform-group unwrap :4620-4631): a hint, non-binding; post-inference coercion still validates.
- Behaviour delta: `StructuredBuffer<uint>` vs `__UnsizedStructuredBuffer<T>` → ctor param `StructuredBuffer<T,L>` unifies → T=uint. Fixes ALL sized/unsized pairs (StructuredBuffer, ByteAddressBuffer, future ones) and any other implicit-ctor bridge, present and future, without naming magic types.
- Tradeoffs: principled (declared conversion is the source of truth — no magic-name trivia); matches the code's own TODO. Risks: language-wide inference semantics change (conversion-driven inference becomes possible generally — a design question some languages answer "no"); perf cost on failed unifications (ctor lookup); needs care when multiple implicit ctors exist (require unique/consistent solution or treat as no-hint).
- Risk: medium blast radius; guarded because it only activates where inference currently fails outright.
### Approach B: Targeted sized↔unsized hint in unification
- Where: `TryUnifyTypesByStructuralMatch` or `TryUnifyTypes` — special case: one side `HLSLUnsizedStructuredBufferType` (AST subclass of `HLSLStructuredBufferType`, `slang-ast-type.h:389`) and other the sized counterpart → unify element types. Same for byte-address pair.
- Behaviour delta: same fix, scoped to the buffer pairs only.
- Tradeoffs: smallest change (~40-60 lines), zero risk to unrelated inference; but hardcodes magic-type trivia (per repo methodology, needs a strong invariant) and won't cover future bridged types automatically.
- Risk: low blast radius; precedent exists (vector/scalar and uniform-group hints are equally targeted).
### Approach C: Inheritance edge (unsized : sized) in hlsl.meta.slang — RULED OUT
- Would make the existing facet walk pick it up, but unsized buffers deliberately drop `IArray<T>`/`length`; an inheritance edge reintroduces the shape the design excludes. Constraint that ruled it out: the `$(unsized ? "" : " : IArray<T>")` splice at hlsl.meta.slang:6695.

## Recommended path
Approach A (ctor-driven unification fallback in `TryUnifyTypes`, guarded to `__implicit_conversion` ctors, hint-semantics: failures of the follow-up coercion still reject the candidate). It fixes the class of inputs (any implicit-conversion bridge driving generic inference), uses the declared conversion as the single source of truth, and matches the TODO already in the code. If maintainers prefer minimal scope, Approach B is the narrow fallback. Est. size: A ≈ 80-150 changed lines (single PR, under stack threshold); B ≈ 40-60. Repro command above; acceptance: repro compiles with T=uint inferred, `first<uint>(input)` still compiles, existing unsized-buffers + generics test suites pass, plus a new regression test `tests/language-feature/unsized-buffers/generic-inference.slang` covering the exact issue shape (and ideally the ByteAddressBuffer variant).

## Sources
- Local code: hlsl.meta.slang:6690-6705; slang-check-constraint.cpp:3922-4023, 4398-4688, 466-551; slang-check-overload.cpp:3026-3036, 3047; slang-check-conversion.cpp:2756-3155; slang-ast-support-types.h:95.
- DeepWiki Q&A: TryUnifyTypes hint mechanisms (vector/scalar, uniform-group) confirmed; ctor-bridge is the established pattern (byte-address analog); TypeCoercionConstraintDecl is a separate explicit-constraint mechanism, not applicable here.
- History: all machinery in e3e5e4a15 (#14630). Duplicates: none found.
