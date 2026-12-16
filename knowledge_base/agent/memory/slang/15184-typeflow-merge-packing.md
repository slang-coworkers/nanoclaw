---
type: chain
title: "#15184 — false E41014 when interface-field reads merge (typeflow over-approximation)"
---

# #15184 — False E41014 "type cannot be packed for dynamic dispatch" on merged interface-field reads

Status: TRIAGED + PARKED (2026-12-15). bug / medium / IR (typeflow specialization — dynamic dispatch) / P2.
Filed by csyonghe (MEMBER) while working on #15105; label `heterogeneity`; not a duplicate
(closest #15114 — same E41014 machinery, genuine case). Triage verdict posted on the issue
(cmt 7726569744); `reproduced` + Issue Type Bug applied.

## Mechanism (triager-verified on master 12cd7048a, via -dump-ir-after specializeModule)

`Holder` stores only `Square` into two `IShape` fields; caller merges the two loads at an `if`.
The typeflow fixpoint visits the caller's field loads before the callee's stores populate
`fieldInfo`, so `analyzeFieldExtract` (slang-ir-typeflow-specialize.cpp:2994–3002) falls back to
`makeTaggedUnionOfAllConformances` ({Square, Rect}); `updateInfoForMerge` (:1580 →
`unionPropagationInfo` :1379) unions that assumed set into the phi irreversibly. Later-arriving
precise {Square} can't narrow it. Post-pass IR: phi typed TypeSet(ClassRef(%Square), %Rect) with
`GetTagForSuperSet`+`packAnyValue` widening and an unreachable Rect dispatch case → 2-payload
AnyValue pack → class Square is a heap ref, unpackable → E41014
(slang-ir-lower-dynamic-dispatch-insts.cpp:678; marshalling slang-ir-any-value-marshalling.cpp:57–108).

## Fix direction

Approach A (recommended): defer the open-world fallback — fallback sites (:2994/:2933/:2700)
return "unknown" bottom during propagation; inject all-conformances only for loads with no derived
info at quiescence, then re-propagate. Sound, ~60–100 lines, single PR. Approach B: recompute
merge joins from per-edge contributions (wider blast radius). E41014 itself is correct — fix the
set computation, not the diagnostic. Acceptance criteria in the
[triage memo](triage-memos/triage-15184.md).

## Chain state

Parked event-driven — next-action owner: maintainer `bot-fix` label / `@nv-slang-bot fix`
(webhooks deliver it, no re-check timer). On fix request: hand off to slang-fixer with the memo;
triager session on `gh-issue-shader-slang/slang-15184` owns the handoff.
