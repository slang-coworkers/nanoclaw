---
type: project
title: "#15002 SPIR-V E56004 for element-by-element assignment to a local texture array"
description: Chain record — local opaque-type array with element-wise stores never SSA-promoted (isPromotableVar rejects GEP-chain stores) → E56004 on Khronos targets; triaged+parked 2026-12-10, wakes on maintainer fix request
tags: [slang, spirv, ssa, opaque-types, chain-record]
---

# #15002 Local texture array element assignment → E56004 (TRIAGED + PARKED 12-10)

Issue (pdeayton-nv, self-assigned): `Texture2D<float> t[2]; t[0]=texA; t[1]=texB;`
plus constant-index reads fails with `error[E56004]: opaque type in local variable
is not supported for Khronos targets` on SPIR-V/GLSL/WGSL. HLSL/Metal compile it,
and the `= {texA, texB}` init-list form compiles everywhere.

**State 2026-12-10:** triaged and parked awaiting a maintainer fix request
(`bot-fix` label or `@nv-slang-bot fix`). Triage comment 7601359206; `reproduced`
label + Issue Type Bug applied. Reproduced on master 2c614dec6. Classification:
bug/medium/IR (SSA construction + redundancy removal)/P2; not a dup — distinct
E56004 family member (straight-line element assignment, no control flow; not
#13685/#14214/#10526). No fixer handoff per policy. Solution brief ready to forward to
slang-fixer on a fix request: [triage memo](triage-memos/triage-15002.md).

**Triager findings (IR-dump verified):**
- Root cause: `isPromotableVar` (slang-ir-ssa.cpp:497) rejects stores through GEP
  chains — partial stores are "not yet implemented" (:522-529) — so the
  opaque-array var is never SSA-promoted.
- Store→load forwarding only partially helps and can never save it: nothing
  deletes load-less stores, and checkUnsupportedInst
  (slang-ir-check-unsupported-inst.cpp:526-545) flags every `var`, live or dead
  (on GLSL both loads forward and the fully dead var still errors).

**Solution space (triager):**
- A) Promote constant-index partial stores in constructSSA via `updateElement`,
  reusing slang-ir-addr-inst-elimination.cpp:41-66 — producer-side class fix,
  ~60-120 lines. RECOMMENDED.
- B) SPIRVAsm aliasing escape (slang-ir-util.cpp:1867) + dead-store cleanup —
  insufficient alone (proven by the GLSL dump).
- C) Skip dead vars in E56004 — consumer band-aid, rejected.

**Files:** source/slang/ir-passes/slang-ir-ssa.cpp:497 ·
source/slang/ir-passes/slang-ir-addr-inst-elimination.cpp:41-66 ·
source/slang/ir-passes/slang-ir-check-unsupported-inst.cpp:526-545

**TERMINAL 2026-12-12 (Main live-verified; postmortem learning saved).** pdeayton-nv self-fixed it:
his PR **#15069** ("Split constant-index local resource array accesses before SSA promotion",
head `5d2ca0f5d`) merged at **2026-12-12T00:53:23Z**; issue #15002 closed COMPLETED at 00:53:24Z.
The parked triage chain needed no fixer. Nothing bot-actionable remains.
