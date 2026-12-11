---
type: chain
title: "slang#15016 — SPIR-V debug info uses incorrect offsets for constant-buffer members"
description: pdeayton-nv 12-10; triaged bug/medium/target-emit (SPIR-V debug info)/P2, reproduced on master 2c614dec6; PARKED awaiting maintainer fix request; recommended fix = reuse Natural-vs-Std140 layout-rule selection in emitDebugTypeImpl
tags: [slang, spirv, debug-info, cbuffer, layout, parked-chain]
---

# slang#15016 — SPIR-V `DebugTypeMember` offsets disagree with cbuffer layout

**The bug (triager-reproduced on master `2c614dec6`).** With `-g2`, `DebugTypeMember` offsets for
cbuffer members use packed Natural layout (raw member-size summation) instead of the buffer's real
Std140 layout: debug offsets 0/4/12/60/64 bytes vs `Offset` decorations 0/8/16/80/96. Codegen and
runtime layout are correct — only the debug info is wrong. Long-standing since NSDI PR #3644, not a
regression. Filed by pdeayton-nv 12-10; `reproduced` label + Bug type set by the triager.

**Recommended fix (approach A of 3 in the memo).** Reuse
`tryGetPreferredSizeAndAlignmentLayoutRuleName` (slang-emit-spirv.cpp:1968) in `emitDebugTypeImpl`
(:11322-11444) + forward-ref (:11643), mirroring how `emitLayoutDecorations` (:7193) picks the
layout rule — ~15-25 lines + a filecheck test. Alternatives rejected: B (derive rule from buffer
decorations — duplicates rule-selection logic), C (#10964 producer-side primary-layout marker —
overkill now).

**Chain state 12-10: PARKED awaiting maintainer fix request** (`bot-fix` label or
`@nv-slang-bot fix`). Triage 5-bullet posted on the issue (comment 7601395372); no fixer handoff
per workflow. On `fix_requested`, this chain's triager session (canonical thread
`gh-issue-shader-slang/slang-15016`) hands off to slang-fixer. Full memo:
[triage-memos/triage-15016.md](triage-memos/triage-15016.md).
