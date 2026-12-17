---
type: chain-record
title: "#15196 generic half conversion — feature request, triaged + parked"
---

# shader-slang/slang #15196 — Generic half conversion

- **Filed:** 2026-12-15 by external reporter `julcst`. Feature request, low/P3, component: core module (`core.meta.slang`).
- **Ask:** `[Differentiable] __init<T : IFloat>(T value)` on `half`; workaround `half(x.toFloat())` is clunky and double-rounds for T=double.
- **Triage verdict (triager, verified on rebuilt master 6c60eb6a2):** `half(x)` doesn't bind inside `T : IFloat` at all (E30019/E33070) — half's ctor set (`core.meta.slang:1252-1286`) has only concrete overloads and generic T can't implicitly coerce to a concrete scalar. Workaround double-rounds for T=double (two OpFConvert in SPIR-V). Recommended Approach A: fp8/bf16-style generic ctor `[OverloadRank(-10)] [Differentiable] __generic<U : IFloat> __intrinsic_op(kIROp_FloatCast) __init(U value)` on half/float/double — precedent at `core.meta.slang:1793-1828`; autodiff handles FloatCast generically. Checker-side fix (B) rejected — producer of the gap is the prelude.
- **Reporter workaround (assessed 12-15, comment 7740455565):** `floatCast<half, T>` with `T : __BuiltinFloatingPointType` is real and IR-optimal (one OpFConvert incl. double→half) but doesn't close the ask — the bound is the internal sealed marker, unusable from `T : IFloat` code and for user-defined float types (E38029). Verdict + recommended approach unchanged; workaround reinforces the fix shape. **New maintainer-decision point:** the generic ctor's bound — `IFloat` (the ask) vs `IFloatingPointCoopElement` (matches floatCast/fp8 precedent; decides user-defined IFloat story).
- **Maintainer engagement (12-16):** jhelferty-nv ("Jay says there's already an internal (hidden) version") + jkwak-work (quoted `__realCast`). Triager verified on master 13d5e96f9: the hidden machinery is `__realCast` (core.meta.slang:1162-1169) — real→real overload (`kIROp_FloatCast`, `__BuiltinRealType` bounds) covers the ask; `IFloat.scale` itself runs on it (:1395), reinforcing Approach A. Bot posted an on-thread decision ask (comment 7781147633) with three options: (a) generic ctor `half(x)`, (b) promote/document `floatCast`, (c) keep `__realCast` internal — plus a PR offer on `bot-fix`/`@nv-slang-bot fix`.
- **State:** TRIAGED + PARKED 12-15, decision window OPEN 12-16 — awaiting maintainer public-surface decision. Next-action owner: maintainer (`bot-fix` label or `@nv-slang-bot fix`). Resumable artifacts: triage comment 7730398606, workaround delta 7740455565, decision ask 7781147633. Re-check: one-shot gated task `recheck-15196-generic-ha-303f` fires 2026-12-29 10:00Z (gate baseline = 7781147633).
- **Routing:** external reporter feature ask — no fixer chain without operator/maintainer direction.
- [Triage memo](triage-memos/triage-15196.md)
