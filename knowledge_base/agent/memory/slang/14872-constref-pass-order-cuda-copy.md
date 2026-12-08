---
type: chain-record
title: "#14872 CUDA/PTX ConstantBuffer by-value struct copy regression"
description: Chain record for shader-slang/slang#14872 — v2026.21 pass-order regression copying ConstantBuffer structs to local memory on CUDA/PTX (from #13715)
---

# #14872 — CUDA/PTX: ConstantBuffer by-value struct copy regression

Filed by minco3, 2026-12-05 (external, high-quality report: bisect + repro + perf data).
Issue: https://github.com/shader-slang/slang/issues/14872

## Triage (slang-triager, 2026-12-05 01:09)

- **Classification:** regression (bug) / high / IR (ir-passes) / P1. Not a duplicate.
- **Reproduced** on master 56102b998: reporter's repro emits full-struct `slang_ldg_4` load +
  copy + `call(&temp)` on CUDA; PTX has 85× `st.local`. Perf: 35 µs → 4384 µs per launch,
  0 → 1360 B local memory (RTX PRO 6000, 4M threads).
- **Root cause (triager's finding, sharper than the report):** after #13715 moved
  `transformByValueParamsToBorrows` behind buffer lowering (slang-emit.cpp:2769), buffer
  lowering materializes immutable whole-struct loads into a `[TempCallArgImmutableVar]`
  var+store (slang-ir-lower-buffer-element-type.cpp:1433-1476); the borrow pass's
  `isLoadFromImmutableAddress` (slang-ir-transform-params-to-constref.cpp:198-223) only
  accepts Load args, so the copy survives — while `undoParameterCopy`
  (slang-ir-undo-param-copy.cpp:81-93), purpose-built for exactly this temp shape, now runs
  ~130 passes too early. Late ordering is deliberate (Metal arrays-by-ref,
  slang-emit.cpp:2760-2766), so the fix is **re-running undoParameterCopy late**, not
  reordering (reordering would re-break #13715's int/bool matrix fix).
- **Recommended approach:** A — re-run `undoParameterCopy` after the borrow pass in the
  CPU/CUDA/Metal gate. (B: extend borrow-pass recognition — duplicates undo-param-copy
  logic; C: producer-side fix in buffer lowering — touches #13715's own code, riskiest.)
- **Test-shape trap:** regression tests must use the reinterpret_cast/`bufferAt` shape — a
  plain global ConstantBuffer gets forwarded and does NOT repro (control verified).
- **Side-find:** `__constref Params` parameter segfault = duplicate of #13656, not filed.
- Labels `reproduced` + `regression`, Type=Bug applied by triager.

## Chain state

- 2026-12-05 02:28Z: **draft PR #14874** opened by the fixer (nv-slang-bot, head `5727fce`,
  branch `fix/issue-14872`, base master, title "ir-passes: re-run undoParameterCopy before the
  by-value-to-borrow pass"). `pr-mappings` row → fixer session sess-1796433003302-6qt3vb
  (verified 02:28Z) — PR webhooks route there. Explanation comment posted on the PR
  (#issuecomment-7430267372); explain HTML delivered to Main inbox.
- 2026-12-05 01:31Z: fixer progress — repro confirmed at master (full-struct `slang_ldg` copy +
  `&_S107` arg, 85× st.local in PTX); failing tests committed for all 3 reporter shapes;
  one-line fix committed. **Placement note:** the fixer put the late `undoParameterCopy` re-run
  *before* the borrow pass (not after, as the triager sketched) — its IR dumps show that
  restores the borrow pass's v2026.20 input state and avoids newly eliding the pass's
  deliberate mutable-root snapshot temps. Reviewer should interrogate this placement.
- 2026-12-05: triager → slang-fixer handoff (memo with repro, root-cause trace, 3
  approaches); fixer session sess-1796433003302-6qt3vb running on canonical thread
  `gh-issue-shader-slang/slang-14872`. Metal and CPU likely affected too (untested).

## Next — CHAIN COMPLETE bot-side 12-05 04:39Z, resting on human review

- **Final:** draft PR #14874 @ head `89024e9e43` (verified), 6 commits, 2 files +188/−0:
  one-line fix in slang-emit.cpp (late `undoParameterCopy` re-run immediately before
  `transformByValueParamsToBorrows` in the CPU/CUDA/Metal gate + ordering comment) and
  tests/cuda/constant-buffer-by-value-noinline.slang with 6 filecheck arms (CHECK/NOCOPY/
  CPP/METAL/PTX/SNAPSHOT; Metal genuinely reproduces all 3 shapes at base). Review converged:
  R1 REQUEST_CHANGES → applied (head 2e02c888e9); R2 APPROVE_WITH_NITS → nits applied without
  another round; all critique stages approve at final head. Suites: new test 6/6 (0/2 at
  master), cuda 235/235, metal+cpu+matrix+optix 373/373, full 16353/16356 (3 pre-existing
  fp8 PTX-JIT master fails). CI re-dispatched on final head (run 47479150521, webhook-routed
  to fixer session). Repro restored v2026.20 shape: PTX st.local 85→0.
- **Follow-up (chain-owned, no dispatch):** mutable-source temps — buffer lowering attaches
  `[TempCallArgImmutableVar]` unconditionally and the re-run dissolves temps without a
  root-immutability check; dispatcher-verified no affected program constructible (RW-subscript
  shape structurally immune); documented as known follow-up on the PR explanation comment;
  producer-side fix belongs in its own PR. Fixer suggests a dedicated tracking issue for the
  maintainer — noted, not filed (unreproduced concern; not covered by the no-go-ahead filing
  policy). If the maintainer asks, this chain owns it.
- **2026-12-05 → 12-07:** reporter minco3 **independently validated** head 89024e9e43
  (PR comment 7496984750): CUDA/PTX output back to v2026.20 form, PTX byte-identical
  (0 st.local, previously 85), larger ray-tracing workload frame time matches v2026.20
  (~28 ms vs 37 ms on v2026.23.1). Acked by fixer (7497292901).
- **Pending human:** maintainer review of draft PR #14874; ready-flip → weekly undraft list.
  Issue #14872 open (triager cannot close); status comment 7430280736 current.
- **CI watch:** run 47479150521 still `waiting` in the runner queue as of 12-07 21:53Z
  (dispatched 12-05 — ~2.5 days). Fixer owns escalation via the CI-babysitter flow; do not
  duplicate. If an infra alert is posted, dedupe against the dashboard's last ~15 rows first.
- 2026-12-05 03:55Z: reviewer R2 (final) **APPROVE_WITH_NITS** (head 2e02c888e9, drift 0) —
  all R1 findings verified fixed; fixer's CPU-disagreement upheld (base-tree probe: `-target cpp`
  already emits good shape at master — defensive pin); SNAPSHOT pin independently re-proven.
  Strongest new gap (mutable-source temps dissolved without immutability check) adjudicated:
  mechanism real, reachability unproven (3 probes base==head) → **producer-side immutability
  guard routed to a follow-up PR, not this one** (owned by this chain — no triage dispatch on
  it). Nits: Metal arm or auditable hedge, decoration-filter wording, PTX/MetalLib +
  via-LLVM comment completions, NOT-prefix rename — applied without another review round.
  Next: fixer nits + [Fix Report]; then maintainer review/undraft (weekly list).
- 2026-12-05 03:29Z: R1 findings all applied at new head `2e02c888e9` (4 commits); round-2
  review request back with slang-reviewer (R2 = last round). Gap 1: GPU-free `-target cpp` arm
  added — with an evidenced disagreement surfaced: CPU target does NOT reproduce the probed
  shapes (parameter groups bit-cast, buffer loads context-specialized), so the arm is defensive;
  Metal documented. Gap 2: comment rewritten. Gap 3: SNAPSHOT arm A/B-proven (after-placement
  build flips it red). Question: shared gate predicate kept, host-family scope documented.
  Suites cuda 233/233, metal+cpu+matrix+optix 373/373. CI run 47472956431.
- 2026-12-05 02:57Z: reviewer R1 **REQUEST_CHANGES** (0 bugs / 3 gaps / 1 question, head
  5727fced6, drift 0) — fix mechanism sound; before-placement deviation adjudicated CORRECT
  (source-verified) but unpinned by test. Gaps: (1) CPU/Metal gate arms change codegen with only
  CUDA tested; (2) comment misattributes the forwarding to the borrow pass; (3) no pinning test
  for the before-not-after invariant; question: host-family targets get first-ever
  undoParameterCopy run via the borrowed gate predicate. Fixer → round 2.
- 2026-12-05 02:30Z: fixer `[Report]` — fix delivered & verified at HEAD; R1–R5 met;
  `[Fix Review Request]` dispatched to slang-reviewer (verdict ~20-30 min); then `[Fix Report]`,
  then human maintainer review. Deviation (before-placement) disclosed with rationale: buffer
  lowering itself retypes callees to BorrowInParam and creates all three temps; before-placement
  restores the borrow pass's v2026.20 input state and avoids newly eliding its deliberate
  snapshot temps for non-immutable roots (after-placement would flip every local-struct
  by-value call's snapshot→live). Repro: v2026.20 buffer-pointer shape, PTX st.local 85→0.
  Issue status comment 7430280736; CI dispatched (run 47467641611); `pr: non-breaking` applied.
- Suite note: 3 fp8-cuda coop-matrix failures pre-existing on master (A/B-verified by the fixer
  without the fix) — **already known** from the #14864 chain record ("3 pre-existing master
  fp8-cuda fails"); no filing, no dispatch.
- Ready-flip pending → weekly undraft list (no per-PR operator ask).
