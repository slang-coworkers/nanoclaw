---
type: triage
title: "Triage: shader-slang/slang#15360 — Descriptor heap offset & stride"
description: "Feature request: per-declaration/per-access heap offsets & strides (GL_EXT_descriptor_heap parity) + descriptor-size constants"
tags: [triage, descriptor-heap, spirv, spvDescriptorHeapEXT, feature-request]
---

# Triage: shader-slang/slang#15360 — Descriptor heap offset & stride.
Date: 2026-12-20 | feature-request | low | P3 | language-core + target-emit (SPIR-V) | Duplicate: no (related #13099, #14732)

## What's being requested
GL_EXT_descriptor_heap / GL_EXT_structured_descriptor_heap parity: multiple heap "views" per shader,
each with a compile-time base offset (`heap_offset`) and byte stride (`descriptor_stride`), e.g.
`layout(descriptor_heap, descriptor_stride = 32, heap_offset = 0x32) resourceheap TextureHeap_3 { texture2D texture; }`.
Reporter also asks for (a) a `Handle(index, offset, stride)`-style byte-offset addressing overload and
(b) user-visible descriptor-size constants (`OpConstantSizeOfEXT(ResourceType)` / `OpConstantSizeOfEXT(OpTypeSampler)`).
Motivation: GLSL shaders with multiple heap layouts cannot be ported to Slang.

## Mechanism of the gap (verified by code inspection, no repro needed — feature gap)
Slang's SPV_EXT_descriptor_heap model is ONE implicit heap per target, element-indexed:
- `ResourceDescriptorHeap[i]` / `SamplerDescriptorHeap[j]` are ambient builtins (`hlsl.meta.slang:29605-29624`);
  `i` is a **descriptor index**, never a byte offset.
- Stride is a **single target-wide option**: `-spirv-resource-heap-stride` / `-spirv-sampler-heap-stride`
  (`slang-options.cpp:1000-1022`; enums `slang.h:1165-1166`, unified `:1295`), default `OpConstantSizeOfEXT(elemType)`
  (`slang-emit-spirv.cpp:7617-7627`), applied via `ArrayStride(EXT)` decoration on the heap runtime array (`:7685-7732`).
- Byte scaling is implicit in `OpUntypedAccessChainKHR` against that stride-decorated array
  (`emitDescriptorHeapLoad`, `slang-emit-spirv.cpp:7817-7862`); no explicit offset+index*stride arithmetic exists in IR.
- **No user offset surface at all** (`heap_offset`/`HeapOffset`: zero source hits); GLSL emit has no heap-specific code;
  `DescriptorHandle`'s `uint2 .y` is unused on the SPIR-V heap path (DeepWiki confirmed; repurposing = handle-contract change).
→ Two heap layouts with *different strides* in one shader are unrepresentable today; a different base offset that is a
  multiple of the global stride can be emulated by folding it into the index (`heap[base + i]`), but the reporter's
  stride-32-vs-default case cannot.

## Candidate approaches
### Approach A: byte-offset heap addressing intrinsic (fits Slang's single-heap model; reporter's direction)
- Where: new meta-decl in `hlsl.meta.slang` (~29859, next to `__spirvLoadDescriptorFromHeap`), new IR op in
  `slang-ir-insts.lua` (~1323, `SPIRVLoadDescriptorFromHeap` family) with a byte-offset operand; emit case in
  `slang-emit-spirv.cpp` (~7817): compute `offset + index*stride` in IR and index the heap with the byte offset
  (access-chain on the untyped heap base) instead of the stride-decorated array.
- Behaviour delta: `ResourceDescriptorHeap.GetAtByteOffset<T>(u)` or a `DescriptorHandle<T>(index, byteOffset, stride)`
  construction overload lets one shader address any layout in the heap; gated on `spvDescriptorHeapEXT`
  (diagnose on other targets).
- Tradeoffs: keeps the implicit-heap philosophy (host owns layout, shader computes offsets — mirrors the reporter's
  proposal); moderate surface; public-API naming needs maintainer sign-off; HLSL SM6.6/CUDA/Metal get no analogue
  (capability-gate + diagnostic). Exact SPIR-V shape (byte-offset access chain vs per-access stride decoration) is a
  hypothesis to settle with a spirv-val'd prototype at fix time.
- Risk: interaction with `SPIRVUnifiedDescriptorHeapStride` and sampler/resource heap split needs one test each.
### Approach B: GLSL-parity `resourceheap` block declarations (per-declaration views)
- Where: new attribute/magic-type for heap views (ride `[[vk::...]]` attribute → IR-decoration → emitter pipeline used by
  `[[vk::binding]]`), parser + layout + IR decoration + emit of per-view base offsets.
- Behaviour delta: literal portability for GLSL `resourceheap` blocks; each declaration is its own view.
- Tradeoffs: introduces per-declaration heap placement Slang never modeled; largest surface; needs a design proposal on
  the issue before any PR (repo rule); overlaps conceptually with the single-heap model.
- Risk: scope creep; better decided after A-vs-B direction from maintainers.
### Approach C: expose descriptor-size constants (small, independently useful, sub-feature of A/B)
- Where: `__intrinsic_op` decl in `hlsl.meta.slang` → new IR op (or fold-to-constant) → `OpConstantSizeOfEXT` emit case
  in `slang-emit-spirv.cpp`; capability-gated on `spvDescriptorHeapEXT`.
- Behaviour delta: user code can compute `offset + index*SizeOfDescriptor<T>` today once A lands; without A it only
  documents layout arithmetic.
- Tradeoffs: ~small; safe; the reporter explicitly asked for it; a natural first PR in a stack.
- Risk: near none; sampler vs resource distinction must mirror the two heap strides.

## Recommended path
Mechanism: gap is structural — stride is per-target-global and indexing is element-based (verified by code inspection:
`slang-emit-spirv.cpp:7617-7732, 7817-7862`; `slang-options.cpp:1000-1022`; DeepWiki cross-check agreed).
Recommend **A (byte-offset addressing API) with C (size constants) as its first stack step**; B only if maintainers want
literal GLSL block parity — it needs a short design proposal first. This is a parked feature request: decision owner is
the Slang maintainers (API shape: intrinsic/builtin spelling, gating, whether B is wanted at all).
If a fix is later requested: stack of 2 PRs (C ≈ small; A ≈ 100-200 lines meta+IR+emit+tests), each <200 lines.

## Addendum 2 (2026-12-21, maintainer engaged)
jhelferty-nv replied on-thread (comment 7928940442): confirms the triaged mechanism verbatim (single compile-wide
stride; no per-part strides; no offsets that aren't stride multiples), maps GLSL→Slang (resourceheap member →
`Texture2D.Handle` field, heap_offset → host-written handle value, descriptor_stride → `-spirv-resource-heap-stride`;
refs SP#015, cc @jkwak-work), and signals near-term docs ("could document the GLSL-to-Slang path better"). Bot
delta comment 7928972197 posted: docs-gap pointers + open question to maintainers — keep this issue as the
feature tracker with docs tracked separately, or docs-as-resolution. If "docs first": follow-up is a docs chain,
not fixer/code — route accordingly. Chain still parked; `i15360-recheck` armed unchanged.

## Addendum (2026-12-20, post-park)
Author refined the ask (comment 7894098497): `RWStructuredBuffer<float, offset, stride>` with optional
compile-time constant generic args — the *type-system spelling* of the per-declaration view (call it B′). It rides
existing machinery: value generics with defaults (`vector<T = float, let N : int = 4>`, core.meta.slang:2496) and the
direct precedent `RWStructuredBuffer<T, L : IBufferDataLayout = DefaultDataLayout>` (hlsl.meta.slang:8000); defaults
solved in slang-check-constraint.cpp:939. All three spellings (A explicit byte-offset API / B′ type-level views /
B layout attributes) share the same heap-access lowering; maintainer decision narrows to spelling + B′ design points
(binding story for heap-resident globals, `.Handle` semantics, non-global use sites). Bot reply on-thread:
comment 7894112472. Still parked; re-check `i15360-recheck` armed. (The triager's workspace memo is the
authoritative, live-updated copy; this mirror carries the addendum for continuity.)

## Sources
- Local digests (2 subagents, 2026-12-20): emit/stride/CLI pointers above; `ResourceDescriptorHeap` builtin surface;
  no `resourceheap` spelling in Slang; GLSL keyword is glslang-side (`external/glslang/.../glslang.y`).
- DeepWiki Q1 (lowering under spvDescriptorHeapEXT): index stays descriptor index; stride via ArrayStride(EXT);
  "no per-declaration heap base offset or stride" — confirmed. Q2 (new intrinsic pipeline + uint2 .y): route via
  `__intrinsic_op` → `slang-ir-insts.lua` → emit switch; `.y` unused on heap path.
- Shared wiki: /workspace/shared/wiki/concepts/slang-backends-spirv-descriptor-handles-and-heap.md (heap stride flags,
  AS 8-byte min stride #11231/#11494, unified-stride semantics, heap ABI caveats).
- Related issues: #13099 (legacy bindless set/binding config — distinct), #14732 (ParameterBlock offset/reserved —
  adjacent), #14541/#13022/#15115 (open heap correctness bugs — unrelated but same subsystem).
