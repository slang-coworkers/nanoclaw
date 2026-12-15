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

## TERMINAL (12-15 01:17Z — superseded by maintainer's own PR #15154)

- Our PR #14874 **closed as superseded**; jkwak-work opened his own PR **#15154** ("Pass
  ConstantBuffer data by address to by-value callees", `Fixes #14872`) with the same producer
  design we verified at head `9af6198` — store-write-back removal, dead-load removal, shared
  predicate, regression test all match his final design. #15154 OPEN, unmerged as of 01:20Z;
  merge auto-closes issue #14872 (verified live: still open). Fixer worktree cleaned, sentinel
  removed, stands down; re-engages only if maintainers ask for the regression test or the
  resource/unsized exclusions to be folded into #15154. Issue status comment (7430280736)
  points at #15154.
- Register: `maintainer-driving` terminal disposition. Operator terminal note DM'd (msg 61).
- **Standing (unresolved, not blocking):** NVIDIA driver bug — libnvidia-glvkspirv 595.91.07
  SIGSEGVs vkCreateComputePipeline on spirv-val-clean modules (trigger removed by jkwak's
  dead-load delta, so latent again). Reproducer package available from the fixer; offered to
  the operator twice (msgs 57/59, terminal note msg 61), no response — do not re-offer
  mechanically; fold into the weekly list if it stays unanswered.

## RESOLVED bot-side (12-15 00:43Z, resting on human review)

- **Final fix at head `9af6198`** (15 commits, 4 source files + test, verified live: non-draft,
  open): jkwak-work's two tested deltas applied per csyonghe's review (6339742131) + jkwak's
  mechanism correction — shared `isImmutableLocationForLoadDeferral` predicate
  (ConstantBuffer/ParameterBlock/borrow params; RO StructuredBuffer excluded for aliasing),
  immutable-root whole-composite loads deferred via `castStorageToLogicalDeref` with no temp
  (resource-laden + unsized composites excluded, evidence-backed), late `undoParameterCopy`
  re-run dropped, store-forwarding now removes the write-back store (**fixed Class 1**, the
  invalid-SPIR-V bug), borrow pass removes forwarded dead loads with a dedupe guard for
  `foo(p, p)` (**fixed Class 2's trigger** — the guard fixed a review-caught use-after-free).
- **Suites:** cuda 247/247, dispatch/descriptor-handle/CB/PB 1064/1064, metal+cpu+matrix+
  gh-6698 609/609, spirv+compute+glsl 2615/2615; 6-arm regression test green; the 5
  vk-crashing arms + 6 invalid-SPIR-V dispatch tests all pass (independently re-verified by
  CODE_REVIEW on the L40S). Repro: v2026.20 shape, PTX st.local 85→0, zero
  `[TempCallArgImmutableVar]`.
- **Surface:** resolution posted (PR cmt 7718615656); jkwak's mechanism correction
  acknowledged on the issue (status comment updated in place); CI on final head run
  49427989516 (webhook-routed to fixer session). Register disposition CLEARED (back to
  plain awaiting_human tracking). Operator close-out DM'd (msg 59).
- **Standing offer:** NVIDIA driver bug (libnvidia-glvkspirv 595.91.07, vkCreateComputePipeline
  SIGSEGV on spirv-val-clean modules) remains real + latent — reproducer package available from
  the fixer; offered to operator twice (msgs 57, 59), no response as of 12-15 00:45Z.
- **Pending human:** maintainer review of PR #14874 (csyonghe + jkwak-work engaged); issue
  #14872 open until merge.

## REDESIGN + vk BLOCKER (12-14)

- **2026-12-14 23:53Z: fixer's CI triage** (PR cmt 7717953378, answering jkwak's 7717448897) —
  **two failure classes at head 6406faa, both root-caused:**
  - **Class 1 — real slang bug in the deferral (ours):** six dynamic-dispatch CI tests emit
    invalid SPIR-V (store to a uniform-block address, VUID-StandaloneSpirv-Uniform-06925;
    smoking gun: OpAccessChain `%_ptr_Uniform__std140` + OpLoad + OpStore back to the same
    `%105`). Mechanism: cast-propagation temp-elimination's write-once assumption is violated
    by anyvalue/dispatch consumers writing through load-derived addresses — the immutable-source
    condition covers the load side, not the consumer side. Fixer asked csyonghe for the shape he
    wants (no more improvised exclusions). **Parked on csyonghe.** (My earlier store-left-behind
    inference pointed at the right VUID class but the wrong mechanism.)
  - **Class 2 — NVIDIA driver bug (not ours):** libnvidia-glvkspirv 595.91.07 segfaults
    `vkCreateComputePipeline` on spirv-val-clean modules; five vk arms; minimal trigger bisected
    (chains + call, receiver eliminated; the old v2026.20 materialization never produced the
    shape — latent driver bug). Reproducer package available from the fixer on request.
  - PR surface refreshed as asked: new title "ir-passes: defer immutable-root buffer loads to
    their use sites", rewritten description, refreshed explanation comment.
  - Operator DM updated (msg 57): corrected picture + offer to hand the driver-bug package for
    internal routing. Register disposition refreshed (still human-debate, Class 1).
- **2026-12-14 23:48Z:** jkwak-work posted a **mechanism correction to the triage** on the
  issue (cmt 7717845239), relayed verbatim to the fixer owner session (seq 32, in_reply_to its
  #44). Key content: the triage's root-cause narrative was wrong on 4 points (undoParameterCopy
  was never moved by #13715; the copy comes from buffer lowering's kIROp_Load temp, the borrow
  pass never reaches the call site; the 2nd-run fix is shape-based and unsafe for mutable X;
  the late-position rationale is Metal-only). He tested a producer-side fix — same direction as
  csyonghe's review and the fixer's redesign: no temp for loads from borrowable locations
  (ConstantBuffer/ParameterBlock/borrowed-in param; RO StructuredBuffer excluded — aliasing),
  one shared predicate, `castStorageToLogicalDeref` on the buffer address. **Two smaller
  changes his fix needs:** (1) the kIROp_Store write-once-temp forwarding must also REMOVE the
  store into the temp — otherwise it writes back to its source, which can now be a
  ConstantBuffer → **store into a uniform block = invalid SPIR-V**; (2) the borrow pass must
  remove the forwarded load when nothing else uses it (else dead `__ldg` on CUDA). His fix:
  PTX 7 ld.global / 0 st.local, Metal passes the constant pointer for all 3 shapes.
  **Orchestrator note flagged to the fixer:** change (1) is a direct candidate for the vk
  SIGSEGV class (all 5 failing tests are (vk) arms, cuda arms green) — inference, unverified.
- Separately, jkwak-work also pinged on PR #14874 ("CI workflows are failing", cmt 7717448897)
  — that webhook routed to the fixer session directly (seq 30); expected red per the undraft.
- **2026-12-14 23:07Z:** csyonghe reviewed the draft PR and requested a **producer-side
  redesign**; the fixer implemented it at new head **`6406faa`** (PR #14874): the late
  `undoParameterCopy` re-run is DROPPED; buffer lowering defers immutable-root loads directly
  (R1-R3), one shared predicate `isImmutableLocationForLoadDeferral`, resource + unsized
  exclusions (each evidence-backed). Repro dump has zero `[TempCallArgImmutableVar]` incl. the
  maintainer's in-callee copy. Green: cuda 247/247+optix, metal/cpu/matrix/constant-buffer/
  parameter-block 361/361, spirv+compute+glsl 2615/2615, regression test 6/6; gh-6698
  diagnostic restored. (The old bot-side fix at 89024e9e43 — reporter-validated 12-07 — was
  superseded by this redesign.)
- **Blocker: vk SIGSEGV class** — five tests SIGSEGV the render-test server on their `(vk)`
  arms with `-output-using-type`; A/B-verified branch-only (pass at parent commit, cuda arms
  pass); not localized after two fix attempts. Examined test's SPIR-V structurally equivalent
  old-vs-new, passes spirv-val. Fixer's dump clue on the thread: the deferral may fire in a
  later buffer-lowering invocation after interface specialization. Findings + question posted
  to csyonghe: PR cmt 7716935094. Worktree /workspace/agent/wt-slang-14872.
- **PR state:** flipped OUT OF DRAFT by jkwak-work 12-14 21:38Z — CI on the new head will
  surface the vk failures (expected; not an unexplained red).
- **Parked:** register entry `human-debate` in supervisor-state.json (12-14 23:10Z); decision
  named on orchestrator-dashboard (msg 51, this thread). Fixer resumes on csyonghe's direction
  (webhooks → sess 6qt3vb) or digs autonomously next session.

## Next — CHAIN COMPLETE bot-side 12-05 04:39Z (superseded by the 12-14 redesign above)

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
