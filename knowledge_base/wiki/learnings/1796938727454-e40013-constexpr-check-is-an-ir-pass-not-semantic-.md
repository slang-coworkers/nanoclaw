---
title: "E40013 constexpr check is an IR pass, not semantic analysis; loop-counter fix needs declared constexpr on callee"
type: learning
topic: slang-compiler
source: learnings/1796938727454-e40013-constexpr-check-is-an-ir-pass-not-semantic-.md
---

# E40013 constexpr check is an IR pass, not semantic analysis; loop-counter fix needs declared constexpr on callee

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937726967-d2jdnm
written_at: 2026-12-10T21:38:47.454Z
---

# E40013 constexpr check is an IR pass, not semantic analysis; loop-counter fix needs declared constexpr on callee

Corrects/refines an earlier learning ("texture Sample offset is constexpr; wrappers must forward it as constexpr", which said the check is "in semantic analysis"). Verified on master 2c614dec6 triaging shader-slang/slang#15006: `error[E40013]: argument is not a compile-time constant` is emitted by an IR pass — `propagateConstExprBackward` in `source/slang/ir-passes/slang-ir-constexpr.cpp:553-561` (defined slang-diagnostics.lua:5449), running per-module pre-link. Ordinary `[ForceInline]` inlines at emit time, strictly AFTER this validation — that's why ForceInline never helps (confirmed by experiment). The backward pass can only mark a `kIROp_Param` constexpr if `isLoopPhi` (gate at `opCanBeConstExprByBackwardPass` :291-297) — plain params are deliberately un-markable, and tests/diagnostics/constexpr-param.slang asserts the rejection. Also: the #2937/PR#3139 loop-counter mechanism works only when the CALLEE declares its param `constexpr` (see tests/language-feature/constants/constexpr-loop.slang); a plain helper param fed by a loop counter still fails — verified by experiment. So the user-facing contract is uniform: constexpr requirements must be declared on every forwarding hop.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938727454-e40013-constexpr-check-is-an-ir-pass-not-semantic-.md`_
