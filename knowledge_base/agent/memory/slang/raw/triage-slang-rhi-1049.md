---
type: triage
title: "Triage: slang-rhi#1049 — WGPU ParameterBlock after register-space gap bound to wrong bind group"
---

# Triage: shader-slang/slang-rhi#1049 — WebGPU: a ParameterBlock declared after a register-space gap is bound to the wrong bind group
Date: 2026-12-18 | Category: bug | Severity: medium | Priority: P2 | Component: slang-rhi / wgpu backend (shader-object binding) | Duplicate: no (ancestor: closed #721 → slang#10959; #1043 fixed the non-block arm)

## What's broken
On WebGPU, slang-rhi places a ParameterBlock's bind groups at the next free group counter
(`m_bindGroupLayoutEntries.size()` in layout, `m_entries.size()` in bind), but Slang reflects the
block at its own register space (lowest free from the global used-space pool), which can be lower
when explicit `register(..., spaceN)` declarations leave gaps. Shader reads group X, pipeline
layout has the block at group Y → Dawn pipeline-creation error (with #1043) or wrong data (main).

## Repro
Issue repro (verified, top-of-tree slangc v2026.24.2-49-gb657bfa72, rebuilt fresh):
  struct X { RWStructuredBuffer<uint> b; }
  RWStructuredBuffer<uint> a : register(u0, space1);
  ParameterBlock<X> pb;  [+ computeMain writes a[0], pb.b[0]]
- `slangc -target wgsl` → a@group(1), pb_b_0@group(0). Matches the issue.
- Variant with spaces {0,1} both used → pb reflected at space 2, pb_b_0@group(2). Matches.
- libslang probe (scratch/rhi1049/probe{,2}.cpp): pb's var layout carries exactly ONE resource
  info, kind subElementRegisterSpace; `getOffset(SUB_ELEMENT_REGISTER_SPACE)` == block space
  (0 / 2); `getBindingSpace(DESCRIPTOR_TABLE_SLOT)` == 0 in both cases — i.e. the field WGPU's
  `SimpleBindingOffset::bindingSet` reads is NOT the block's space (only coincidentally 0 in the
  issue's exact repro).
- Runtime side NOT run locally (needs a Dawn build; none present). Author's quoted Dawn error
  matches the mechanism. Limitation noted in the issue comment.

## Codebase digest (file:line)
Local main d29c45d (no #1043) + PR #1043 diff (open, branch wgpu/descriptor-set-spaces, same author):
- src/wgpu/wgpu-shader-object.cpp:433-460 `bindAsParameterBlock`: `offset.bindingSet =
  (uint32_t)m_entries.size()` (L445) discards `inOffset`; PR #1043 adds TODO at new L446-449.
- src/wgpu/wgpu-shader-object-layout.cpp:878-893 `addAllDescriptorSetsRec` (counter push_back L888,
  old contiguity TODO L880-882); L897-918 `addChildDescriptorSetsRec` (ParameterBlock case L904,
  recursion L905). PR #1043 rewrites root placement to `baseSet + descSetInfo.space` + empty-group
  padding, TODO at new L886-895 for blocks.
- The block's reflected space is ABSENT from WGPU's offset types: src/wgpu/wgpu-shader-object-layout.h:29-56
  `SimpleBindingOffset` fills bindingSet from `getBindingSpace(DESCRIPTOR_TABLE_SLOT)`; no `space` field.
- Correct source, proven elsewhere: vulkan `SimpleBindingOffset::space` =
  `getOffset(SUB_ELEMENT_REGISTER_SPACE)` (src/vulkan/vk-shader-object-layout.h:41,49-56), per-range
  `elementSpace` (vk-shader-object-layout.h:174 / .cpp:496); explicit-set `bindAsParameterBlock`
  keeps `inOffset` instead of the counter (src/vulkan/vk-shader-object.cpp:754-770; counter only
  when `!m_useExplicitDescriptorSets`); d3d12 `BindingRegisterOffset::spaceOffset` from
  SUB_ELEMENT_REGISTER_SPACE (src/d3d12/d3d12-shader-object-layout.h:348) → D3D12/Vulkan unaffected.
- Slang compiler: a ParameterBlock consumes a whole SubElementRegisterSpace
  (slang-type-layout.cpp:1175-1176); `shouldAllocateRegisterSpaceForParameterBlock` true for
  vulkan/wgpu (:3638-3663); space = lowest free from global used-space pool
  (slang-parameter-binding.cpp:855-857, 1694-1696) → "count of groups so far" ≠ block space
  whenever explicit registers leave gaps. WGSL emitter uses it (slang-emit-wgsl.cpp:179, 827).
- Block's own `DescriptorSetInfo.space` values are RELATIVE (built with zero container offset,
  wgpu-shader-object-layout.cpp:382, :590-634, :619) — must be added to the block's reflected base.
- Tests: doctest, `GPU_TEST_CASE(name, flags)`; no test covers explicit spaces + ParameterBlock.
  PR #1043 adds `compute-explicit-register-space` (tests/test-compute-trivial.cpp, no block);
  WGPU block-binding pattern: tests/test-texture-bindings.cpp:157,282-304.

## Mechanism (verified)
Slang allocates each ParameterBlock its own register space from the used-space pool (lowest free);
the WGPU backend instead derives the block's base group from a running counter of groups already
placed. The two agree only when occupied spaces are exactly {0..N-1} and the block lands at N. A
single explicit `register(u0, space1)` makes the block's space 0 while the counter says 1 (main)
or 2 (#1043, which pads an empty group 0 and places a at group 1). Verified: WGSL emission +
reflection probe (above); runtime sites read in source + both TODOs in PR #1043's diff.

## Candidate approaches
### A: Thread SUB_ELEMENT_REGISTER_SPACE through WGPU offsets (mirror Vulkan) — RECOMMENDED
- Where: wgpu-shader-object-layout.h (add `space` to SimpleBindingOffset + fill from
  `getOffset(SUB_ELEMENT_REGISTER_SPACE)`; thread through SubObjectRangeOffset/Stride and
  operator+=), wgpu-shader-object-layout.cpp `addChildDescriptorSetsRec` ParameterBlock case
  (base = parent base + range space, not counter; keep #1043 empty-group padding),
  wgpu-shader-object.cpp `bindAsParameterBlock` (keep `inOffset`, mirror vk :754-770).
- Behaviour delta: blocks placed/bound at their reflected group; nested blocks and block arrays
  correct via offset accumulation + elementSpace-style stride.
- Tradeoffs: additive field to shared offset structs (compile-safe, mechanical); pattern already
  proven in the Vulkan backend. Risk: low — must keep #1043's dense-array padding consistent when
  child placement now skips backwards/forwards.
### B: Two-site minimal patch, no new offset field
- Where: the two TODO sites only, querying the range's offset var layout
  (`getSubObjectRangeOffset(r)->getOffset(SUB_ELEMENT_REGISTER_SPACE)`) inline.
- Tradeoffs: smaller diff, but arrays-of-blocks (stride) and nested blocks have no field to
  accumulate through — incomplete; the field is needed anyway. Wrong layer (counter consumers
  patching over a representation gap).
### C: Bake an absolute base into the child layout's DescriptorSetInfo.space
- Rejected: block type layouts are built once with zero container offset and can be shared at
  different spaces; absolute values break that and double-count with root-space handling.

## Recommended path
Approach A. Mechanism verified by WGSL emission + reflection probe (`slangc -target wgsl` on the
repro; libslang probe at memory/scratch/rhi1049/probe.cpp). Suspected files: the three above
(header + layout + bind, ~40-80 changed lines, under 100 → single PR, but must land on top of PR
#1043 — its TODOs and empty-group padding are the base). Repro command: slangc pbgap.slang
-target wgsl -entry computeMain (compiler premise); runtime: extend #1043's
compute-explicit-register-space GPU test with a ParameterBlock after the gap; accept when a[0]==1234
and pb.b[0]==5678 read back on Dawn (Vulkan and D3D12 Dawn backends) with no validation error, and
the space-2 variant lands at group 2. Author (albertrodriguezclo, also #1043's author) volunteered
to take the fix — analysis posted to support it; no fixer handoff absent a maintainer request.
Out of scope: the native-Vulkan SIGSEGV the author saw in the same run (author will file separately).

## Sources
- PR #1043 diff (gh pr diff 1043) — TODOs at both sites; root-placement rewrite; new test.
- Closed #721 (superseded by slang#10959) — the vk `space` field lineage of this bug class.
- DeepWiki slang-rhi Q&A: confirmed counter-based block base + D3D12 spaceOffset; its claim that
  Vulkan lacks a `space` field is stale — verified in source (vk-shader-object-layout.h:41).
- Shared wiki: slang-rhi-shader-object-binding-and-root-layout (rhi#959 family), WGPU GPU repro
  recipe, NVIDIA driver tolerance of mismatched descriptor writes (run Dawn debug callback).
