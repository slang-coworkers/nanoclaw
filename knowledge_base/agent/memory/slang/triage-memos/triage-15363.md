---
type: triage
title: "Triage slang#15363 — host-CPP static const + array/struct-arg constructor emits C++ that does not compile"
---

# Triage: shader-slang/slang#15363 — Host C++: `static const` built by a constructor call with an array/struct argument generates C++ that does not compile
Date: 2026-12-20 | Category: bug | Severity: high | Priority: P1 | Component: IR (borrow pass) × target-emit (host C++) | Duplicate: no (related, NOT dup: #15181 same reporter/area, different root cause — emitter runtime order; #15169 same reporter)

## What's broken / being requested
`static const kGuid = Guid(1, {1..8})` (module-scope constant whose value is a `call` to a synthesized
constructor with by-value array/struct arg) yields C++ where a temp is used before its declaration:
- Variant 1 (array arg): `FixedArray<uint8_t,8> _S1 = _S2;` emitted before `_S2`'s declaration → C2065.
- Variant 2 (struct arg): `Inner_0 _S1 = Inner_x24init_0(int(1), int(2));` emitted before `Inner_x24init_0` is declared → C3861.
Non-const `static Guid gGuid = ...` builds (its initializer call lives in an IRGlobalVar initializer block = executable code).

## Repro (VERIFIED 2026-12-20, master c653184d2, Linux L40S container, g++ 13)
slangc built fresh (ninja re-check clean at c653184d2). Both variants:
```
slangc repro1.slang -target host-cpp -whole-program -entry main -stage compute -o repro1.cpp
g++ -std=c++17 -fsyntax-only repro1.cpp  # error: '_S2' was not declared in this scope
g++ -std=c++17 -fsyntax-only repro2.cpp  # error: 'Inner_x24init_0' was not declared in this scope
```
Generated output matches the issue byte-for-byte (repro1.cpp:21592 `_S1 = _S2` before :21595 decl; repro2.cpp:21600 use before :21603/:21622 decl). Applied `reproduced`.

## Codebase digest (file:line)
- `updateCallSites` — source/slang/ir-passes/slang-ir-transform-params-to-constref.cpp:207-261. The
  temp insertion: :216 `builder.setInsertBefore(call)`; :239-242 `emitVar` + `TempCallArgImmutableVarDecoration`
  + `emitStore`, then pass `tempVar` as arg. No module-scope check anywhere in the file
  (no getParent/ModuleInst/GlobalVar guard) — var+store land in the call's own parent; at module scope
  they are unordered, non-executable instructions.
- Pass wiring: `transformByValueParamsToBorrows` runs on CPU/CUDA/Metal branch, slang-emit.cpp:2901-2903
  (after legalizeMatrixTypes :2892); SPIR-V branch :2733. CUDA also runs `undoParameterCopy` :2742, which
  dissolves these temp var+stores (slang-ir-undo-param-copy.cpp:9) — why CUDA output survives.
- Why the call survives at module scope for host-cpp: `inlineGlobalConstantsForLegalization` (which
  folds module-scope synthesized-constructor calls via `legalizeConstantConstructorCallsForGlobalScope`,
  slang-ir-legalize-global-values.cpp:532,560) is gated at slang-emit.cpp:2187-2191 to
  `shouldLegalizeExistentialAndResourceTypes || !targetCanEmitGlobalInitializer`; host-cpp CAN emit
  global initializers → no folding → module-scope `call` kept (by design; dynamic init is legal C++).
- Emitter: `CPPSourceEmitter::emitModuleImpl` (slang-emit-cpp.cpp:2627) regroups all IRGlobalVars first
  then functions; a module-scope `kIROp_Var` is NOT an IRGlobalVar (`_isVariable` cpp:2324-2330 has the
  `kIROp_Var` case commented out) so it is emitted in the forward-decl action pass (cpp:2563-2576) in
  module order. Its initializer comes from the SIBLING store — `emitVar` c-like:4967-5008 peeks
  `varDecl->getNextInst()`, `_emitInstAsVarInitializerImpl` :5015. That store edge is invisible to:
  (a) `computeEmitActions`/`ensureInstOperandsRec` (c-like:5540-5644, operand edges only) → var emitted
  before its initializer's dependencies (`_S2`, later lets); (b) the forward-decl helpers
  (`_emitForwardDeclarationsOfOperandFuncs` cpp:2582, `_emitForwardDeclarationsOfGlobalVarInitializerFuncs`
  cpp:2606 — only walks IRGlobalVar child blocks) → callee in a store-initializer never pre-declared.
- Working path for comparison: IRGlobalVar with initializer block → `emitGlobalVar` c-like:5050 inlines
  foldable inits or generates `<name>_init()` fn, with forward decls — this is why non-const `gGuid` builds.

## Mechanism (VERIFIED by generated-C++ inspection + g++ -fsyntax-only; not just hypothesis)
`transformByValueParamsToBorrows` (#13401, 2026-11-20) rewrites the by-value aggregate param of the
synthesized `$init` to a borrow and inserts `var`+`store` before every call — including the module-scope
call that initializes the `static const` let. A store has no execution context at module scope; the CPP
emitter's sibling-store-as-initializer convention then emits the temp before its initializer dependencies
because the store is not an operand edge. VERIFIED: -target host-cpp output + g++ errors above; and
the AFTER-transformByValueParamsToBorrows IR dump in the issue matches updateCallSites:239-242 exactly.

## Candidate approaches
### A: Producer fix — module-scope call sites get canonical global storage (RECOMMENDED)
- Where: slang-ir-transform-params-to-constref.cpp:214-243 (updateCallSites; add a module-scope branch when
  `call->getParent()` is the module).
- Behaviour delta: instead of `var`+sibling `store`, materialize the argument into an `IRGlobalVar` with an
  initializer block (returning the arg value) and pass its address as the borrow arg. IRGlobalVar-with-
  initializer is the canonical module-scope "storage with initial value" shape every emitter already orders
  and forward-declares (it is exactly why `static Guid gGuid = ...` builds today).
- Tradeoffs: small; lands on a proven emit path; must verify the emitter emits `&name` for an IRGlobalVar
  passed to a Ptr param (same address-of convention as the current `&_S1`, likely handled by the same
  operand-emit logic — deciding experiment). Audit downstream consumers of
  TempCallArgImmutableVarDecoration for the new shape: slang-ir-undo-param-copy.cpp:9 (CUDA),
  slang-ir-lower-buffer-element-type.cpp:1452/1513, isWriteOnceVar slang-ir-util.cpp:3989.
- Risk: low-medium (new module-scope shape for the decorated temp; CUDA undo-param-copy must skip/keep).
### B: Emitter fix — track the sibling-store initializer edge in CPP emission
- Where: c-like computeEmitActions ensureInstOperandsRec (5540-5644) add "following store into this var"
  operands as dependencies of the var's action; cpp forward-decl helpers (2582-2625) pre-declare funcs used
  in such store-initializers.
- Behaviour delta: emitted C++ orders the temp after its initializer deps and pre-declares callees.
- Tradeoffs: preserves a semantically shaky IR shape (module-scope store = no execution order) rather than
  fixing the producer; two-file emitter surgery; forward-decl half is CPP-only.
- Risk: medium — ordering special case in shared emitter logic.
### C: Pipeline fix — also fold module-scope constructor calls for CPP targets
- Where: slang-emit.cpp:2187-2191 gate (run legalizeConstantConstructorCallsForGlobalScope for CPPSource).
- Behaviour delta: synthesized-ctor calls at module scope fold to makeStruct before the borrow pass.
- Tradeoffs: incomplete — the borrow pass also converts ordinary functions with by-value aggregate params,
  whose module-scope call sites break the same way (e.g. `static const int k = sum(arr)`); changes init
  strategy for a target that deliberately supports dynamic initializers.
- Risk: incomplete fix → rejected as primary; could complement A but A alone covers it (folded calls also
  have no module-scope call left to rewrite).

## Recommended path (solution brief)
- Mechanism: updateCallSites inserts unordered `var`+`store` at module scope (VERIFIED: host-cpp output +
  g++ -fsyntax-only on master c653184d2; IR dump in the issue matches :239-242).
- Approach A: in updateCallSites, when the call is at module scope, emit the temp as IRGlobalVar with
  initializer block + pass its address (files: slang-ir-transform-params-to-constref.cpp:214-243; audit
  TempCallArgImmutableVarDecoration consumers: slang-ir-undo-param-copy.cpp, slang-ir-lower-buffer-element-type.cpp:1452/1513,
  slang-ir-util.cpp:3989). Deciding experiment while the &-emission is a hypothesis: emit host-cpp for repro1
  and confirm `Guid_x24init_0(1U, &<global>)` with `<global>`'s initializer inlined or `_init()`-forward-declared.
- Repro: slangc repro1.slang -target host-cpp -whole-program -entry main -stage compute -o repro1.cpp && g++ -fsyntax-only.
- Acceptance criteria: both repros generate C++ that compiles (g++/MSVC) and run exiting 0 with -target exe;
  non-const-global variant unchanged; existing host-cpp/cpp tests pass.
- Size: ~30-60 lines, single file + test (tests/cpp/ or tests/heterogeneity/, host-cpp variants). No stack needed.
- Regression note: mechanism introduced by #13401 (git log -S transformByValueParamsToBorrows, 2026-11-20);
  before it the same repro emitted a by-value array argument, valid C++. Not bisected at the old commit;
  `regression` labeled on code-investigation basis.

## Sources
- DeepWiki Q&A (2026-12-20): inlineGlobalConstantsForLegalization gate slang-emit.cpp:2049-2053/2187-2191
  (now 2187-2191); folding runs only when target can't emit global initializers; borrow pass does no
  module-scope-call guard. https://deepwiki.com/search/1f6e217c-f3b6-4775-9b16-16e2e9c8321c
- Related (not dup): #15181 host-CPP static-const dynamic-init RUNTIME order (emitter regroup, other fix);
  #15169 Optional interface ICE; #12392 segfault in sibling pass translateEntryPointInParamToBorrow;
  #14872 postmortem on this pass family (producer-over-repair-pass lesson).
- Local subagent digests on updateCallSites, emit ordering, forward decls (2026-12-20).
