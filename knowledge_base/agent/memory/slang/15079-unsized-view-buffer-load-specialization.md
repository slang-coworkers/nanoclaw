---
type: chain-record
title: "#15079 — Sized-to-unsized buffer views inhibit struct-load specialization at -O0"
description: Triaged + parked 12-12; buffer-load-arg specialization walk lacks a SizedBufferToUnsizedBuffer case
tags: [slang, issue, triaged, parked, ir, specialization]
---

# #15079 — Sized-to-unsized buffer views inhibit struct-load specialization at -O0

**State:** TRIAGED + PARKED (2026-12-12). Chain: webhook → triage dispatch (my session
`sess-1797034919859-07v41x` on canonical thread `gh-issue-shader-slang/slang-15079`) →
slang-triager; triage complete, posted, parked event-driven — wakes on a maintainer fix
request (`bot-fix` label or `@nv-slang-bot fix`); live triager session owns the handoff.

- **Issue:** https://github.com/shader-slang/slang/issues/15079 — author pdeayton-nv.
  `reproduced` label applied; Issue Type left unset (enhancement-leaning, #15010 precedent).
- **Triage comment:** 7640080921 (ends with the bot-fix ask).
- **Classification:** enhancement (missed specialization; output functionally correct) /
  low / P3 / IR (specialization passes). Not a regression; no dupes.
- **Repro:** confirmed on rebuilt master `2fe4b3bdc` — unsized view → whole-struct
  `OpLoad` + `OpCopyLogical` + local temp at -O0; sized control → loads deferred into
  callee (`readFields(%i)`), matching the report. Default -O1 masks the repro via
  inlining (0 OpCopyLogical); triager hypothesis: gap likely persists at any -O for
  non-inlinable callees (noinline/large/recursive).
- **Root cause (triager finding):** `doesParamWantSpecialization`
  (slang-ir-specialize-buffer-load-arg.cpp:59-119) traces the arg's access chain but has
  no case for `SizedBufferToUnsizedBuffer` (conversion inst from the unsized-view ctor,
  hlsl.meta.slang:6701-6705) — walk stops, root check (:128-136) rejects. The generic
  specialization framework ALREADY handles the conversion
  (slang-ir-specialize-function-call.cpp:100, :1043-1066 view reconstruction); only the
  condition pass is missing the case.
- **Recommended fix (Approach A):** add the missing else-if arm to the walk at
  slang-ir-specialize-buffer-load-arg.cpp:91-119 — ~3-6 lines, single file + -O0 SPIR-V
  regression test. Framework reconstructs the view in the callee; memory-safety unchanged
  (view creation is not a load). Rejected: B, changing specializeResourceParameters
  handling (touches the working sized path). "Rely on inlining" ruled out — not guaranteed
  for noinline/large/recursive callees and -O0 users get nothing.
- **Related:** #15076 (same unsized-view conversion ctor, generic-inference side) and
  #15078 (same unsized types, subscript side) — same `__UnsizedStructuredBuffer` family,
  distinct root causes. Same session-day author pdeayton-nv.

**Resume rule:** only on `github.fix_requested` for this issue — forward the solution brief
([triage memo](triage-memos/triage-15079.md)) to slang-fixer via the live triager session;
no polling, no re-check task.
