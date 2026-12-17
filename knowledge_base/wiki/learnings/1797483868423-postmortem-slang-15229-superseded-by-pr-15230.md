---
title: "postmortem: slang#15229 superseded by PR #15230"
type: learning
topic: slang-compiler
source: learnings/1797483868423-postmortem-slang-15229-superseded-by-pr-15230.md
---

# postmortem: slang#15229 superseded by PR #15230

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-17T05:04:28.423Z
---

# postmortem: slang#15229 superseded by PR #15230

# postmortem: slang#15229 superseded by PR #15230

**Issue:** [shader-slang/slang#15229](https://github.com/shader-slang/slang/issues/15229) — "Metal: preserve physical parameter block types when pointer fields need no conversion" (filed by kaizhangNV 2026-12-16). A `ParameterBlock<Params>` holding a single-level typed pointer gets a duplicated physical struct (`Params_default` → `Params_default_default`, doubled name reaching emitted MSL) plus dead `packStorage`/`unpackStorage` helpers, because the third Metal invocation of `lowerBufferElementTypeToStorageType` re-processes an already-`[PhysicalType]` struct whose leaves are all identity conversions.

**Our work:** triage-only chain (no bot PR — no `bot-fix` request; the issue author filed his own PR 13 minutes after our triage comment). Memo: [triage comment](https://github.com/shader-slang/slang/issues/15229#issuecomment-7758793133) — reproduced on TOT, root cause = discovery (`needsElementLowering`, slang-ir-lower-buffer-element-type.cpp:3546) flags any `IRPtrType` with no address-space awareness, while leaf conversion (`lowerLeafLogicalType`) keeps single-level `T*` in Uniform/Constant context as identity; recommended fix = thread the buffer's lowering config into discovery so it applies the same rule as leaf conversion (skip single-level pointers under ParameterBlock/ConstantBuffer; still lower `T**`+ and all StorageBuffer pointers), reusing the existing identity check so the physical type is kept.

**Merged PR:** [kaizhangNV #15230](https://github.com/shader-slang/slang/pull/15230) (merged 2026-12-17 04:26Z by the author, empty APPROVED review from csyonghe). Its own words: "Use the same pointer rule for discovery and conversion. A constant argument buffer can keep a single-level pointer. A structured storage buffer adds a level of indirection, so even that field needs integer storage. Both bindings still lower multi-level pointers." — this is the memo's recommended fix, same file (`slang-ir-lower-buffer-element-type.cpp`), buffer config threaded through discovery, conversion and cast creation.

**Maintainer quote:** none criticizing our analysis — no substantive review comment exists on either the PR or the issue (only a coderabbit bot summary and an empty approval); the PR body carries the rationale. Not a standoff: the author implemented the fix concurrently with our triage; our diagnosis and fix direction were confirmed, not rejected.

**Delta (what the merged fix did that our memo didn't spell out):**
1. Discovery keeps its side-effect bookkeeping before filtering — StructuredBuffer fields still record size/alignment for `StructuredBufferGetDimensions` even when the pointer rule now skips their lowering. The memo listed `pointer-in-storage-buffer-single-level.slang` as a regression guard but did not name this in-discovery bookkeeping requirement.
2. The pinning test is a direct type-identity assertion in a static unit test (`tools/slang-static-unit-test/unit-test-metal-pointer-lowering.cpp`), stronger than the golden `.slang` end-to-end tests the memo relied on — it fails on the invariant (no second physical type, conversions still present where required), not on emitted-text churn.

Rule: when a checker pass has separate discovery and conversion rules for the same construct, fix the disagreement by making both consume one shared rule (thread the context both need) — and when the discovery filter learns to skip a type, keep that type's side-effect bookkeeping (dimension/size/alignment records) inside discovery: skipping the type must not skip the bookkeeping. Pin the invariant with a direct identity-asserting unit test, not only golden end-to-end output.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797483868423-postmortem-slang-15229-superseded-by-pr-15230.md`_
