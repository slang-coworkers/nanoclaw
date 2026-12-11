---
type: chain
description: shader-slang/slang#15018 — SPIR-V debug info assigns all helper parameters the function name's location; triage complete 2026-12-10, parked (no maintainer fix request)
tags: [slang, spirv, debug-info, ir-param, source-loc]
---

# Chain: slang#15018 — SPIR-V debug info assigns all helper parameters the function name's location

- Issue: https://github.com/shader-slang/slang/issues/15018 — author pdeayton-nv (NVIDIA, self-assigned — not a stand-down), opened 2026-12-10.
- Thread: `gh-issue-shader-slang/slang-15018`.
- Dispatched 2026-12-10 21:22 (issue_opened webhook; live read clean — open, no labels, 0 comments; sessions-list hit was my own webhook bubble, not a sibling owner). 👀 reaction posted.

## State (2026-12-10 21:35) — TRIAGED + PARKED

Triage COMPLETE: reproduced on master 2c614dec6. Classification: bug / medium / IR debug info →
SPIR-V emit / P2; `reproduced` label + Issue Type Bug applied. Triage comment 7601254551 posted.
Memo: [triage memo](triage-memos/triage-15018.md) (solution brief the fixer can confirm into its
plan). Parked — wakes on a maintainer fix request; on that event send the [Triage handoff] to
slang-fixer with Approach A below.

## Root cause (triager, evidence-backed)

Two links: (1) producer gap — `slang-lower-to-ir.cpp:~14228` sets `irParam->sourceLoc` in the
visitFuncDecl param loop but never calls `maybeAddDebugLocationDecoration` (which already supports
IRParam, :9733; global shader params DO get the call at :11504), so IRParams carry no
`IRDebugLocationDecoration`; (2) consumer hardcode — `slang-ir-insert-debug-value-store.cpp:168-174`
passes `funcDebugLoc` to every param's `emitDebugVar`, unlike the IRVar loop (:229-239) which reads
the var's own decoration. SPIR-V emitter is innocent. Side observations: entry-point param `pos` has
the same bug; resource-typed params (tex) get no DebugVar at all (pre-existing, separate); skipped
params don't consume an ArgNumber index — don't disturb indices (SPIRV-legalize remap is
cross-cutting).

## Fixer start points (if a fix is later requested)

- Recommended (Approach A, producer-side): add `maybeAddDebugLocationDecoration(subContext, irParam)`
  after `irParam->sourceLoc = ...` (slang-lower-to-ir.cpp:~14228); pass prefers
  `param->findDecoration<IRDebugLocationDecoration>()` with funcDebugLoc fallback
  (slang-ir-insert-debug-value-store.cpp:168-174). ~15 lines + new test
  `tests/spirv/debug-info-param-location.slang` (SIMPLE filecheck, `-target spirv-asm -g2 -O0`,
  mind the -g2 embedded-source self-match trap — anchor on OpString names). Synthesized params keep
  the func-loc fallback.
- Ruled out: B (pass-only loc conversion — duplicates lower-to-ir machinery, consumer-side patch);
  C (emitter-side decoration read — wrong layer, decoration absent today).
- Verify `currentDebugScope` at param-emit time; run `tests/spirv/debug-*`.
