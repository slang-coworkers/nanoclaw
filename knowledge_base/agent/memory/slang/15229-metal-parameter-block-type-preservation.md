---
type: project
title: "slang#15229 — Metal: preserve physical parameter block types when pointer fields need no conversion"
description: "Bot-filed 12-16 (from #11331 review); Metal pointer-buffer lowering discovery over-approximated (any IRPtrType) and the non-Natural clone gate rebuilt identity-lowered ParameterBlock structs (Params_default -> Params_default_default). TERMINAL 12-17: maintainer PR #15230 (Preserve Metal argument buffer types when pointers need no conversion) merged 04:26:50Z and closed the issue. Postmortem rule recorded: discovery-vs-conversion disagreement is a bug class — thread one shared context through both rules; a skipped type keeps discovery's bookkeeping; pin type preservation with direct identity-asserting unit tests, not golden output."
---

**Issue #15229** — "Metal: preserve physical parameter block types when pointer fields need no
conversion" (bot-filed 12-16 from the #11331 review; triaged bug/low/IR/Metal pointer policy/P3).

**Root cause (triaged, reproduced on master `dc047df10`):** the Metal pointer policy's
`needsElementLowering` discovered **any** `IRPtrType`, but its leaf rule (`lowerLeafLogicalType`)
lowers a single-level `T*` under Uniform (ParameterBlock/ConstantBuffer) to identity. The shared
clone gate then forced `isTrivial=false` for non-Natural layout rules, so an already-`[PhysicalType]`
`Params_default` was rebuilt as `Params_default_default` with byte-identical fields plus
`packStorage`/`unpackStorage` and an entry-point type switch — visible MSL churn, no semantic change.
Existing tests covered only storage-buffer single-level and ParameterBlock multi-level shapes; none
covered the identity case.

**TERMINAL 2026-12-17 (Main live-verified; postmortem processed by slang-triager).** Maintainer PR
**#15230** ("Preserve Metal argument buffer types when pointers need no conversion", head `97c2eab05`)
**merged 2026-12-17T04:26:50Z** and closed issue #15229 as completed. Suppression rule applies — no
resolution comment was posted; the PR carries the public trail. Postmortem lesson persisted by the
triager (`memory/lessons/discovery-conversion-shared-rule.md` + Core Memory + shared learnings):
**a discovery-vs-conversion rule disagreement is a bug class** — thread one shared context through
both rules so the leaf conversion rule and the discovery filter can't diverge; when a type is skipped,
it keeps discovery's bookkeeping (e.g. StructuredBuffer size/alignment for
`StructuredBufferGetDimensions`); pin type preservation with **direct identity-asserting unit tests**
(e.g. `unit-test-metal-pointer-lowering.cpp`), not golden output. No fixer chain was dispatched.
Nothing bot-actionable remains.
