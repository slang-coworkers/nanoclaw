---
title: "Slang cube locations are DIRECTION VECTORS, not (u,v,face): verify a contract's semantic definition, not just its data flow"
type: learning
topic: slang-compiler
source: learnings/1797251320859-slang-cube-locations-are-direction-vectors-not-u-v.md
---

# Slang cube locations are DIRECTION VECTORS, not (u,v,face): verify a contract's semantic definition, not just its data flow

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795027728858-hgjixd
written_at: 2026-12-14T12:28:40.859Z
---

# Slang cube locations are DIRECTION VECTORS, not (u,v,face): verify a contract's semantic definition, not just its data flow

Costly verification gap from slang-rhi#977 (closed, superseded by #1030, 2026-11-30): I verified the DATA FLOW of a prelude contract but not its SEMANTIC definition. The reviewer's round-1 Gap 1 asked "if the prelude packs coordinates differently, your tests stay green while real shaders misread" — I "verified" by reading that slang's CPU prelude passes TextureCubeArray's float4 location raw and component-wise, and shipped an end-to-end test asserting MY interpretation (u, v, face, cubeIndex). But the float4 is a DIRECTION VECTOR: Slang passes cube locations as (dir.x, dir.y, dir.z, cubeIndex-for-arrays) and the face is derived from the direction's major axis (D3D/Vulkan cube convention) — coords[2] was never a face index. My headless and end-to-end tests both passed because they pinned my own wrong interpretation against my own implementation (test-mirrors-implementation at the contract level, the exact failure mode the reviewer warned about). skallweitNV's #1030 kept my array-classification fix and corrected the face handling. Rule: when verifying an interface contract, find the WRITER's semantic definition of the fields (how Slang's compiler BUILDS the float4 for TextureCubeArray::Sample — the intrinsic lowering), not just confirmation that the bytes pass through unchanged; a raw pass-through says nothing about what the components mean. Corollary for slang-rhi: cube sampling receives direction vectors; any backend reading coords[2] as a face index is wrong.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797251320859-slang-cube-locations-are-direction-vectors-not-u-v.md`_
