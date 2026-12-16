---
type: triage
title: "Triage: slang#15191 — quadratic performMandatoryEarlyInlining on by-ref inlined calls"
description: "Mechanism verified: per-inlined-call propagateAddressSpaceFromInsts walks all uses of shared pointer args; fix = batch propagation at pass level"
tags: [slang, triage, performance, inlining, address-space]
---

# Triage: shader-slang/slang#15191 — performMandatoryEarlyInlining is quadratic in the number of inlined calls that take the same variable by reference
Date: 2026-12-15 | Category: bug (performance) | Severity: medium | Priority: P2 | Component: IR (inline × address-space specialization)

## What's broken / being requested
Compile time grows ~quadratically with the number of statements `sum += k;` on one variable.
Each statement lowers to a `[__unsafeForceInlineEarly]` call taking `sum` by reference
(`operator +=(in out T left, T right)`, source/standard-modules/numerics/wrappers.slang:350-357);
`performMandatoryEarlyInlining` must inline all N of them, and total time is Θ(N²).
Also amplifies `defer` in #15117 (every exit copies every pending defer body → same many-calls-one-pointer shape).

## Repro (verified on master 12cd7048a, Linux/L40S host, Release build rebuilt same day)
`python gen-compound-assign.py N > repro.slang && slangc repro.slang -no-codegen -report-detailed-perf-benchmark`
Files kept at /workspace/agent/memory/scratch/i15191/{repro-*.slang,shared.slang,ownvar.slang}.
- Wall time: N=4k 0.92s, 8k 1.80s, 16k 4.36s, 32k 19.73s (per-doubling ×2.0, ×2.4, ×4.5 — superlinear term dominating).
- `-report-detailed-perf-benchmark` at N=32k: performMandatoryEarlyInlining 12,064ms of generateIR 12,335ms (98%), 2 invocations; SemanticChecking 2.8s (separate, sublinear).
- Discriminating experiment: same 32,000 inlined by-ref `+=` calls spread over 8 variables (uses per pointer ÷8): wall 14.62s → 7.15s — the superlinear term scales with uses-per-pointer, not call count.

## Codebase digest (file:line)
- Entry: `performMandatoryEarlyInlining` — source/slang/ir-passes/slang-ir-inline.cpp:1029; policy at :1017-1025
  (inlines `IRIntrinsicOpDecoration` + `IRUnsafeForceInlineEarlyDecoration` callees); fixpoint loop
  `considerCallSiteInFunc` :45-77. Drivers: lower-to-ir/slang-lower-to-ir.cpp:16460-16486 (prelink loop), slang-ir-specialize.cpp:1877.
- Callee: `__generic<T : IAdditive> [__unsafeForceInlineEarly] public T operator +=(in out T left, T right)`
  — wrappers.slang:350-357 (inner `plus` is values-only, so arg 0 `sum` is the sole ptr arg).
- The walk: `inlineFuncBody` collects ptr-typed call args (slang-ir-inline.cpp:764-772), clones body, then
  `propagateAddressSpaceFromInsts(_Move(ptrArgList))` at **:808 — once per inlined call**.
- `propagateAddressSpaceFromInsts` — source/slang/ir-passes/slang-ir-specialize-address-space.cpp:747-809:
  worklist BFS over uses; **function-local** `visited` HashSet (:749, no cross-call memoization); enumerates
  ALL uses of each worklist inst (:770) but only retypes `FieldAddress`/`GetElementPtr`/`GetOffsetPtr`/`Param`
  users (:790-805). Loads/stores/calls are enumerated and dropped.
- Quadratic mechanism: uses(`sum`) = Θ(N) at every walk (N−k not-yet-inlined calls each hold one arg use;
  each inline adds ~3 cloned load/store uses). N inlines × Θ(N) use-enumeration = Θ(N²), all waste for a
  Function-space local (no propagatable users exist). Introduced: walk-after-inline by #7731 (1e1a49ccf),
  extended by #12581/#12592; made hot by #12859's by-ref operator wrappers (3d595e6f5).
- Only 2 call sites of propagateAddressSpaceFromInsts: inline (:808, per-call, hot) and
  reconcilePointerSlots fixpoint (slang-ir-specialize-address-space.cpp:665, already batched).
- Intrinsic-op callees short-circuit in inlineCallSite (:454-476) without propagation — pure `__intrinsic_op`
  calls don't hit this; only `[__unsafeForceInlineEarly]` by-ref wrappers do.

## Candidate approaches
### Approach A: Batch propagation at pass level (recommended)
- Where: slang-ir-inline.cpp:808 + the pass drivers (performMandatoryEarlyInlining :1029; other
  InliningPassBase subclasses Type :1055 / Force :1229 / PreAutoDiff :1262 share inlineFuncBody).
- Behaviour delta: collect ptr-arg roots in the pass during inlineFuncBody; flush ONE
  propagateAddressSpaceFromInsts over the accumulated root set at end of pass run, instead of per call.
  Total walks: N → 1 per pass invocation ⇒ linear.
- Why sound: propagation is an outward closure from roots through derived ops; cloned bodies use the
  original arg inst directly, so all cloned derived ops remain users of the root and one batched walk
  reaches the same fixpoint (single visited set even unions what N eager walks covered). No inlining
  decision reads address spaces between calls.
- Tradeoffs: strictly less work; matches the existing batching idiom (the other call site at
  specialize-address-space.cpp:665 is already a batched fixpoint; deferBufferLoadInFunc and the type
  legalizer batch the same way).
- Risk: ordering assumptions between inlines (e.g. debug-info clone #14325) — nothing observed reads
  address spaces mid-pass, but the fixer should confirm; keep per-function flush granularity if needed.

### Approach B: Gate the walk on callee-body shape
- Where: slang-ir-inline.cpp:764-772.
- Behaviour delta: skip propagation when the callee body contains no pointer-derived ops
  (FieldAddress/GetElementPtr/GetOffsetPtr) reachable from its pointer params and no pointer-typed block
  params — the walk cannot retype anything then. `operator +=` body is load/call/store ⇒ skipped.
- Tradeoffs: keeps eager semantics for callees that need it; gate scan is O(|callee body|) (tiny, memoizable).
- Risk: must argue caller-side pre-existing propagatable users of the arg don't rely on this walk
  (arg types are walk inputs, never outputs — plausible, but a proof obligation B carries and A doesn't).

### Approach C: Memoize per (root, root-type)
- Where: slang-ir-inline.cpp:808 / propagateAddressSpaceFromInsts.
- Behaviour delta: skip re-walk when the root's type is unchanged since its last walk.
- Risk: cross-invocation state + invalidation when new propagatable users appear; most fragile of the three.

## Recommended path
Mechanism: verified by (1) code reading of inlineFuncBody:808 + propagateAddressSpaceFromInsts:747-809,
(2) timing scaling 4k→32k (ratios ×2.0/×2.4/×4.5), (3) `-report-detailed-perf-benchmark` attribution
(pass = 98% of generateIR), (4) shared-vs-own-variable experiment (uses-per-pointer is the superlinear term).
Recommended: Approach A — batch propagation at pass level in the inliner. Fixes the whole class
(any many-inlined-calls-sharing-a-pointer shape, incl. #15117's defer amplification) at the layer that
produces the repeated work, using the subsystem's existing batching idiom. B is a viable complement if
pass-level batching hits an ordering surprise.
Size: ~50-80 changed lines — one PR, no stack.
Repro command: slangc repro-32000.slang -no-codegen -report-detailed-perf-benchmark (scratch: memory/scratch/i15191/).
Acceptance criteria: filer's repro scales ~linearly (per-doubling ratio ≤ ~2.1; N=32k no longer
pass-dominated — expect ~4s total on the triager box vs 15-20s); existing defer tests
(tests/language-feature/defer/*) and address-space specialization tests pass; full slang-test suite green
(SPIR-V storage-class correctness is the walk's purpose — #7731/#12581/#12592 must stay fixed).

## Classification
- Category: bug (performance). Severity: medium (correct output, pathological compile time at realistic
  defer counts: ~226s per filer with #15117). Component: IR. Priority: P2. Duplicate: no
  (#12040 was a different quadratic, type legalization, closed).
- Labels: `reproduced` applied (verified on master 12cd7048a). `regression` NOT applied: quadratic term
  plausibly entered with #12859's by-ref wrappers (pre-#12859 linear behavior inferred from history, not measured).
  Existing `heterogeneity` label left untouched. Issue Type set to Bug (was blank).
- Not a GPU/runtime issue — pure frontend compile-time; CPU repro is definitive.

## Sources
- DeepWiki: propagateAddressSpaceFromInsts purpose/inputs (repairs cloned-callee pointer types after
  inlining; only propagates from roots whose pointer type already carries a concrete address space;
  retypes FieldAddress/GEP/GetOffsetPtr/block params). Inliner pass policies (mandatory-early =
  intrinsic-op + unsafeForceInlineEarly; batching idioms elsewhere: deferBufferLoadInFunc, type legalizer).
- Shared KB: wiki/concepts/slangc-wave-vm-and-inliner.md (inliner fixpoint mechanics),
  wiki/concepts/misc-f0909b1-measuring-compiler-and-pr-behavior.md (scaling-measurement discipline),
  wiki/concepts/slang-compiler-ir-address-space-specialization.md (pass failure modes).
- Issue filer data (Windows/Release): 8k 0.8s / 16k 2.3s / 32k 7.3s / 64k 48.9s.
