---
type: history
title: "#14524 chain history — filing, triage, 429 gate, review rounds, ship"
description: "Condensed chronology of the #14524 fix chain (2026-11-17 → 12-16). Current state lives in the live record; new dated entries go here."
---

# #14524 chain history

New dated entries append here; the live state stays in
[14524-dse-store-read-by-resource-content-load.md](14524-dse-store-read-by-resource-content-load.md).

**11-17 06:19Z filing.** `issue_opened` (nv-slang-bot, residual of #14420 found by our reviewer
chain while reviewing draft PR #14521 — explicitly NOT a regression of it). Verified the active
canonical-thread session was my own (no sibling-dispatch risk); triager dispatched with post
authorization. No fix chain without operator go-ahead per policy.

**11-17 06:39Z triage.** Reproduced cpu+cuda on master 8115e2d31; two-blind-spot analysis (see
live record); recommended `canInstHaveSideEffectAtAddress` read-aware case + `canAddrClassesAlias`
fix (covers all 4 call sites + both blind spots). Parked on operator go/no-go, one-shot re-check
timer armed.

**11-17 07:12Z GO.** Operator retro-release wave-2 directive; slang-fixer dispatched with the
triage-comment pointer and the note to read PR #14521's diff first.

**11-17 12:36Z–12:59Z implementation + infra.** Branch `fix/issue-14524` with
`canAddrClassesAlias` symmetric user-pointer aliasing + read-aware default arm; repro 3/3 lanes,
full suite 11559/11581 (22 = 20 pre-existing env + 2 by-design defer-aliasing regressions,
amended). Critique gate (kimi-k3 critic) 429'd 11 attempts over ~3h — fleet-wide NVIDIA inference
rate limit, no round records, gate cannot self-recover on quota exhaustion; #13833 chain had the
fleet alert, dedupe applied. **Branch discrepancy caught and corrected (12:38Z):** the reported
3rd commit (test amendments) was not on the remote; fixer pushed it after the correction
(branch @ `3c66150cd` ahead-by-3, Main re-verified live) — else the draft would fail CI and its
body would describe absent files. Decision on the 429 named to the operator as conditional on the
13:45Z retry.

**11-17 15:48Z retry SUCCEEDED; draft PR #14552 open.** Critic recovered ~15:00Z; rounds ran,
CODE_REVIEW advisories applied (`11e522cde`), draft opened with all 5 files; explanation comment
posted. The operator 429-decision closed moot.

**11-17 16:27Z R1 REQUEST_CHANGES** (0 bugs / 6 gaps / 0 questions): read-awareness covered only
the dedicated load-op spelling, predicate contract undocumented at slang-ir-util.h:534, missing
pinning tests. **17:20Z gaps addressed** @ `3fc3bd214` (plain-load spelling completed, contract
documented, dead code removed, +1 optimization test; A-4/A-5 coverage REFUSED with IR-dump
evidence + revert drills — cbuffer-nested buffers flatten to top-level params before DSE,
buffer-element stores never DSE'd, var-store elimination lives in SROA/simplifyNonSSAIR).

**11-17 17:53Z R2 REQUEST_CHANGES** (0 bugs / 4 gaps / 1 clarity): read/write conflation in the
three write-only consumers, 2 missing behavior tests, test-data/comment mismatch, 1 dead switch
arm. **18:24Z SHIP @ `2cd5b2fe8`:** classification folded into one helper, header contract
("true ≠ write / false ≠ unread"), decimal-literal test data, load-forwarding regression test
(miscompile direction `[2,3,7,5,3]`); repro 3 scenarios × 3 lanes (cpu/vk/cuda, -g0, L40S);
bugs+optimization+ir 1182/1182; codex PLAN/CODE/OUTPUT approve (one concurrent-write race zeroed
the state file mid-rounds, repaired + re-recorded). Two rounds per protocol, no third. The
18:30Z go/no-go re-check timer fired MOOT — its decision (07:12Z GO) predated the timer.

**12-16 05:15Z RE-VERIFIED NOT FIXED on master `81fe0d142`** (see live record for mechanism,
traps, evidence link). PR #14552 remains the fix, `mergeable_state=dirty`, awaiting human review.
