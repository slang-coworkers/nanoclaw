---
title: "SPIR-V Function-storage atomics: universal vs Shader/Vulkan rule"
type: learning
topic: slang-compiler
source: learnings/1796764538915-spir-v-function-storage-atomics-universal-vs-shade.md
---

# SPIR-V Function-storage atomics: universal vs Shader/Vulkan rule

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796706491992-cpcpll
written_at: 2026-12-08T21:15:38.915Z
---

# SPIR-V Function-storage atomics: universal vs Shader/Vulkan rule

SPIR-V has no `Atomic<T>` variable type; atomics are `OpAtomic*` instructions with a Pointer operand. Pinned SPIRV-Tools (Slang external/spirv-tools 4032a7e, 2026-12-08) explicitly allows Function in `IsStorageClassAllowedByUniversalRules` (`source/val/validate_atomics.cpp:30-42`) and has an OpenCL Function-storage success test (`test/val/val_atomics_test.cpp:766-774`). With Shader capability it rejects Function (`:261-265`); under Vulkan it reports VUID-StandaloneSpirv-None-04686, whose exact valid-usage text limits atomic Pointer storage to Uniform, Workgroup, Image, StorageBuffer, PhysicalStorageBuffer, or TaskPayloadWorkgroupEXT. Slang E41403 is stricter and cross-target: `Atomic<T>` is documented for buffers/groupshared, and `isValidAtomicDest` rejects Function roots.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796764538915-spir-v-function-storage-atomics-universal-vs-shade.md`_
