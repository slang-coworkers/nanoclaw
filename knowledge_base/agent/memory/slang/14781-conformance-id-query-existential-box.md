---
type: chain
title: "slang#14781 — query conformance ID / payload from an existential box (feature ask, parked)"
description: Maintainer-filed feature request for __getConformanceID/__getPayloadData intrinsics; triaged P3, parked on tangent-vector follow-up, re-check 12-07
tags: [slang, feature-request, existential-box, dynamic-dispatch, parked]
---

# slang#14781 — query conformance ID stored in an existential box

**Filed:** 11-30 by tangent-vector (maintainer, self-assigned; filed on behalf of a user request, says he
"may follow up with more detail" — body possibly evolving).
**Status:** TRIAGED + PARKED on maintainer direction; no fixer chain (feature ask → operator/maintainer gate).

- Triage verdict (slang-triager, msg 12, 11-30): feature-request / low / P3 / IR (dynamic dispatch) +
  core-module intrinsics. Feasibility confirmed on master: the existential box lowers to
  `(RTTIHandle, WitnessTableIDHandle, AnyValue)` and the user's ID is carried in the witness-table-ID
  handle — gap is exposure only; no IR op returns it as plain `uint`. Precedent: `__getRegisterIndex`.
  No dupes (#14698 / #11266 checked, not dupes).
- Solution space: **A** (recommended) intrinsic lowering to
  `GetSequentialID(extractExistentialWitnessTable(box))`, no new IR op — one uncertainty: whether
  `GetSequentialID` accepts a handle operand at front-end emission; **B** dedicated IR op
  `getSequentialIDFromBox` modeled on `GetSequentialIDFromTag`; **C** `__getPayloadData<X>` via existing
  `ExtractExistentialValue`+`unpackAnyValue` (nearly free but unchecked-reinterpret semantics, needs
  checker decision, gated on maintainer confirmation).
- Anchor files: core.meta.slang:3497 (`createDynamicObject` — intrinsics live here),
  slang-ir-lower-dynamic-dispatch-insts.cpp:2032-2197, slang-session.cpp:940 (existing host-side ID query).
  Full triage memo: [raw/triage-14781.md](raw/triage-14781.md).
- On-GitHub state: Issue Type set to Feature (was blank — triager judgment call, flagged);
  triage outcome posted (comment 7290619707) with next-action naming tangent-vector. Resumable
  artifact = that comment. One-shot re-check task fires 2026-12-07 (triager scope).
- Routing history: dispatched 11-30 20:11 on canonical thread `gh-issue-shader-slang/slang-14781`
  (R6: self-assignment is not a stand-down). My `sess-1796069401345-rtle0f` is the webhook bubble,
  not an owner. Resume on: tangent-vector follow-up comment (webhook), re-check 12-07, or
  operator/maintainer go for a fixer chain (approach A first, fallback B; C needs its own decision).
