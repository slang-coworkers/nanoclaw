---
type: triage
title: "Triage: shader-slang/slang#15178 — interface-typed field as out arg generates non-compiling C++"
---
# Triage: shader-slang/slang#15178 — Host C++: passing an interface-typed field as an `out` argument generates C++ that does not compile
Date: 2026-12-15 | Category: bug | Severity: high | Priority: P2 | Component: IR (typeflow dynamic-dispatch specialization; manifests in CPU/C++ emit) | Duplicate: no (related #14152 — mirror-image in the same pass)

## What's broken
`h.shape` (field of interface type `IShape`) is passed to `[noinline] void makeRect(int, out IShape)`. Generated host C++ passes `Circle_0*` (concrete type stored into the field earlier) where the callee takes `Tuple_0*` (the two-impl existential tuple). MSVC/gcc reject; slangc exits 0. Same for `class`. Second, latent bug: post-call `h.shape.area()` is specialized to `Circle.area()`, so even if the call compiled it would run Circle's method on Rect storage (prints 48, not 8).

## Repro
Issue body repro, verified: `slangc repro.slang -target executable -o repro.exe` on master ee5122670 (rebuilt Release, Linux/gcc 12.2) → `error: cannot convert 'Circle_0*' to 'Tuple_0*'` at the makeRect call. IR-level evidence: `slangc -target cpp -dump-ir-after specializeModule`.

## Codebase digest (file:line pointers, all on master ee5122670)
- `source/slang/ir-passes/slang-ir-typeflow-specialize.cpp:2740` analyzeStore → `maybeUpdateInfoForAddress` FieldAddress case (:5136-5188) sets `fieldInfo[shape] = {Circle}` from `h.shape = c`.
- `specializeStructType` (:5426-5446) rewrites `Holder.shape` field type to `TaggedUnion(TypeSet(%Circle))` (:5440 setFieldType).
- `specializeInst` switch (:6031-6112) has **no FieldAddress case**; default `replaceType` (:6006) retypes addresses.
- `maybeGetBoundFunc` (:4433, :4469-4476) excludes Out params from callee existential bindings ("only support specialization based on input parameters") → callee keeps `Out<IShape>`, later TaggedUnion{Rect,Circle}.
- `specializeCall` (:6963, arg loop :7251-7272): In args upcast via `upcastSet` (:7258); Out args pass through unchanged (:7262 comment "Upcasting of out-parameters is the responsibility of the callee", :7270) — but the callee was never specialized, so no one owns the conversion.
- Callee→caller backflow DOES widen the call's out-arg address to TaggedUnion{Rect,Circle} (verified in dump: `%38 : Ptr(TaggedUnionType(%1,%2))`, %2=TypeSet(Rect,Circle)) but does NOT merge Rect into `fieldInfo` — the field storage stays Circle-only.
- Lowering: single-type tagged union → concrete (`Circle_0` field; `struct Holder_0 { Circle_0 shape_0; }`), two-type → `Tuple_0` (`slang-ir-lower-dynamic-dispatch-insts.cpp:1517-1545` lowerTaggedUnionTypes; `slang-ir-lower-tuple-types.cpp:73`). Emitters render OutParam as raw `T*` (`slang-emit-cpp.cpp:1186-1194`).
- Related tests: `tests/scratch-14177/pr14176/inout-interface-struct-field.slang` (+ -typed, + entry-point variants), `tests/language-feature/dynamic-dispatch/inout.slang`. No existing test passes a concrete-specialized field to a noinline `out IShape` — gap the fix should fill.

## Verified mechanism (experiment output, not hypothesis)
After `-dump-ir-after specializeModule`:
```
struct %Holder { field(%shape, TaggedUnionType(%8,%7)) }   // %7 = TypeSet(%Circle)   ← STORAGE (narrow)
%38 : Ptr(TaggedUnionType(%1,%2)) = get_field_addr(%h1, %shape)  // %2 = TypeSet(%Rect,%Circle) ← ADDRESS (wide)
call %makeRect(4, %38)   // makeRect : Func(Void, Int, OutParam(TaggedUnionType(%1,%2)))
%39 : Ptr(TaggedUnionType(%8,%7)) = get_field_addr(%h1, %shape)  // post-call loads still narrow (Circle)
```
Emitted C++: `makeRect_0(int(4), &(&h_1)->shape_0)` → Circle_0* vs Tuple_0*; post-call emits `Circle_area_0` on `shape_0`. So: the callee backflow widens the address but not the field's inferred set — storage and address diverge, and the lowering shapes them differently. This is the mirror image of #14152 (there the callee specialized narrow while the field stayed wide).

## Candidate approaches
### Approach A: widen field info with callee out/inout written sets (ROOT FIX — recommended)
- Where: `slang-ir-typeflow-specialize.cpp` — at the call-site analysis that already computes the callee's Out-param written set for the backflow (near `maybeUpdateInfoForAddress`'s call handling / analyzeCall out-arg loop), merge that set into `fieldInfo[field]` (union), so `specializeStructType` emits TaggedUnion{Circle,Rect} and post-call dispatch stays dynamic (tag-based).
- Behaviour delta: field storage becomes a real tagged union able to hold Rect; call arg and storage agree; second `h.shape.area()` dispatches dynamically and returns 8. Fixes BOTH the compile error and the latent wrong-dispatch bug.
- Tradeoffs: less aggressive specialization where a callee writes through out/inout (perf cost: field becomes tagged union + dynamic dispatch instead of devirtualized); touches the fixpoint analysis (moderate risk, needs care to converge).
- Risk: must ensure the widening happens before `specializeStructType` finalizes, and doesn't regress #14152-adjacent tests.
### Approach B: call-site bridge (temp of callee tuple type + write-back)
- Where: `specializeCall` Out case (:7258-7270) — pass a temp `Tuple_0`, then convert back into the field via `convertToInterface` (`slang-ir-lower-dynamic-dispatch-insts.cpp:1304`).
- Behaviour delta: call compiles; but field storage stays Circle_0-shaped — a Rect cannot be stored, and post-call code still calls `Circle_area_0` on it. **Unsound: fixes the compile error, not the wrong dispatch.** Ruled out as the primary fix (consumer-side patching of a bad shape).
### Approach C: specialize the callee's out param to Circle
- Wrong semantics (makeRect stores a Rect). Ruled out.
### Approach D: diagnose — emit an error when out-arg inferred set ⊄ field storage set
- Fallback only if A proves too invasive for now; converts silent bad codegen into a diagnostic.

## Recommended path
Mechanism: typeflow caller analysis sets `fieldInfo[Holder.shape]={Circle}` from the store and never widens it with the concrete types the noinline callee writes through its `out IShape` param, while the callee→caller backflow DOES widen the call's address type — storage and address diverge, and single-vs-multi type tagged unions lower to incompatible C++ shapes (verified by `slangc -target cpp -dump-ir-after/-dump-ir-before specializeModule` on the issue repro, master ee5122670 rebuilt).
Approach A: merge the callee's out/inout written set into `fieldInfo` at the call site (the set is already computed for the backflow) in `slang-ir-typeflow-specialize.cpp`.
Repro: `slangc repro.slang -target executable -o repro.exe` (issue body repro; IR evidence via `-dump-ir-after specializeModule -target cpp`).
Acceptance: repro builds a host executable printing `area 3` then `area 8`; `Holder.shape` emitted as tagged union holding Rect after makeRect; post-call `h.shape.area()` dispatches correctly; existing tests pass (`inout-interface-struct-field*.slang`, dynamic-dispatch/inout.slang); #14152 repro checked for non-regression (same pass, may even be subsumed).
Size: ~40-80 changed lines in the analysis + 1-2 new tests — single PR, no stack needed.

## Sources
- IR dump experiments (before/after specializeModule) on rebuilt master ee5122670, 2026-12-15.
- Local code digest: typeflow pass (specializeStructType :5440, specializeCall out-arg loop :7251-7272, maybeGetBoundFunc :4469-4476), CPP emit (`slang-emit-cpp.cpp:1186-1194`, OutImplicitCast :1568-1580), tagged-union lowering (`slang-ir-lower-dynamic-dispatch-insts.cpp:1248-1545`).
- DeepWiki: out/inout args treated as pointers; Out excluded from specialization bindings by design ("input parameters only"); upcasting out-params is assigned to the callee that never gets specialized.
- Related: #14152 (same pass, opposite direction — callee narrow / storage wide), #15105 (context), #14176 (inout interface struct fields, CPU).
