---
type: project
title: "slang#14524 — dead-store removal drops a store that a resource-content load reads"
description: "Bot-filed 11-17 residual of the #14420 DSE bug class (resource-content load channel). Fix shipped as draft PR #14552 @ 2cd5b2fe8 (2 review rounds, 0 bugs, declines justified). 12-16 RE-VERIFIED NOT FIXED on master 81fe0d142: #14809 gates only the call arm; PR #14552 remains the fix, needs rebase (dirty) + test-directive migration for #14867. Awaiting human review; ready-flip weekly list."
---

# slang#14524 — DSE drops a store that a resource-content load reads

**Bug.** `tryRemoveRedundantStore` (`slang-ir-redundancy-removal.cpp`) intercepts only
`kIROp_Load`; resource-content loads (`RWStructuredBufferLoad` etc.) fall to the
`canInstHaveSideEffectAtAddress` default arm, count as side-effect-free in
`IRInst::mightHaveSideEffects`, and the store they read gets eliminated. Actual removal site:
`deferBufferLoad`'s `removeRedundancyInFunc` (slang-ir-defer-buffer-load.cpp:345). Siblings of the
same class: [#14420](14420-dse-drops-store-read-by-nosideeffect-callee.md) (call channel, fixed by
PR #14521) and #13466 (callee-pointer channel).

**Triaged 11-17:** bug / high / P1 / IR, reproduced on master cpu+cuda, broader than filed — two
blind spots: (1) resource-content ops bypass the DSE read check (`doesOpReadResourceContents`
exists but is never consulted); (2) `canAddrClassesAlias` (slang-ir-util.cpp:1422) classifies
`__getAddress` UserPointers as never aliasing resource roots, so the literal repro miscompiles even
though it lowers to plain `load`.

**Fix (PR #14552, draft @ `2cd5b2fe8`, 6 commits, `pr: non-breaking`):** read-aware
resource-contents case in `canInstHaveSideEffectAtAddress`'s default arm + symmetric user-pointer
aliasing in `canAddrClassesAlias`; conservative-only, merge-compatible with in-flight #14521.
Two review rounds (R1/R2 REQUEST_CHANGES, 0 bugs, direction sound + monotone-conservative), all
polish applied. **Declined with justification** (kept for the human who picks it up): (1)
predicate write/read SPLIT — #14521's `MemoryEffectMode` design owns it; re-gate the plain-load
arm to ReadsOrWrites when #14521 lands; (2) CB-nested identity-arm test — harness-blocked
(cpu COMPARE_COMPUTE segfaults binding a cbuffer-nested buffer; INTERPRET rejects it),
comment-documented; (3) non-forwarding-across-reads pin impossible (reads don't mutate).
Full chronology incl. the 429-critique-gate saga and the branch-discrepancy correction:
[14524-history](14524-dse-store-read-by-resource-content-load_history.md).

**12-16 RE-VERIFIED NOT FIXED on master `81fe0d142`** (fixer report, Main-verified live; evidence
comment [7760099738](https://github.com/shader-slang/slang/issues/14524#issuecomment-7760099738)).
#14809's `canCallAccessAddress` gates only the `kIROp_Call` arm (slang-ir-util.cpp:1888 →
redundancy-removal.cpp:606); the non-call channels persist — `canAddrClassesAlias` still says
UserPointer never aliases a bound buffer (slang-ir-util.cpp:1490), `RWStructuredBufferLoad` never
treated as a read of the address. Repro `[2,3,7,5,3]` → actual `[2,3,2,2,5]` on 0/3 lanes
(cpu/vk/cuda, L40S).

**Traps for whoever re-checks:** miscompile hides at `-g2` — pin `-g0`; without `libslang-llvm.so`
the lanes "pass" vacuously (FileCheck absent) — fetch the release lib for a verified FAIL. Repro
and traces: `/workspace/agent/repro-14524/`; verify worktree `wt-slang-14524-verify` kept with
sentinel (bug is live).

**Rebase note (PR is `mergeable_state=dirty`):** master #14867 (553d7a50b) removed the
`//TEST(compute):` directive syntax — the PR's test lines must migrate to
`//TEST:COMPARE_COMPUTE(targets=cpu|vk|cuda, …)`, and a `targets=vk` line must not also carry
`-emit-spirv-directly`.

**State: TERMINAL for bot delivery — open draft PR #14552 awaiting human review; webhook-driven;
ready-flip on the weekly undraft list.** Issue had human assignee (jkwak-work) at the 11-17
re-check — attention, not a stand-down.
