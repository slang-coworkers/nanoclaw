---
type: triage
title: "Triage: shader-slang/slang#15353 — interface-typed `take` result never lowered to dynamic dispatch (host C++)"
---

# Triage: shader-slang/slang#15353 — Host C++: method call on interface value taken out of an array object generates C++ that does not compile

Date: 2026-12-20 | Category: bug | Severity: medium | Priority: P2 | Component: IR (dynamic-dispatch specialization; surfaces in C++ host emit) | Duplicate: no

## What's broken / being requested
`RuntimeArrayObject<IShape>.take(i)` returns an interface-typed value, but a method call on it is never
rewritten into the host-CPU dynamic-dispatch form; the emitted host C++ contains
`_S31.value1_1->IShape_area_0(_S31.value2_0)` where `value1_1` is a `Vector<uint32_t,2>` witness-ID
handle, not a function-pointer table → C++ compile error (MSVC C2819/C2039; g++ "base operand of '->'
has non-pointer type"). Same via `ArrayList<IShape>.removeLast()` (removal uses `take`).
The read path `array[i]` works.

## Repro (verified on Linux/g++, master @ c653184d2c, fresh Release build)
```slang
import slang.collections;
interface IShape { int area(); }
struct Square : IShape { int side; int area() { return side * side; } }
struct Rect : IShape { int w; int h; int area() { return w * h; } }
[noinline] IShape makeShape(int i) { if (i == 0) return Square(3); return Rect(2, 5); }
export __extern_cpp int main()
{
    let array = new RuntimeArrayObject<IShape>(2);
    array[0] = makeShape(0); array[1] = makeShape(1);
    let taken = array.take(1);
    printf("%d\n", taken.area());
    return 0;
}
```
`slangc repro.slang -target executable -experimental-feature -o repro.exe` → g++: error: base operand
of '->' has non-pointer type 'Vector<unsigned int, 2>' (repro line 20). Both issue variants reproduce.
Working control: replace `take(1)` with `array[1]` → compiles, prints 10.

## Codebase digest (file:line pointers)
- `take` declared: source/standard-modules/collections/collections.slang:97-98
  (`__intrinsic_op(takeRuntimeArrayObjectElement) public T take(int index);`).
- Op: source/slang/ir/slang-ir-insts.lua:1167-1171; created by the generic intrinsic path
  (source/slang/lower-to-ir/slang-lower-to-ir.cpp:1022-1064) with result type = `T` = the interface type.
- Ownership passes treat only refcounts: slang-ir-explicit-ownership.cpp:802-816
  (ProducerKind::Owned, line 808), slang-ir-fold-retain-release.cpp:203-217 (line 211-212).
- Dispatch rewrite for host: `specializeModule` (slang-emit.cpp:1694-1699, `lowerWitnessLookups=true`)
  invokes `specializeDynamicInsts` — slang-ir-typeflow-specialize.cpp.
- Analysis switch (no `TakeRuntimeArrayObjectElement` case): slang-ir-typeflow-specialize.cpp:1945-2064;
  load fallback "enumerate all conformances": analyzeLoad :2694-2706 (`makeTaggedUnionOfAllConformances`).
- Rewrite bails on missing info: specializeLookupWitnessMethod :6135-6137
  (tryGetInfo → return false), specializeExtractExistentialWitnessTable :6216-6217.
- Load path bridge: specializeLoad :7907+ (pointer → `CastInterfaceToTaggedUnionPtr` :7967-7972);
  value-side bridge precedent: specializeFieldExtract :8005-8055 (var + store + cast + reload).
- Surviving chain lowered by lowerExistentials → slang-ir-lower-dynamic-dispatch-insts.cpp:1849-1881
  (interface → Tuple(RTTI-handle, witnessID-handle, AnyValue)); extract → getTupleElement :1977-1993,
  :2048-2064; emitted by slang-emit-cpp.cpp:1988-1993 as `operand0->name` — the broken line.
- Prelude helper (fine once types agree): prelude/slang-cpp-host-prelude.h:419-428.
- Covering test (class/struct elements only, no interface): tests/cpu-program/runtime-array-object-take.slang.

## Mechanism (verified, not hypothesis)
Verified by per-pass `-dump-ir` split (extras/split-ir-dump.py) on take vs read variants, plus emitted
host C++ comparison. Host-CPU dispatch rewrite = typeflow pass inside `specializeModule`. It bridges
interface-typed *pointers* (`CastInterfaceToTaggedUnionPtr` at loads/stores) and rewrites
`extractExistential*/lookupWitness` into `GetTagFromTaggedUnion`/`GetValueFromTaggedUnion` + a
synthesized dispatcher (`_S_dispatch_IShape_area(tag, payload)`; IR: `%sx5Fdispatchx5FIShapex5Farea`).
`takeRuntimeArrayObjectElement` yields an interface-typed *value* and has **no case** in the analysis
switch, so no typeflow info is registered → `specializeLookupWitnessMethod` bails → `lookupWitness`
survives → after lowerExistentials the chain reads `getTupleElement(take, 1)` (uint2 witness-ID) →
emit-cpp prints `value1_1->IShape_area_0(...)` → invalid C++.
Divergence point: pass 013 `AFTER-specializeModule` — read variant loses lookupWitness there,
take variant keeps it through pass 088.

## Candidate approaches
### Approach A: handle the take result in the typeflow pass (recommended)
- Where: source/slang/ir-passes/slang-ir-typeflow-specialize.cpp — analysis switch :1945-2064 + rewrite side.
- Behaviour delta: analysis case for `kIROp_TakeRuntimeArrayObjectElement`: if result type is a
  non-COM interface, register `makeTaggedUnionOfAllConformances(interfaceType)` (same as analyzeLoad
  fallback :2694-2706). Rewrite side: bridge the value into the tagged-union world the way
  specializeFieldExtract :8005-8055 does (spill to temp var of interface type →
  `CastInterfaceToTaggedUnionPtr` → reload as TaggedUnionType) — or, more directly, re-type the take
  result to TaggedUnionType (its element storage is already bridged on the store side) and let the
  downstream chain become GetTag/GetValueFromTaggedUnion like the load path.
- Tradeoffs: keeps the ownership inst intact (explicit-ownership/fold passes keep recognizing it);
  adds one producer case for the class "value-producing insts with interface result".
- Risk: the spill variant adds a var/copy; the re-type variant must keep retention uses
  (release/keepAlive) consistent — lowerExistentials shows tuple-typed values flow through those fine.
- Size: ~50-80 changed lines + tests. Single PR, no stack.
### Approach B: re-lower `take` into load + clear so the Load machinery catches it
- Where: lowering (slang-lower-to-ir.cpp) or an early IR pass.
- Rejected: destroys the dedicated ownership semantics the inst encodes (ProducerKind::Owned at
  slang-ir-explicit-ownership.cpp:808; count-side-effect=false at slang-ir-fold-retain-release.cpp:211-212)
  and would break the pinned IR-NOT retain/release expectations in tests/cpu-program/runtime-array-object-take.slang.
### Approach C: teach slang-emit-cpp to emit a runtime seqID→function dispatch for a surviving LookupWitnessMethod
- Where: source/slang/emission/slang-emit-cpp.cpp:1988-1993.
- Rejected: downstream repair of a shape the producer (typeflow pass) exists to rewrite; duplicates the
  dispatcher-synthesis mechanism at the wrong layer and masks the missing analysis case.

## Recommended path
Mechanism: the typeflow dynamic-dispatch rewrite inside `specializeModule`
(slang-ir-typeflow-specialize.cpp) has no case for `kIROp_TakeRuntimeArrayObjectElement`, so an
interface-typed take result gets no typeflow info and its dispatch chain is never rewritten; the
surviving `lookupWitness` later lowers to `getTupleElement(take,1)` (uint2 witness-ID handle) which
emit-cpp :1988-1993 prints as `->IShape_area_0(...)` — invalid C++. (Verified by per-pass -dump-ir
split: read variant loses lookupWitness at AFTER-specializeModule, take variant keeps it to the end.)
Recommended: Approach A — analysis case (mirror analyzeLoad's makeTaggedUnionOfAllConformances
fallback) + value-side bridge (mirror specializeFieldExtract :8005-8055, or re-type the take result).
Repro: `slangc repro.slang -target executable -experimental-feature -o repro.exe` (both issue programs).
Accept when: both repros compile and print `10`; IR after specializeModule shows a dispatcher call on
the take path (no surviving lookupWitness); tests/cpu-program/runtime-array-object-take.slang unchanged
and passing; new test with interface-typed elements added under tests/cpu-program/.
Note (separate, not bundled): the "Unsupported instruction for LLVM target" internal error on the
#15343 LLVM route is a different backend gap for the same inst — track separately.

## Sources
- Local per-pass IR dumps + emitted host C++ for take vs read variants (repro files under
  /workspace/agent/repro/i15353/).
- git: take inst introduced by 45d34d3d0 "Add ArrayList<T> to the collections standard module (#15194)".
- DeepWiki Q&A on host CPU existential dispatch (confirmed typeflow pass + createDispatchFunc; could
  not place the take inst — consistent with the gap).
- Related: #15343 (array objects on LLVM host targets), #15194 (ArrayList/collections).
