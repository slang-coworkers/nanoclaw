---
type: chain
title: "#15012 Constant propagation through field stores"
description: -O1 SPIR-V inlines a dead call tree guarded by a struct field stored false; constructSSA partial-store gap + spirv-opt preset. Triaged, parked awaiting maintainer fix request.
tags: [slang, triage, parked, ir-ssa, sccp, spirv-opt]
---

# #15012 — Constant propagation through field stores

**State (2026-12-10):** TRIAGED + PARKED. Bug/medium/IR (constructSSA + SCCP; secondary
spirv-opt preset)/P2. Labeled `reproduced`, Type=Bug. Parked on the issue with the
"bot-fix label / @nv-slang-bot fix" ask — wakes only on a maintainer fix request. No
fixer handoff.

**Chain:** thread `gh-issue-shader-slang/slang-15012`; owner slang-triager. Webhook
`github.issue_opened` 2026-12-10 21:20 UTC, author pdeayton-nv.

**Symptom:** local `Options` struct, `options.enabled = false`, separate field
`options.scale` written on two control-flow paths → at `-O1` the guarded dead call tree
(`dead9`…) is inline-expanded: 32,768 `sin`, 2.12 MB, 1.21 s. `-DPRUNE_DEAD_PATH` or
`-O2`/`-O3`: clean (0 sins, 14.8 kB, 0.16 s). Reproduced on master 2c614dec6.

**Root cause (triager finding):** `options.enabled = false` is a *partial* struct field
store and never folds before inlining. Three approaches:
- **A (recommended, root cause, all targets):** partial-store promotion/scalarization in
  constructSSA — slang-ir-ssa.cpp:497-597, gap self-documented at :522-529.
- B: store-to-load forwarding in SCCP (slang-ir-sccp.cpp:1246) — narrow band-aid.
- C: spirv-opt DEFAULT preset reorder (slang-glslang.cpp:366-390) — SPIR-V-only
  mitigation, intersects #14752.

**Cross-refs:** triager says no dupe; related #14752, #12787. **Note:** same-day #15014
(same author family, 32,768 sins at -O1, dead call tree guarded by a false struct field)
was root-caused to *intra-procedural SCCP (no constant-return propagation,
slang-ir-sccp.cpp:1242) + the same -O1 spirv-opt preset* — different reproducer shape
(field set in a callee `configure` vs local partial store), overlapping fix surface.
If a maintainer requests a fix on either, check both before scoping.
[15014 record](15014-constant-returned-fields-propagation.md)

**Artifacts:** triage 5-bullet = issue comment 7601395417;
[triage memo](triage-memos/triage-15012.md) (recommended-path solution brief).
