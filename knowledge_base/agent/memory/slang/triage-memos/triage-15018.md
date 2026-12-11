---
type: triage
---
# Triage: shader-slang/slang#15018 — SPIR-V debug info assigns all helper parameters the function name's location
Date: 2026-12-10 | bug | medium | P2 | IR (debug info) → SPIR-V emit

## What's broken
With `-target spirv-asm -g2 -O0`, every `DebugLocalVariable` for a function's parameters
carries the function NAME's line/col. Reproduced on master 2c614dec6: params `uv`, `bias`,
`weight` of `shadeSample` all get line 4 col 8 (the `shadeSample` identifier position);
even entry-point param `pos` gets `main`'s loc (13:8 instead of 13:27). Locals are correct.

## Repro
`slangc repro.hlsl -target spirv-asm -g2 -O0` (repro file from issue; also /workspace/agent/slang/repro-15018.hlsl)
Check: `DebugLocalVariable` records for `uv`/`bias` should be line 4 with their own cols, `weight` line 5.

## Codebase digest (root cause — two links in the chain)
- PRODUCER GAP: `slang-lower-to-ir.cpp:14228` sets `irParam->sourceLoc = paramDecl->loc` in the
  visitFuncDecl param loop (14192-14250), but NEVER calls `maybeAddDebugLocationDecoration` for the
  param → IRParams carry only `[nameHint]`, no `IRDebugLocationDecoration` (confirmed in
  `-dump-ir` LOWER-TO-IR stage dump). `maybeAddDebugLocationDecoration` (9707-9740) already
  supports IRParam (line 9733 uses `context->currentDebugScope` for IRParam). Global shader params
  DO get the call (11504) — function params were simply missed.
- CONSUMER HARDCODE: `slang-ir-insert-debug-value-store.cpp:168-174` — the params loop calls
  `emitDebugVar(paramType, funcDebugLoc->getSource()/getLine()/getCol(), ...)` for EVERY param,
  ignoring any per-param decoration. Compare the IRVar loop (229-239) which reads the var's own
  `IRDebugLocationDecoration` — that's why locals are correct.
- SPIR-V emitter (`slang-emit-spirv.cpp:4727-4739` `emitDebugVarDeclaration`) is innocent: it reads
  `debugVar->getSource()/getLine()/getCol()` construction operands. `copyNameHintAndDebugDecorations`
  (slang-ir-util.cpp:822) does copy `IRDebugLocationDecoration` onto the debugVar, but the emitter
  never reads line/col from that decoration — so fixing only lowering does nothing without the pass fix.
- Side note: `tex` (Texture2D param) gets NO DebugVar at all — params loop uses `isDebuggableType`
  (line 166), not the opaque-handle-extended `isDebugVarTypeSupported` used for locals (233).
  Separate known limitation, not this issue.
- ArgNumber: skipped params don't consume an index (paramIndex++ at 218 is after the `continue`),
  so uv/bias/weight got arg 0/1/2. Prior learning warns the SPIRV-legalize ArgNumber remap on
  void/empty-param removal is cross-cutting — don't disturb indices.

## Candidate approaches
### Approach A: lowering stamps per-param decoration + pass prefers it (RECOMMENDED)
- Where: slang-lower-to-ir.cpp:~14228 (add `maybeAddDebugLocationDecoration(subContext, irParam)`
  after `irParam->sourceLoc = ...`); slang-ir-insert-debug-value-store.cpp:168-174 (prefer
  `param->findDecoration<IRDebugLocationDecoration>()` source/line/col, fall back to funcDebugLoc).
- Behaviour delta: each param's DebugLocalVariable gets its own decl loc; synthesized params
  (this, return destination, no decl) keep the func-loc fallback.
- Tradeoffs: principled producer-side fix, mirrors the existing IRVar path; decoration then
  propagates correctly through param cloning (ir-clone.cpp:357 copies sourceLoc + decorations).
  Must verify `currentDebugScope` is the function's DebugScope at param-emit time (scope ordering)
  — the DebugVar scope operand comes from `debugFunc` explicitly, so a null decoration scope is
  harmless here, but confirm no other consumer reads it for params.
- Risk: low; ~15 changed lines + 1 test. Existing debug tests (debug-declare-reference-parameter.slang)
  match name strings, not line/col — unlikely to break; run tests/spirv/debug-*.

### Approach B: pass-only, build loc from param->sourceLoc inside the pass
- Where: slang-ir-insert-debug-value-store.cpp only.
- Tradeoffs: needs humane-loc conversion machinery (`getOrEmitDebugSource`/`_getDebugHumaneLoc`)
  that lives in lower-to-ir; duplicating it in the pass is unprincipled consumer-side patching.
- Ruled out unless A hits a blocker.

### Approach C: fix in SPIR-V emitter (read decoration instead of operands)
- Consumer-side patching at the wrong layer; also decoration is absent today (producer gap).
  Ruled out.

## Recommended path
Approach A. Two small edits + new test `tests/spirv/debug-info-param-location.slang`:
`//TEST:SIMPLE(filecheck=CHECK): -target spirv-asm -g2 -O0` on the issue repro, asserting each
param's DebugLocalVariable line/col (anchor on `%id = OpString "name"` + the OpExtInst record —
at -g2 embedded source self-matches bare CHECK words). Size ~15 lines + test; single PR.

## Acceptance criteria
- `uv`/`bias` DebugLocalVariable → line 4, their own columns; `weight` → line 5; `pos` → 13:27.
- `ctest`-equivalent: `./build/Release/bin/slang-test tests/spirv/debug` passes; no regressions
  in debug-* tests.

## Sources
- DeepWiki: confirmed insertDebugValueStore passes funcDebugLoc to every param's emitDebugVar.
- Local: -dump-ir LOWER-TO-IR stage shows params with [nameHint] only; DebugVar(…, 4, 8, …) built at lowering.
- Shared learnings: slang-backends-spirv-debug-info-emission concept page; ArgNumber remap warning;
  -g2 FileCheck self-match trap.
- No duplicate issue found (searched DebugLocalVariable/parameter location variants).
