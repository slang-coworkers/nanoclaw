---
type: triage
---
# Triage: shader-slang/slang-rhi#1040 — wgpu (Dawn D3D12): WGSL `enable subgroups;` rejected (device has no Subgroups feature)
Date: 2026-12-17 | Category: bug | Severity: medium | Priority: P2 | Component: wgpu (WebGPU/Dawn backend)

## What's broken
A compute kernel using wave ops, compiled to WGSL via slang-rhi's wgpu backend on Dawn's **D3D12**
backend, fails at Tint parse: "extension 'subgroups' is not allowed in the current environment".
The device never offers `WGPUFeatureName_Subgroups` (nor `ShaderF16`) → `Feature::WaveOps`/`Half`
silently absent → user sees a bare `SLANG_FAIL` from `createComputePipeline`, with the real Tint
message only in the uncaptured-error/debug callback. Same kernel passes on Dawn's Vulkan backend.

## Repro
Reporter's SlangPy script (issue body): `WaveActiveSum(1u)` compute kernel on `DeviceType.wgpu`,
Dawn 138 and Dawn 160.0.8195.19, slang-rhi main 21f77c0e / d29c45d. **Caveat:** upstream forces
`WGPUBackendType_Vulkan` on Windows (wgpu-utils.cpp:57-59 TODO "D3D12 Validation errors..."), so
reaching Dawn D3D12 needed the reporter's test-only local patch (`SLANG_RHI_WGPU_BACKEND=d3d12`
in wgpu-utils.cpp). Not reproducible in this Linux container (failing path is Windows+D3D12 only).

## Codebase digest (verified by reading source)
- `getDawnTogglesDescriptor()` — src/wgpu/wgpu-utils.cpp:12-26 — returns an EMPTY toggles descriptor
  ("Currently no toggles are needed", `#if 0` example). Chained into instance (utils.cpp:40-41),
  adapter request (:65-67) and device (wgpu-device.cpp:137-138). `use_dxc` never set anywhere; grep
  for use_dxc/dxcompiler in src/: 0 hits.
- `createWGPUAdapter` — wgpu-utils.cpp:52-62 — hard-forces Vulkan on Windows (and Linux).
- `DeviceImpl::initialize` — wgpu-device.cpp:68-295 — requests ALL adapter features minus a small
  deny list (:89-95, only Zircon/shared-fence); `Feature::WaveOps` added only if
  `wgpuDeviceHasFeature(device, WGPUFeatureName_Subgroups)` (:266-269); `Feature::Half` likewise
  from ShaderF16 (:262-265). Slang session gets only `Capability::wgsl` (:275, :281-287) — no
  device-feature gate on WGSL emission.
- Shader module creation — wgpu-shader-program.cpp:186-206 — hands WGSL to Dawn with NO
  compilationInfo callback; pipeline creation (wgpu-pipeline.cpp) has NO hasFeature checks.
  Tint errors surface only via `reportUncapturedError` (wgpu-device.cpp:61-66) as debug messages;
  caller gets bare SLANG_FAIL.
- DXC shipping — CMakeLists.txt:537-550 — dxcompiler.dll/dxil.dll fetched+copied only
  `if(SLANG_RHI_ENABLE_D3D12 AND Windows)`; a wgpu-only Windows build has no DXC for Dawn to load.

## Mechanism (hypothesis on the Dawn side, strongly evidenced; in-repo links verified)
No toggles → Dawn D3D12 compiles HLSL via FXC (no SM6 wave ops) → adapter omits Subgroups/ShaderF16
→ device lacks them → WaveOps absent → Slang still emits `enable subgroups;` (session capability is
plain wgsl) → Tint rejects at parse → SLANG_FAIL without diagnostics. The "Dawn offers Subgroups on
D3D12 only via `use_dxc`" link rests on the reporter's adapter-feature table (True on Vulkan, False
on D3D12, same GPU) + Dawn's toggle docs — not independently run here.

## Candidate approaches
### A: Enable Dawn's `use_dxc` toggle for the D3D12 backend when DXC is available
- Where: src/wgpu/wgpu-utils.cpp:12-26 (getDawnTogglesDescriptor), + CMakeLists.txt:537-550
  (widen DXC fetch to wgpu-on-Windows builds).
- Behaviour delta: Dawn D3D12 adapter enumerates Subgroups/ShaderF16 → Feature::WaveOps true →
  WGSL accepted; parity with Dawn Vulkan.
- Tradeoffs: needs dxcompiler.dll present at runtime — guard on runtime DXC presence, else enabling
  the toggle turns a feature gap into a total pipeline-creation failure. Affects only the D3D12
  backend; upstream currently forces Vulkan on Windows, so no behavior change until that TODO is lifted.
- Risk: medium — interacts with the "D3D12 validation errors" TODO; maintainer may not want to
  invest in the Dawn D3D12 path yet.
### B: Fail early with a clear error when wave ops are needed but Feature::WaveOps is absent
- Where: wgpu shader-module/pipeline path — wgpu-shader-program.cpp:186-206 or wgpu-pipeline.cpp
  (add a hasFeature(Feature::WaveOps) check keyed on the program requiring wave ops).
- Behaviour delta: "wave ops not supported on this device" diagnostic instead of Tint parse error
  surfacing as uncaptured debug message + bare SLANG_FAIL. Backend-independent (also helps
  Vulkan/WASM adapters without subgroups).
- Tradeoffs: needs a reliable "program requires subgroups" signal — inspecting emitted WGSL for
  `enable subgroups;` is pragmatic but string-y; better is asking Slang for required capabilities.
- Risk: low.
### C: Thread a subgroup capability into the Slang session (device-feature → capability atom)
- Where: wgpu-device.cpp:275-287 + slang side (relates to shader-slang/slang#14383).
- Behaviour delta: Slang could emit a proper capability diagnostic at compile time.
- Tradeoffs: cross-repo, larger; slang WGSL subgroup capability story is its own open issue.
- Risk: high scope creep for this triage.

## Recommended path
Mechanism: no Dawn toggles + feature-pure device init + no feature gate on the WGSL path
(in-repo links verified by reading source; Dawn-side `use_dxc` causal link = well-evidenced
hypothesis — deciding experiment: reporter's or maintainer's Windows box, enable `use_dxc` in
getDawnTogglesDescriptor and re-run the repro).
Recommend **B now** (clear "wave ops not supported" error, backend-independent robustness) and
**A deferred** behind a maintainer decision on the Dawn D3D12 path (it's unreachable upstream until
the force-Vulkan TODO at wgpu-utils.cpp:57-59 is lifted; also requires widening the CMake DXC
fetch at CMakeLists.txt:537-550 to wgpu-on-Windows builds + a runtime DXC-presence guard).
Size: ~30-60 changed lines if B(+A guard); no stack needed.

## Sources
- Issue body (reporter albertrodriguezclo, Dawn 138/160 data table)
- Local checkout HEAD d29c45d (2026-12-14)
- DeepWiki shader-slang/slang-rhi Q&A (toggles empty; backend forcing; error surfacing path)
- Related: slang-rhi#679 (closed, WaveOps feature mapping — does not cover DXC gap);
  shader-slang/slang#14383 (open, slang-side WGSL subgroup emission symptom)
- Shared wiki: slang-backends-wgsl-on-gpu-execution.md (Dawn toggles/ShaderF16 context),
  slang-backends-wave-ops-element-types-and-cross-target-probes.md
