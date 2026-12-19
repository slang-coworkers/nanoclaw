---
type: triage
---
# Triage: shader-slang/slang#15326 — [COM] interface variable should be a required reference like a class variable
Date: 2026-12-19 | bug | medium | P2 | frontend + IR (classification → IR check pass) | Component: dynamic-dispatch/COM, host-cpp

## What's broken / being requested
An unassigned `[COM]` interface local crashes the compiler (E99997 assert in Debug; Release
emits `nullptr->send(int(1))` C++); a COM field of a struct silently lowers to a null pointer
call. Class variables already have the required-reference rule (E41046/E41047). Maintainer
(csyonghe) asks: COM interface variables follow the same rule; `Optional<IChannel>` is the
may-be-absent spelling; the explicit-ownership pass then needs no change. Found during #15298.

## Repro (VERIFIED on local master b657bfa72, 86 commits past issue's 2301a1822; Debug+Release slangc rebuilt first)
- `tests` scratch at /workspace/agent/scratch/15326/{com-local,com-field,class-both}.slang
- com-local (Debug): `error[E99997] ... assert failure: slang-ir.cpp(186): !getIROpInfo(user->getOp()).isHoistable() || uv == usedValue` — EXACT match
- com-local (Release): exit 0, emits `nullptr->send(int(1));`
- com-field (Release): exit 0, emits `channel_0 = nullptr; ... channel_0->send(int(1));`
- class-both: E41046 ×2 at both use sites — parity baseline confirmed
- Cmd: `slangc <file> -target host-cpp -entry computeMain -stage compute`
- IR dump confirms mechanism: `%channel = LoadFromUninitializedMemory : %IChannel` feeds
  `extractExistentialWitnessTable(%channel)` → hoistable `lookupWitness` — verified by -dump-ir.

## Codebase digest (all read directly, not from digests)
- Classification ORIGIN: `getHeldClassReferenceKindImpl` (source/slang/semantic-checking/slang-check-decl.cpp:5823).
  COM interfaces land in the final `Unknown` bucket (:5917-5927) with an explicit comment
  documenting the OLD semantics ("`IFoo foo; createFoo(foo);`"). Kinds: None/Unknown/Dependent/Optional/Required.
- Decoration writer: `addHoldsClassReferenceDecorations` (source/slang/lower-to-ir/slang-lower-to-ir.cpp:3500+)
  skips None/Unknown (:3508-3511), adds `HoldsClassReference`/`MayHoldClassReference` decorations with
  struct field paths (so the `Sender.channel` field case is covered by existing machinery); called for
  vars at :12525.
- IR check pass: source/slang/ir-passes/slang-ir-check-class-reference-initialization.cpp —
  decoration-driven (`checkNamedStorage` :982-987 early-outs without decoration); E41046 at :296-301;
  runs UNSPECIALIZED unconditionally right after lowering (slang-lower-to-ir.cpp:16452, before SSA).
  Out-param passing counts as assignment: `isPassedToOutParam` :481, used at :551 — this is what keeps
  `createFoo(foo)` DllImport-out working under the rule.
- Specialized pass (generic code): `SpecializedTypeClassifier::getKind` (:1051-1114) has only
  `IRClassRefType || IRRuntimeArrayObjectType` → Required (:1080-1084); no COM arm. Flag gate:
  `slang-emit.cpp:692-698` sets `requiredLoweringPassSet.classReferenceCheck` on
  ClassDataType/RuntimeArrayObjectType/DeferredClassReferenceCheck. Deferred checks are emitted only
  for Dependent parts, so a module with deferred checks already trips the gate; plain-COM (Required at
  AST time) needs no gate change — verify with a generic-COM test.
- Checker half for globals: `ClassReferenceVariableRequiresInitializer` (slang-check-decl.cpp:4329-4338)
  fires from the same classifier — `static ICounter g = createCounter(4);` (initialized) keeps working;
  a bare `static ICounter g;` would be diagnosed (parity with `static Counter`).
- COM lowering order: at check time a COM var is still `IRInterfaceType` + `IRComInterfaceDecoration`
  (added slang-lower-to-ir.cpp:13059); `lowerComInterfaces` (slang-ir-com-interface.cpp:42) creates
  `ComPtrType` later, before `insertExplicitOwnership`. Existing IR predicate: `isComInterfaceType`
  (source/slang/ir/slang-ir-util.cpp:403-420, covers decorated InterfaceType AND ComPtrType).
- Crash site: `replaceUndefinedReferences` (slang-ir-explicit-ownership.cpp:605-663) uses raw
  `IRUse::set` (:659) on operands whose type `holdsCountedReferences` (ComPtrType counted since #15047,
  e512cf88b); hoistable users (`lookupWitness`, `extractExistentialWitnessTable`) assert at slang-ir.cpp:186.
- Optional<COM interface>: already `PtrValue` (null = none, a DEFINED value — slang-ir-lower-optional-type.cpp:77-101),
  so `Optional<IChannel>` locals stay exempt, matching the issue's expected behavior.
- Diagnostics: E41046 `variable-holding-class-reference-used-before-assignment`, E41047, E41043
  (slang-diagnostics.lua:5789-5814). Tests: tests/diagnostics/class-reference-definite-assignment.slang,
  class-reference-in-generic.slang, runtime-array-object.slang. COM regression surface:
  tests/language-feature/dynamic-dispatch/* (com-interface-valid, imported-com-interface-lib, diagnose-com-*),
  tests/cpu-program/com-reference-counting-native-objects.slang, class-com-self-conversion.slang.

## Candidate approaches
### Approach A: extend the classification at its origin (AST classifier + IR consumers)
- Where: slang-check-decl.cpp:5917 (classifier arm), slang-ir-check-class-reference-initialization.cpp:1080
  (SpecializedTypeClassifier arm), comment updates in both.
- Behaviour delta: `[COM]` interface type → HeldClassReferenceKind::Required (plain), mirroring
  ClassDecl; `Optional<COM>` flows through the existing OptionalType arm (:5877) → Optional kind.
  Lowering then decorates vars/fields/params; the existing pass reports E41046/E41047; out-param passing
  and DllImport return-initializers keep working via :481/:551 and :4329's initializer path.
- Tradeoffs: one source of truth stays the AST classifier (the design's intent — its comment documents
  the old semantics, which this issue deliberately changes); IR pass change is 1 predicate arm; smallest
  correct diff in the layer that makes the bad state (missing classification).
- Risk: over-broad Required classification — must key on ComInterfaceAttribute-bearing interface decls
  only (an ordinary `IShape` interface stays Unknown). Structs IMPLEMENTING a COM interface are not
  affected (classification is by the variable's held type, not conformance).
- Size: ~30-60 lines + tests. Single PR (<100).

### Approach B: IR-side classification only (extend SpecializedTypeClassifier + decorate in a later IR pass)
- Where: slang-ir-check-class-reference-initialization.cpp:1080 + a new decoration pass before :16452's run.
- Rejected: splits classification across two layers (AST says Unknown, IR says Required) — two sources
  of truth for the same question; the classifier's own comment is the designed single point; also
  re-implements the field-path walk lowering already provides.

### Approach C: harden `replaceUndefinedReferences` (rebuild hoistable users instead of IRUse::set)
- Where: slang-ir-explicit-ownership.cpp:652-663.
- Rejected as primary: fixes only the assert; Release still miscompiles to `nullptr->send` (the missing
  rule is the root cause). The issue explicitly states the pass needs no change once the check exists.
  Possible separate defense-in-depth follow-up; NOT bundled (scope-recommendation-to-repro lesson).

## Recommended path
Mechanism: `getHeldClassReferenceKindImpl` classifies every COM interface type as `Unknown`
(slang-check-decl.cpp:5917-5927, verified by direct read), so lowering adds no
`HoldsClassReference` decoration and `checkClassReferenceInitialization` never runs on COM vars;
SSA then feeds `LoadFromUninitializedMemory` into hoistable `lookupWitness`/`extractExistentialWitnessTable`
users and `replaceUndefinedReferences`'s raw `IRUse::set` asserts (verified live: E99997 Debug match,
`nullptr->send` Release, -dump-ir shape).
Fix: Approach A — Required arm for `[COM]` interface DeclRefTypes in the AST classifier
(+ update its comment), matching arm in `SpecializedTypeClassifier::getKind` via `isComInterfaceType`,
diagnostic tests. Verify the gate (slang-emit.cpp:692) with a generic function specialized to a COM
interface; expected no change needed (deferred checks trip it).

## Acceptance criteria
- Both repro programs get E41046 (use site; com-field names `sender.channel`); no E99997, no null-pointer C++.
- `Optional<IChannel>` forms, DllImport out/return assignment forms still compile:
  tests/cpu-program/com-reference-counting-native-objects.slang, com-reference-counting.slang,
  tests/language-feature/dynamic-dispatch/* all pass.
- tests/diagnostics/class-reference-definite-assignment.slang + class-reference-in-generic.slang unchanged/pass.
- New diag test mirroring class-reference-definite-assignment.slang for the two COM cases.
- Full run: ./build/Release/bin/slang-test tests/diagnostics tests/cpu-program tests/language-feature/dynamic-dispatch

## Sources
- Issue body (csyonghe, maintainer; full analysis matches our verification point for point).
- Local source reads (slang-check-decl.cpp, slang-lower-to-ir.cpp, slang-ir-check-class-reference-initialization.cpp,
  slang-emit.cpp, slang-ir-explicit-ownership.cpp, slang-ir-util.cpp, slang-ir-com-interface.cpp).
- DeepWiki: stale index (no hits on the check — recent code); no conflict with local reads.
- Shared wiki: no direct hits; adjacent concept on COM ownership/front-end guard-bug class
  (wiki/concepts/slang-compiler-api-ownership-and-frontend-guards.md).
- #15047 (e512cf88b) made ComPtr a counted reference without extending the initializer rules — the gap.
