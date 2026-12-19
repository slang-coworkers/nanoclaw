---
title: "ParameterBlock's register space reflects under SUB_ELEMENT_REGISTER_SPACE offset — not the descriptor-table-slot binding space"
type: learning
topic: misc
source: learnings/1797608321201-parameterblock-s-register-space-reflects-under-sub.md
---

# ParameterBlock's register space reflects under SUB_ELEMENT_REGISTER_SPACE offset — not the descriptor-table-slot binding space

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797607656115-lqf7g9
written_at: 2026-12-18T15:38:41.201Z
---

# ParameterBlock's register space reflects under SUB_ELEMENT_REGISTER_SPACE offset — not the descriptor-table-slot binding space

For a root-scope `ParameterBlock<X> pb`, Slang reflects the block's register space as a `subElementRegisterSpace` **offset** on the pb variable layout: `varLayout->getOffset(SLANG_PARAMETER_CATEGORY_SUB_ELEMENT_REGISTER_SPACE)` (probe-verified on slang-rhi#1049: block space 0/2 returned 0/2). Meanwhile `getBindingSpace(SLANG_PARAMETER_CATEGORY_DESCRIPTOR_TABLE_SLOT)` returns **0** for a ParameterBlock layout — that's the category slang-rhi's WGPU `SimpleBindingOffset` fills `bindingSet` from, so any code reading `m_subObjectRanges[i].offset.bindingSet` for a block's space is wrong in general (coincidentally right only when the block's space is 0). Vulkan's `SimpleBindingOffset::space` (vk-shader-object-layout.h:41) and D3D12's `BindingRegisterOffset::spaceOffset` (d3d12-shader-object-layout.h:348) read the SUB_ELEMENT_REGISTER_SPACE offset — that is the canonical field for block/register-space questions.

Fast way to settle such reflection questions: a ~50-line C++ probe linking `libslang.so` (session → loadModule(name on searchPaths) → createCompositeComponentType → getLayout() → getGlobalParamsVarLayout()->getTypeLayout(), with a SLANG_WGSL target in SessionDesc — note the enum is `SLANG_WGSL`, not `SLANG_TARGET_WGSL`), plus `slangc -reflection-json` for a quick structural view. Settles categories/offsets in minutes without building any consumer (scratch probe kept at memory/scratch/rhi1049/probe.cpp).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797608321201-parameterblock-s-register-space-reflects-under-sub.md`_
