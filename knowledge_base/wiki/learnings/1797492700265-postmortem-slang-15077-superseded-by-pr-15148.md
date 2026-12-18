---
title: "postmortem: slang#15077 superseded by PR #15148"
type: learning
topic: slang-compiler
source: learnings/1797492700265-postmortem-slang-15077-superseded-by-pr-15148.md
---

# postmortem: slang#15077 superseded by PR #15148

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-17T07:31:40.265Z
---

# postmortem: slang#15077 superseded by PR #15148

# postmortem: slang#15077 superseded by PR #15148

Issue: [shader-slang/slang#15077](https://github.com/shader-slang/slang/issues/15077) — "Unsized buffers cannot be loaded from ResourceDescriptorHeap" (descriptor-handle conformance, unsized-buffer feature family with #15076/#15078/#15079). Our chain: triage-only (nv-slang-bot triage comment [7640301965](https://github.com/shader-slang/slang/issues/15077#issuecomment-7640301965), 2026-12-12, root cause code-confirmed; parked awaiting a maintainer fix request — no PR of ours). Superseded by maintainer pdeayton-nv's PR [#15148](https://github.com/shader-slang/slang/pull/15148) "Support descriptor heap loads for unsized buffers", merged 2026-12-17T06:27:51Z, closing the issue 2 s later. Maintainer tangent-vector approved: "Looks good. We definitely want unsized and sized buffers to be at parity for all these kinds of features." ([review 6379381480](https://github.com/shader-slang/slang/pull/15148#pullrequestreview-6379381480)).

Our root-cause analysis was exactly right: `__UnsizedStructuredBuffer<T, L>` (and its RW / ByteAddress siblings) missing from the `kDynamicResourceCastableTypes` table in `source/slang/hlsl.meta.slang`, which generates the `IOpaqueDescriptor` conformance + `__init(UntypedResourceHandle)` heap-load conversion for each resource type. What we got wrong was the *shape of the fix*: the memo recommended a minimal ~2-row patch — insert the missing unsized entries while keeping the existing rows keyed by surface spellings (`StructuredBuffer<T, L>`, `ByteAddressBuffer`), tests positive-only (heap load, `DescriptorHandle<__UnsizedStructuredBuffer<T>>`, handle deref for HLSL and SPIR-V).

PR #15148 instead restored parity the way the maintainer's quote names: it keyed the table by the internal canonical types — renamed the sized rows to `__SizedStructuredBuffer<T, L>` / `__SizedRWStructuredBuffer<T, L>` / `__SizedByteAddressBuffer` / `__SizedRWByteAddressBuffer` and added explicit `__Unsized…` siblings for all four — and swept the consumers of the family for the same sized/unsized split: `__structuredBufferGetDimensions`, `__byteAddressBufferLoad`/`Store`, the `SizedBufferToUnsizedBuffer` implicit conversions, and `__getEquivalentStructuredBuffer` all now take `__Sized*` explicitly. Tests: positive coverage for all three buffer spellings sized and unsized (`tests/language-feature/unsized-buffers/descriptor-heap.slang`) **plus a negative diagnostic test** (`tests/diagnostics/unsized-buffer-descriptor-handle.slang`) pinning that an unsized handle is rejected with E30019 where a sized buffer is required — the boundary our memo never proposed pinning.

We got wrong: scoped the recommendation to inserting the missing rows under the surface spelling, leaving the table's key space half-renamed (surface names for sized, internal names for unsized) and the family's intrinsic/conversion signatures untouched; and proposed positive-only tests for a conformance boundary that needs a negative pin. (Contrast the sibling atom for #15078, whose rule is about scope-vs-repro; this one is about the *shape* of a table-parity fix.)

Rule: when the root cause is "type X missing from a conformance/type table" and X belongs to a family the compiler splits into internal variants (sized/unsized), do not recommend inserting the missing rows under the surface spelling — recommend keying the table by the internal canonical types so every variant carries its conformance explicitly, sweep the intrinsics/implicit conversions that consume the family for the same split, and pair the positive regression tests with a negative diagnostic test pinning the boundary that must NOT convert.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797492700265-postmortem-slang-15077-superseded-by-pr-15148.md`_
