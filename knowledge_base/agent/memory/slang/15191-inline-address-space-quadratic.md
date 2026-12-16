---
type: chain-record
title: "#15191 — performMandatoryEarlyInlining quadratic on many inlined calls sharing one by-ref pointer"
description: "Triaged + parked 12-15: inlineFuncBody runs propagateAddressSpaceFromInsts per inlined call, enumerating all uses of the shared pointer arg → Θ(N²). Fix = Approach A, batch propagation at pass level, ~50-80 lines. Awaiting maintainer bot-fix."
---

# shader-slang/slang#15191 — performMandatoryEarlyInlining is quadratic in inlined calls taking the same variable by reference

- **State:** TRIAGED + PARKED 2026-12-15. Filed by csyonghe (maintainer, self-assigned —
  not a stand-down per R6), label `heterogeneity`, found while working on #15117.
- **Classification:** bug (performance) / medium / IR (inline × address-space
  specialization) / P2 / no duplicate (#12040 was a different quadratic in type
  legalization, closed).
- **Mechanism (triager-verified on rebuilt master 12cd7048a, Release, Linux):** every
  `sum += k;` lowers to a `[__unsafeForceInlineEarly]` call to the numerics wrapper
  `operator +=(in out T left, T right)` (wrappers.slang:350-357), so all N statements
  hold a use of the same `%sum` pointer. `inlineFuncBody` calls
  `propagateAddressSpaceFromInsts` once per inlined call (slang-ir-inline.cpp:808); the
  worklist BFS (slang-ir-specialize-address-space.cpp:747-809, function-local `visited`
  :749) enumerates ALL Θ(N) uses of the root but only retypes
  FieldAddress/GetElementPtr/GetOffsetPtr/block-param users — none exist for a plain
  Function local — so N × Θ(N) = Θ(N²) pure enumeration. Verified by timing scaling
  (N=4k/8k/16k/32k → 0.92/1.80/4.36/19.73s; ratios ×2.0/×2.4/×4.5), pass attribution
  (98% of generateIR at N=32k), and a discriminating experiment (same 32k calls over 8
  variables: 14.6s → 7.2s — superlinear term scales with uses-per-pointer). Same shape
  explains #15117's 226s defer amplification (every exit copies every pending defer body).
  Walk introduced by #7731, made hot by #12859's by-ref operator wrappers. Not marked
  `regression` — pre-#12859 linearity inferred, not measured.
- **Recommended fix:** Approach A — batch propagation at pass level: collect ptr-arg
  roots during `inlineFuncBody`, flush ONE `propagateAddressSpaceFromInsts` over the
  accumulated set at end of pass run (total walks N → 1 ⇒ linear). Sound because
  propagation is an outward closure from roots and cloned bodies use the original arg
  inst directly; mirrors the already-batched fixpoint at the walk's only other call site
  (reconcilePointerSlots, specialize-address-space.cpp:665). ~50-80 lines, one PR, no
  stack. B (gate walk on callee-body containing pointer-derived ops / ptr block params)
  is a viable complement if batching hits an ordering surprise (carries a proof
  obligation A doesn't); C (per-(root,type) memoization) most fragile.
- **Acceptance:** filer's repro scales ~linearly (per-doubling ratio ≤ ~2.1; N=32k no
  longer pass-dominated); defer tests (tests/language-feature/defer/*) and address-space
  specialization tests pass; SPIR-V storage-class correctness from #7731/#12581/#12592
  stays fixed. Repro kept at memory/scratch/i15191/.
- **Chain:** triager session on canonical thread `gh-issue-shader-slang/slang-15191`;
  `reproduced` label + Issue Type Bug applied (additive; human `heterogeneity` label
  untouched); verdict posted (cmt 7726870920) ending with the `bot-fix` /
  `@nv-slang-bot fix` invitation. Next-action owner: maintainer fix request — webhooks
  deliver it, no re-check timer.
- Full memo: [triage-memos/triage-15191.md](triage-memos/triage-15191.md)
