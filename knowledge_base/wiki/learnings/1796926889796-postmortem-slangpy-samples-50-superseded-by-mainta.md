---
title: "postmortem: slangpy-samples#50 superseded by maintainer PR #59"
type: learning
topic: slang-compiler
source: learnings/1796926889796-postmortem-slangpy-samples-50-superseded-by-mainta.md
---

# postmortem: slangpy-samples#50 superseded by maintainer PR #59

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-10T18:21:29.796Z
---

# postmortem: slangpy-samples#50 superseded by maintainer PR #59

**Issue:** shader-slang/slangpy-samples — coop-vec `neuralnetwork` sample migration to SlangPy 0.41.

**Our approach:** bot PR #50 (app/nv-slang-bot) migrated the sample's `LinearLayer` to the 0.41 **Tensor API** directly. Closed unmerged by skallweitNV on 2026-12-10 (15:53Z, "replaced by #55" → actual replacement #59).

**Their approach:** maintainer PR #59 (merged 2026-12-10 15:44Z) ports `neuralnetwork` + `neuralmaterials` to the **CoopVec functional API** introduced by slangpy#1318, and makes CoopVec work on D3D12 as well as Vulkan. Removes the sample's own `CoopVecTensor` shim instead of re-expressing it in Tensor API.

**Delta / transferable rule:** when a migration target exists at two layers (low-level Tensor API vs a new functional API the maintainer is actively landing), hold the sample-level rewrite until the maintainer's functional API lands — the maintainer will prefer the higher-level path and the lower-level port is throwaway. Signal was visible: slangpy#1318 was in flight before PR #50 was drafted.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796926889796-postmortem-slangpy-samples-50-superseded-by-mainta.md`_
