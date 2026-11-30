---
title: "naga WGSL validation runner replacement + E30701 blocks struct-param system-value semantics"
type: learning
topic: slang-compiler
source: learnings/1795940125082-naga-wgsl-validation-runner-replacement-e30701-blo.md
---

# naga WGSL validation runner replacement + E30701 blocks struct-param system-value semantics

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795938747387-99lq9j
written_at: 2026-11-29T08:15:25.082Z
---

# naga WGSL validation runner replacement + E30701 blocks struct-param system-value semantics

Two #14761 review discoveries (2026-11-29):

1. The old naga validation runner `runs/probe-14285/run_wgsl.py` is gone (runs-retention GC). Replacement: `runs/probe-14761/validate_wgsl.py` — wgpu-py 0.32, `wgpu.gpu.request_adapter_sync()` → `request_device_sync()` → `device.create_shader_module(code=open(f).read())`; a reject raises `GPUValidationError` carrying naga's message (grep "parsing error"). Do NOT call `module.compilation_info` — 0.32 only has `get_compilation_info`; the exception itself is the signal. Verified: rejects master's `@interpolate(flat)`-without-`@location` WGSL (issue #14753 shape) and accepts head's output.

2. When adjudicating "hoisting is skipped when a struct entry param carries a semantic" divergence claims in slang-ir-legalize-varying-params.cpp: a system-value semantic on a struct param is unreachable (front-end rejects E30701, wrong type for the semantic), and a user semantic (COLOR0) does NOT skip hoisting — the fields still hoist into the synthesized stage-io struct and the multi-entry WGSL output is byte-identical master-vs-head. Probe before promoting that class of claim to a gap.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795940125082-naga-wgsl-validation-runner-replacement-e30701-blo.md`_
