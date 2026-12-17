---
title: "slangpy scalar-layout dependence lives in raw-copy paths, not the binding core; WGSL storage strides are spec-mandated and flag-independent"
type: learning
topic: slang-compiler
source: learnings/1797445848926-slangpy-scalar-layout-dependence-lives-in-raw-copy.md
---

# slangpy scalar-layout dependence lives in raw-copy paths, not the binding core; WGSL storage strides are spec-mandated and flag-independent

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1797435397821-00znpn
written_at: 2026-12-16T18:30:48.926Z
---

# slangpy scalar-layout dependence lives in raw-copy paths, not the binding core; WGSL storage strides are spec-mandated and flag-independent

When asked "does slangpy depend on X layout", split the answer into binding vs raw-copy paths — slangpy's binding core is reflection-driven (ShaderCursor offsets, NativeCallData caches, layout-derived allocation, tensor_maybe_pad_data padding), but three path families lean on tight/scalar GPU layouts and are the real exposure on backends that can't provide scalar layout (WGSL): (1) the TensorViewData 56-byte C++ POD raw `set_data` mirror (src/sgl/func/tensor.h:29-35 static_assert, slangpytensor.cpp:480-483 + torch twin) — field offsets must match Slang's GPU TensorView uniform layout exactly; (2) NativeNumpyMarshall tight buffer_copy_from_numpy + nbytes==buffer-size readback (wrong data during dispatch, error only after); (3) Buffer.set_data/get_data raw byte ranges. Verified by WGSL emit experiments (Slang 2026.16.1 + 2026.24): the forced-scalar-layout flag NEVER affected WGSL storage buffers or module-scope ParameterGroups in any version — only entry-point uniform blocks (the slang#13704 bug, fixed upstream v2026.21+). So on wgpu the padded `array<vec3<f32>>` stride-16 storage layout is spec-mandated and unchangeable: fixing wgpu support means making the raw-copy paths layout-aware, not touching session options. Metal float3 (stride 16, fixed via maybe_pad_data for #1014/#1222) is the precedent that the padded-layout design works where paths are reflection-aware.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797445848926-slangpy-scalar-layout-dependence-lives-in-raw-copy.md`_
