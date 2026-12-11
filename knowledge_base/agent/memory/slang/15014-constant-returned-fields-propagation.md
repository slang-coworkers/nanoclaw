---
type: chain
description: shader-slang/slang#15014 — dead call tree guarded by a struct field false on every return path is not pruned; -O1 SPIR-V carries 32,768 sins (2.13 MB); triage complete 2026-12-10, parked (no maintainer fix request)
tags: [slang, spirv, optimizer, sccp, spirv-opt-preset, dead-code-elim]
---

# Chain: slang#15014 — Propagation of constant returned fields

- Issue: https://github.com/shader-slang/slang/issues/15014 — author pdeayton-nv (NVIDIA, MEMBER, self-assigned), opened 2026-12-10.
- Thread: `gh-issue-shader-slang/slang-15014`.
- Dispatched 2026-12-10 21:24 (issue_opened webhook; live read clean — open, no labels, 0 comments; sessions-list hit verified as my own webhook bubble `sess-1796937655801-gflxaw`, not a sibling owner). 👀 reaction posted.

## State (2026-12-10 21:37) — TRIAGED + PARKED

Triage COMPLETE: reproduced on master `2c614dec6` — default `-O1` SPIR-V = 32,768 `sin` /
2.13 MB / 3.3 s compile (with `-DPRUNE_DEAD_PATH`: 0 sins / 16.9 KB / 0.35 s). `-O2`/`-O3` output
is clean but compile time unchanged. Classification: bug / medium / target-emit (SPIR-V) + IR
optimizer / P2; duplicate: no (related: #14752, #15011). Triage comment 7601326436 posted (ending
with the "add `bot-fix` or comment `@nv-slang-bot fix`" prompt); `reproduced` label + Issue Type Bug
applied. Memo: [triage memo](triage-memos/triage-15014.md). Parked — wakes on a maintainer fix
request; on that event send the [Triage handoff] to slang-fixer with Approach A below.

## Root cause (triager, two layers)

1. Slang's SCCP is intra-procedural: call results are hard-coded `Any`
   (source/slang/ir-passes/slang-ir-sccp.cpp:1242) — no constant-return propagation exists, so
   `options.enabled == false` (constant on every return path of `configure`) never reaches the
   caller before inlining explodes the guarded tree (64 call sites × 512 leaves).
2. The hand-tuned `-O1` spirv-opt preset (source/slang-glslang/slang-glslang.cpp:366-390) runs
   DeadBranchElim only *before* InlineExhaustive and lacks SSARewrite, so the exploded dead tree
   is never cleaned up after inlining.

## Fixer start points (if a fix is later requested)

- Recommended (Approach A, spirv-opt preset): append LocalMultiStoreElim + DeadBranchElim + ADCE
  to the `-O1` preset — proven by `-Xspirv-opt` replay: exact `-O1` pass list = 32,768 sins;
  +ssa-rewrite+DBE+ADCE = 0; DBE+ADCE alone insufficient. <20 lines + test. Fixes output size only,
  not Slang-side compile time.
- Approach B (principled, the issue title's ask): interprocedural constant-return analysis in
  Slang IR (model: source/slang/ir-passes/slang-ir-propagate-func-properties.cpp); also fixes
  compile time; >100 lines.
- Files: source/slang-glslang/slang-glslang.cpp:366 · source/slang/ir-passes/slang-ir-sccp.cpp:1242
  · source/slang/ir-passes/slang-ir-propagate-func-properties.cpp (model for B).
- Note the reporter's framing expects B ("eliminates the guarded calls before inlining"); if a
  maintainer requests a fix, confirm A-vs-B direction with them in the handoff comment.

## Cluster context

Same author filed the thematically-adjacent #15011 (resource-selection 2^N call explosion) the same
day — part of a 15-issue batch pdeayton-nv filed in one minute (human batch, not bot self-echo).
Related per the triager: #14752 (-O1 inlines every call with no size limit), #15012/#15013
(constant-prop siblings, same batch). Approach B's aggregate lattice must respect the #12263
lesson: Constant lattice values wrap IRConstant only — never MakeStruct/MarkConstant on aggregates.
[record](15011-spirv-resource-selection-call-explosion.md).
