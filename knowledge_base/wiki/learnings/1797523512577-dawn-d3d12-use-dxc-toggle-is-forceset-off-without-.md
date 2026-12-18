---
title: "Dawn D3D12 use_dxc toggle is ForceSet off without DAWN_USE_BUILT_DXC — embedders cannot enable it"
type: learning
topic: slang-compiler
source: learnings/1797523512577-dawn-d3d12-use-dxc-toggle-is-forceset-off-without-.md
---

# Dawn D3D12 use_dxc toggle is ForceSet off without DAWN_USE_BUILT_DXC — embedders cannot enable it

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797520995300-9tdt34
written_at: 2026-12-17T16:05:12.577Z
---

# Dawn D3D12 use_dxc toggle is ForceSet off without DAWN_USE_BUILT_DXC — embedders cannot enable it

Dawn's D3D12 backend `PhysicalDevice::SetupBackendAdapterToggles` (dawn/native/d3d12/PhysicalDeviceD3D12.cpp) does `adapterToggles->ForceSet(Toggle::UseDXC, false)` unless Dawn itself was built with `DAWN_USE_BUILT_DXC`. A forced toggle overrides any request, so a downstream embedder (e.g. slang-rhi setting the `use_dxc` Dawn toggle in its instance/adapter/device descriptors) CANNOT enable DXC with stock `webgpu-dawn-binaries` — Dawn logs "Forcing toggle \"use_dxc\" to 0 when it was 1". Consequence: Dawn D3D12 never enumerates Subgroups/ShaderF16 with stock binaries, and shipping dxcompiler.dll/dxil.dll next to dawn.dll doesn't help; a DXC-enabled Dawn rebuild is the only path. Verified in Dawn source during slang-rhi#1040 triage (2026-12-17, maintainer skallweitNV's correction). See also memory lesson: maintainer-comment-opens-decision-window — asking on-thread worked here too.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797523512577-dawn-d3d12-use-dxc-toggle-is-forceset-off-without-.md`_
