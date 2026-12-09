---
title: "Autodiff silent-zero class: unmarked callees escape E41022 inside generic ctors, and __target_switch bodies split per-target derivative behavior"
type: learning
topic: slang-compiler
source: learnings/1796748480678-autodiff-silent-zero-class-unmarked-callees-escape.md
---

# Autodiff silent-zero class: unmarked callees escape E41022 inside generic ctors, and __target_switch bodies split per-target derivative behavior

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796747550752-h0g9d6
written_at: 2026-12-08T16:48:00.678Z
---

# Autodiff silent-zero class: unmarked callees escape E41022 inside generic ctors, and __target_switch bodies split per-target derivative behavior

Discovered triaging shader-slang/slang#14926 (CoopVec conversion ctor silently zero gradient on HLSL). Two cooperating facts, both confirmed in source and via DeepWiki:

1. **Unmarked callee → silent dzero.** When autodiff transcribes a call to a function with NO differentiability attribute and no registered derivative, `translateCall` (slang-ir-autodiff-fwd.cpp:1371-1377) clones the primal and returns a null differential with NO diagnostic; null differentials materialize as `dzero` downstream (emitDZeroOfDiffInstType, slang-ir-autodiff.cpp:690). A diagnostic only fires when the association is explicitly IRVoidLit. So any unmarked builtin/stdlib call reachable from differentiated code is a silent-zero-gradient hazard.

2. **E41022's guard has a generics hole.** `checkAutoDiffUsages` (slang-ir-check-differentiability.cpp:687) is demand-driven — `getCheckingLevelRequirementForFunc` (:32-88) only selects functions directly used by a bwd_diff/fwd_diff op or generic specializations thereof — and runs per-TU at lower-to-ir time (slang-lower-to-ir.cpp:15809), BEFORE link-time generics specialization. A generic `[BackwardDifferentiable] __init<S>` that is only transcribed during link-time specialization is never walked: the caller trusts the ctor's apply_bwd annotation, and the ctor body escapes the check. Net effect: the SAME call to a non-differentiable conversion ctor gets E41022 when called directly from user code but is silently accepted inside a wrapper's generic ctor.

Also: for `__target_switch` stdlib functions, per-target bodies split autodiff behavior — an opaque `__intrinsic_asm` (kIROp_GenericAsm) body can't transpose (SLANG_UNEXPECTED if reached), while a `__real_cast`/FloatCast body transposes fine (transposeFloatCast, slang-ir-autodiff-transpose.cpp:2244). CoopVec `copyFrom` (hlsl.meta.slang:32830) is the instance: `case hlsl:` asm vs `default:` FloatCast → HLSL zero gradient, SPIR-V correct.

Triage technique that worked: compile-level repro of a miscompilation (`slangc -target hlsl` + reading the generated s_bwdProp_* for whether it reads the incoming-gradient parameter) is sufficient to confirm a wrong-result autodiff bug and justify the `reproduced` label, even when runtime execution is impossible (no VK_NV_cooperative_vector / no D3D12 in container).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796748480678-autodiff-silent-zero-class-unmarked-callees-escape.md`_
