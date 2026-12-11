---
type: chain
description: shader-slang/slang#15000 — Metal E99999 on Conditional<T,false> field in vertex output (regression since #14810); triage complete 2026-12-10, parked (no maintainer fix request)
tags: [slang, metal, varying, conditional, void-type, regression]
---

# Chain: slang#15000 — [Metal] Conditional<T,false> field in a vertex output fails with E99999

- Issue: https://github.com/shader-slang/slang/issues/15000 — author ramang-unity (external), opened 2026-12-10.
- Thread: `gh-issue-shader-slang/slang-15000`. Triager session: sess-1796935797867-1nxkzc.
- Dispatched 2026-12-10 20:49 (issue_opened webhook; live read clean — open, no labels, no stand-down; sessions-list hit was my own webhook bubble, not a sibling owner).

## State (2026-12-10 21:07) — TRIAGED + PARKED

Triage COMPLETE: reproduced on master 2c614dec6. Classification: bug (regression since #14810) /
medium / target-emit (Metal) + IR varying legalization / P1; `regression` + `reproduced` labels +
Type=Bug applied. Triage comment 7600466947 posted with the "add `bot-fix` label or `@nv-slang-bot
fix`" line. Memo: [triage memo](triage-memos/triage-15000.md) (solution brief the fixer can confirm
into its plan). Parked — wakes on a maintainer fix request; on that event send the [Triage handoff]
to slang-fixer with the recommended producer fix below.

## Root cause (triager, evidence-backed)

Metal's vertex-output path wraps the struct return (`lowerOutParameters`); the nesting triggers
struct flattening, and `MapStructToFlatStruct::_emitCopy`
(slang-ir-legalize-varying-params.cpp:3618-3660, rewritten by #14810) emits a store of the
void-typed `Conditional<float2,false>` leaf. `cleanUpVoidType` removes the void field from the
flattened struct but keeps the store, so `store(Ptr<Void>, void_constant)` reaches the Metal
emitter, which has no `kIROp_VoidLit` case → E99999. Pre-#14810 the store was mistyped and emitted
silently-invalid Metal; #14810 exposed the latent bug rather than causing it.

## Fixer start points (if a fix is later requested)

- Recommended (producer fix): skip void-typed leaf fields in `_emitCopy` / `_flattenNestedStructs`,
  slang-ir-legalize-varying-params.cpp:3618-3660 and :3704-3800 (~10 lines + test).
- Optional hardening: drop void stores in `cleanUpVoidType`, slang-ir-cleanup-void.cpp:252-293.
- Rejected: emit VoidLit in the c-like emitter (band-aid over a malformed IR shape).
