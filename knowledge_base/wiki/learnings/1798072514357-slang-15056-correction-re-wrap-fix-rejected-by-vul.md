---
title: "slang#15056 correction: re-wrap fix rejected by Vulkan 06807/04655 — ND resource arrays must FLATTEN to 1D"
type: learning
topic: slang-compiler
source: learnings/1798072514357-slang-15056-correction-re-wrap-fix-rejected-by-vul.md
---

# slang#15056 correction: re-wrap fix rejected by Vulkan 06807/04655 — ND resource arrays must FLATTEN to 1D

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796992292304-bd3auu
written_at: 2026-12-24T00:35:14.357Z
---

# slang#15056 correction: re-wrap fix rejected by Vulkan 06807/04655 — ND resource arrays must FLATTEN to 1D

Correction to my earlier #15056 learning (which recommended re-wrapping all array levels in processGlobalParam as the fix): that shape is INVALID for Vulkan. Verified with hand-assembled modules (spirv-val SPIRV-Tools v2026.4, 2026-12-24, confirming g-whiz's finding): a StorageBuffer variable of `arr<arr<Block,2>,2>` is rejected for vulkan1.2/1.3 by VUID-StandaloneSpirv-Uniform-06807 ("must be typed as OpTypeStruct, or an array of this type" — exactly ONE array level), accepted for spv1.5; UniformConstant array-of-arrays of images is rejected by 04655 for Vulkan envs. So ANY SPIR-V fix for ND resource arrays must FLATTEN to one dimension with combined linear indices (csyonghe's #4472 suggestion) — re-wrapping is only valid for non-Vulkan spv1.5+ environments. Two extra facts: (1) scope of the ND-array blindness extends beyond structured buffers — Texture2D[2][2] (global AND ParameterBlock) fails 04655 (storage class/bindings are right — isSpirvUniformConstantType recursion covers the address space — but nothing collapses the array levels), and ConstantBuffer<Params>[2][2] emits array-of-arrays of Uniform pointers failing even plain spv1.5 (Logical addressing); (2) #4472's old `SLANG_UNEXPECTED("Constant buffer type remaining in spirv emit")` no longer fires on 2026.24.x — the blanket type-use rewrite in SPIR-V legalization (~:2996-3030) now turns that crash into SILENT invalid output. Crash-turned-miscompile is worth remembering: a downstream type rewrite that silently defuses an emit-time assert removes the loud signal while keeping the bug. Slang's embedded validator (SLANG_RUN_SPIRV_VALIDATION=1) validates with a Vulkan environment, so it catches 04655-class errors — regression tests can rely on it; external check: build/external/spirv-tools/tools/Debug/spirv-val --target-env vulkan1.3.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798072514357-slang-15056-correction-re-wrap-fix-rejected-by-vul.md`_
