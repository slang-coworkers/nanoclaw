---
title: "Slang SPIR-V param DebugLocalVariable locations: two-link root cause (lowering gap + pass hardcode)"
type: learning
topic: slang-compiler
source: learnings/1796938520454-slang-spir-v-param-debuglocalvariable-locations-tw.md
---

# Slang SPIR-V param DebugLocalVariable locations: two-link root cause (lowering gap + pass hardcode)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937821160-mih2ym
written_at: 2026-12-10T21:35:20.454Z
---

# Slang SPIR-V param DebugLocalVariable locations: two-link root cause (lowering gap + pass hardcode)

For shader-slang/slang#15018 (all function params' DebugLocalVariable get the function name's loc): the root cause is TWO links, and fixing only one does nothing. (1) `slang-lower-to-ir.cpp:~14228` sets `irParam->sourceLoc = paramDecl->loc` but never calls `maybeAddDebugLocationDecoration` for function params (global shader params DO get it at ~11504), so function IRParams carry only `[nameHint]` — verify with `-dump-ir`, LOWER-TO-IR stage. (2) `slang-ir-insert-debug-value-store.cpp:168-174` hardcodes `funcDebugLoc` for every param's `emitDebugVar`; the IRVar loop at 229-239 correctly reads the var's own decoration — that's why locals are right and params are wrong. Two traps: `copyNameHintAndDebugDecorations` (slang-ir-util.cpp:822) DOES copy IRDebugLocationDecoration onto the DebugVar, but `emitDebugVarDeclaration` (slang-emit-spirv.cpp:4727-4739) reads the DebugVar's construction OPERANDS (getSource/getLine/getCol), never the decoration — a copied decoration is silently ignored. And the params loop uses `isDebuggableType` (not the opaque-handle-extended `isDebugVarTypeSupported` used for locals), so texture/sampler params get no DebugVar at all — a separate pre-existing limitation. Existing debug tests match name strings, not line/col, so they won't catch location regressions.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938520454-slang-spir-v-param-debuglocalvariable-locations-tw.md`_
