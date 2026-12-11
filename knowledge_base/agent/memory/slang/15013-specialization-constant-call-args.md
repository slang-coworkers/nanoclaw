---
type: chain
title: "#15013 Specialization for constant call arguments"
description: -O1 SPIR-V inline-expands a dead call tree guarded by a literal-false bool arg; spirv-opt DEFAULT pass list runs DeadBranchElim before InlineExhaustive with nothing after CCP. Triaged, parked awaiting maintainer fix request.
tags: [slang, triage, parked, spirv-opt, inlining, sccp]
---

# #15013 — Specialization for constant call arguments

**State (2026-12-10):** TRIAGED + PARKED. Enhancement (compile-quality bug
impact)/high/target-emit SPIR-V (downstream spirv-opt pass list)/P2. Labeled
`reproduced`, Type=Bug. Parked on the issue with the "bot-fix label / @nv-slang-bot
fix" ask — wakes only on a maintainer fix request. No fixer handoff.

**Chain:** thread `gh-issue-shader-slang/slang-15013`; owner slang-triager. Webhook
`github.issue_opened` 2026-12-10 21:20 UTC, author pdeayton-nv (MEMBER, NVIDIA).

**Symptom:** `slangc repro.slang -target spirv-asm -O1` (DEFAULT opt level) fully
inlines a 15-deep undecorated call tree and leaves 32,768 `OpExtInst Sin` in dead
blocks (2.11 MB SPIR-V, ~1.02 s) even though the `enabled` guard is literal `false`
at the top call (`grow6(false, ...)`). `-O2`/`-O3`: 0 sins (~3 KB);
`-O1 -DPRUNE_DEAD_PATH`: 0 sins (4.5 kB, 0.15 s). Reproduced on master 2c614dec6.

**Root cause (triager finding, experimentally established):** NOT Slang's IR pipeline —
Slang has no interprocedural const-prop (SCCP intraprocedural, IRCall → lattice Any,
slang-ir-sccp.cpp:1242-1248) and no general inliner (decoration-driven only,
slang-ir-inline.cpp:178), so the call tree survives to emission. The blowup is in the
spirv-opt DEFAULT (-O1) pass list, source/slang-glslang/slang-glslang.cpp:338-395:
DeadBranchElim (:367) runs BEFORE InlineExhaustive (:370), and nothing removes
unreachable blocks after CreateCCPPass (:379). HIGH/MAXIMAL already run
DeadBranchElim after CCP (:495/:498) — hence -O2/-O3 clean. Verified by replaying
the -O1 pass sequence on the -O0 binary (reproduces blowup) and adding
`--eliminate-dead-branches` after `--ccp` (0 sins, 11.5 KB on full repro).

**Approaches:**
- **A (recommended):** add CreateDeadBranchElimPass after CreateCCPPass in the DEFAULT
  list (slang-glslang.cpp:379), mirroring :495-:498 — ~2 lines + regression test,
  empirically verified. SPIR-V-only; doesn't help #14752's spec-constant case.
- B: constant-arg function specialization in slang-ir-specialize-function-call.cpp
  (:225/:1362) — the titular feature, cross-target, ~100-200 lines, needs bloat guard;
  overlaps maintainer SCCP overhaul #13994 — coordinate first.
- C: IPSCCP — deferred to the announced #13994 overhaul.

**Cross-refs:** related #14752 (same -O1 exhaustive-inline blowup, spec-constant
angle), #15014 (companion, same author, struct-field const-prop), #13994, #14473/#14478
umbrella. Overlapping -O1 spirv-opt fix surface with same-day #15012 — if a fix is
requested on either, check both.

**Artifacts:** triage 5-bullet = issue comment 7601577872;
[triage memo](triage-memos/triage-15013.md) (approach-A solution brief ready to
forward to slang-fixer on a fix request).
