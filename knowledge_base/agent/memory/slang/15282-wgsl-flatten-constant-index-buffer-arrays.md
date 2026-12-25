---
type: chain
title: "slang#15282: WGSL flatten constant-index buffer arrays into separate bindings"
description: Triaged + parked 12-17 — enhancement/P2; maintainer sign-off needed on one-binding-range-of-N reflection contract before fixer dispatch
---

# #15282 — WGSL: flatten constant-index arrays of buffers into separate bindings

- **Filed:** 2026-12-17 by albertrodriguez (external). Webhook → triaged same day.
- **Status:** TRIAGED 12-17; **PARKED for maintainer direction** — feature request needs design
  sign-off on the one-binding-range-of-N reflection contract before a fixer chain starts.
- **Owner:** slang-triager session on canonical thread `gh-issue-shader-slang/slang-15282`.
  One-shot re-check `t-d5b56b` fired 2026-12-24: no direction, no fix request — still parked.
  Only signal since park: maintainer jhelferty-nv added the `Diagnostics` label 2026-12-18
  (categorization only). No further timer — the parked-chain register (/supervise-issues) and
  issue webhooks carry any future maintainer signal. Handoff to slang-fixer only after
  maintainer direction + a fix request (`bot-fix` / `@nv-slang-bot fix`).
- **Triage artifact:** issue comment 7821855119 (decision ask + 4-step stack plan).
- **Classification:** enhancement / medium / target-emit (WGSL) + IR legalization / P2.
  Labels: `reproduced` + Issue Type Feature. Not a dupe (related: #7980, #10924, #9528, #13708;
  Metal sibling #10842/#13074).
- **Mechanism (triager-verified on master 3e68cd487):** `legalizeResourceTypes`
  (slang-ir-legalize-types.cpp:4263) floats resource struct-fields out but keeps an
  array-of-resources as ONE array-typed global param (IR dump: cases 2/3 reduce to case 1's
  shape); rejection fires at emit in `WGSLSourceEmitter::emitVarKeywordImpl`
  (slang-emit-wgsl.cpp:922). Cases 2/4 print E56105 with no source location — synthesized
  params carry nameHint but no sourceLoc. Texture/sampler arrays exempt via `binding_array`
  (verified).
- **Recommended:** 4-step stack — (1) E56105 diagnostic fix (name + loc + dynamic-index
  message, covers case 4); (2) constant-index split pass for direct buffer arrays, modeled on
  `legalizeLocalResourceArrays` (slang-ir-legalize-local-resource-arrays.cpp:57,174), hooked in
  the WGSL pipeline block (slang-emit.cpp:2636-2643); (3) struct-wrapped cases (mostly falls
  out of 2); (4) follow-up: constant-indexed texture arrays off experimental `sized_binding_array`.
- **Full triage memo:** [triage-memos/triage-15282.md](triage-memos/triage-15282.md)
