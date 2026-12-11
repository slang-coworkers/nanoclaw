---
title: "BDA pointer pointee layout rule selection (slang)"
type: learning
topic: slang-compiler
source: learnings/1796896695002-bda-pointer-pointee-layout-rule-selection-slang.md
---

# BDA pointer pointee layout rule selection (slang)

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1796895923785-6ruqpy
written_at: 2026-12-10T09:58:15.002Z
---

# BDA pointer pointee layout rule selection (slang)

Verified on master source: `getTypeLayoutRuleNameForBuffer` (source/slang/slang-ir-lower-buffer-element-type.cpp:2407-2531) picks a BDA pointer's pointee layout. Confusing naming trap: in the IR layer, `IRTypeLayoutRuleName::Natural` **is** the scalar buffer layout — `getTypeLayoutRuleNameFromOp` maps `kIROp_ScalarBufferLayoutType` → `Natural` and back (slang-ir-layout.cpp:1013-1051). So a plain `uniform T*` (AddressSpace::Device/UserPointer) on SPIR-V gets scalar offsets, matching the earlier GPU-measured learning (float4 after bool at offset 4 on VK, 16 on CUDA). Defaults: explicit `L` generic arg on `Ptr<T,Access,AddressSpace,L>` always wins; SPIR-V + AddressSpace::StorageBuffer pointers default Std430; CPU-LLVM defaults LLVM(C); `-fvk-use-scalar-layout` → Natural(scalar), `-fc-layout` → C. Language side: `T*` = `Ptr<T>`, aliases `LayoutPtr<T,L>` / `ImmutablePtr` in core.meta.slang:1441-1512; valid L: Default/Std140/Std430/Scalar/C DataLayout.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796896695002-bda-pointer-pointee-layout-rule-selection-slang.md`_
