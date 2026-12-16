---
type: triage
---
# Triage: shader-slang/slang#15196 — Generic half conversion
Date: 2026-12-15 | feature-request | low severity | P3 | Component: modules (core module)

## What's being requested
A generic differentiable constructor for `half` — `[Differentiable] __init<T : IFloat>(T value)` —
replacing the workaround `half(x.toFloat())`, which the reporter suspects of double conversion.

## Repro (verified on rebuilt master 6c60eb6a2, Release slangc)
- `public half directHalf<T : IFloat>(T x) { return half(x); }` → E30019 "expected an expression of
  type 'half', got 'T'" + E33070 "expected a function, got 'typeof(half)'" — for T=float AND T=double.
- Concrete `half(d)` (double) compiles and emits a SINGLE FloatCast/OpFConvert (no double rounding);
  same for float. Workaround IR for T=double: `floatCast(Double→Float)` then `floatCast(Float→Half)`
  — two converts survive to final SPIR-V (double rounding confirmed). For T=float it folds to one cast.
- Workaround + [Differentiable] caller compiles cleanly to SPIR-V; user-side `extension half` is legal
  for methods (E30601 if `public` member) but cannot add constructors — fix must be prelude-side.

## Codebase digest (file:line)
- Ctor sets for half/float/double are generated at source/slang/core.meta.slang:1252-1286 — per concrete
  base-type overloads, `__intrinsic_op` + `__implicit_conversion(cost, kind)`; float↔float carry
  `[Differentiable]` (:1276-1278). THIS is the gap: no generic overload.
- half : IFloat transitively: `half : __BuiltinFloatingPointType` (:1204), which refines IFloat (:969);
  IFloat at :340, requirements all `[Differentiable]` (toFloat :1394). IFloat is FROZEN — fix must not
  add requirements to it.
- PRECEDENT (the fix shape): fp8/bf16 magic scalars declare interface-constrained generic ctors:
  `[OverloadRank(-10)] __generic<U:IFloatingPointCoopElement> __init(U val)` with kIROp_FloatCast
  (core.meta.slang:1793-1828). No BaseType scalar has one yet in master.
- Ctor-call syntax `Type(expr)` resolves through AddTypeOverloadCandidates/lookupConstructorsInType
  (slang-check-overload.cpp:3096-3121) — generic ctor overloads participate like any generic function.
- Generic T → concrete-scalar coercion is rejected (pinned by
  tests/language-feature/generics/generic-arithmetic-coerce.slang; fast-reject slang-check-conversion.cpp:2746-2759)
  — WHY no generated ctor matches T.
- Autodiff: FloatCast differentiated generically (fwd slang-ir-autodiff-fwd.cpp:2611-2626; reverse
  transposeFloatCast slang-ir-autodiff-transpose.cpp:1560). `[Differentiable]` on the ctor is
  semantic-layer only — no extra AD work needed.
- numerics module already gives half a generic ctor sealed to builtins: `__init<TSource : __BuiltinFloatingPointType>`
  (source/standard-modules/numerics/builtin-conformances.slang:195-201) — user T:IFloat can't satisfy it.
- Existing conversion coverage: tests/language-feature/conversions/conversion-to-half.slang (explicit
  half(x) from every scalar incl. double→half); no generic-T ctor test exists.

## Candidate approaches
### Approach A: generic IFloat-bounded ctor on the three floating BaseTypes (recommended)
- Where: source/slang/core.meta.slang, in/next to the BaseType generation loop (:1252-1286), floating
  cases only: `[OverloadRank(-10)] [Differentiable] __generic<U : IFloat> __intrinsic_op(kIROp_FloatCast) __init(U value);`
- Behaviour delta: `half(x)`/`float(x)`/`double(x)` bind inside T : IFloat generics; single-step
  FloatCast in IR (kills double→float→half double rounding for T=double); explicit-only (no
  __implicit_conversion marking → implicit rules unchanged); differentiable via generic FloatCast handling.
- Tradeoffs: adds a generic candidate to every ctor lookup on float/double/half — exact-match overloads
  still win; OverloadRank(-10) guards ties (fp8 precedent). U:IFloat witness is 1 transitive hop for
  builtin args (matters only on ties — #14100 family ranking).
- Risk: overlaps open PR #14218 (generic __init(double)-style conversions for __BuiltinFloatingPointType,
  from #14062) — must compose, not compete; ranking vs numerics-module generic ctor
  (builtin-conformances.slang:195-201) — direct-witness bound keeps numerics winning for builtin args.
### Approach B: checker-side fallback coercion for generic operands in ctor-call syntax
- Where: slang-check-overload.cpp / slang-check-conversion.cpp explicit coercion sites.
- Behaviour delta: Type(expr) synthesizes conversions for generic operands via conformance.
- Tradeoffs: semantic surgery on boundaries pinned by generic-arithmetic-coerce.slang. Rejected —
  the producer of the gap is the prelude ctor set, not the checker (fix the producer).
### Approach C: keep + document the workaround
- Behaviour delta: none for T=float (already folds); double-rounding hazard stays for T=double; API wart stays.
- Rejected — leaves the reported gap unaddressed.

## Recommended path
Mechanism: `half(x)` inside `T : IFloat` fails because half's generated ctor candidates
(core.meta.slang:1252-1286) are concrete-typed and a generic T cannot implicitly coerce to any concrete
scalar (verified by rebuilt-master compile: E30019/E33070 for T=float and T=double; IR dump of the
workaround shows double→float→half, two OpFConvert in final SPIR-V).
Recommended: Approach A — one block in core.meta.slang adding the fp8-style generic ctor to
half/float/double + tests (extend tests/language-feature/conversions/conversion-to-half.slang with a
generic-T case incl. T=double and a [Differentiable] usage). Acceptance: `half(x)` compiles inside
T : IFloat; IR shows ONE floatCast for T=double; existing tests incl. generic-arithmetic-coerce.slang and
conversion-to-half.slang stay green; no ambiguity for `half(floatLiteral)`. Size ~20-40 lines incl. tests
— single PR, no stack. Deciding experiment for the fixer: OverloadRank/witness ranking — run
generic-arithmetic-coerce.slang + conversion-to-half.slang after the addition.

## Related (not duplicates)
- #14062 (open): double literal narrows through float in fp generics — same rounding family;
  PR #14218 (open) is the sibling fix surface (__BuiltinFloatingPointType) — coordinate shape.
- #15060 (open): IR constant folding rounds double→half twice — complementary (folding path, not ctor binding).
- #12042 (open): half rounding double-rounding on CPU/C++ target.
- #6961 (closed): generic __BuiltinFloatingPointType + builtin function dispatch (related ergonomics).

## Sources
- Rebuilt-master experiments (see Repro) — full verbatim errors + IR/SPIR-V quotes in session log.
- core.meta.slang / checker / autodiff source reads (digest above); DeepWiki Q&A on generic-ctor
  pattern and autodiff FloatCast handling; shared-wiki concepts: fp-interface-tower (IFloat frozen,
  #14062/#14218), vector-splat-init (#14100 witness-cost ranking).
