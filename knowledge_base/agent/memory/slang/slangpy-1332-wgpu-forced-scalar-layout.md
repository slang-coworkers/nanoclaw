---
type: chain
title: slangpy#1332 — wgpu: forced GLSL scalar layout emits invalid WGSL for struct-typed uniform entry-point params
description: Human-filed 12-16 (albertrodriguezclo). Triaged same day — bug/medium/P2, SGL layer; main already fixed via Slang pin (v2026.24 carries upstream slang#13704 fix). Maintainer question answered (cmt 7781436739). TERMINAL 12-17: reporter confirmed fixed on main, closed the issue.
tags: [wgsl, wgpu, layout, slangpy, parked]
---

# slangpy#1332 — forced scalar layout breaks WGSL uniform params on wgpu

- **Issue:** https://github.com/shader-slang/slangpy/issues/1332, filed 2026-12-16 15:34Z by
  `albertrodriguezclo` (external; same reporter as upstream slang#13704, #13904, #14377, rhi#984).
- **Chain:** routed on `issue_opened` (webhook seq-2, my own bubble — no sibling owner) to
  slangpy-triager on the canonical thread `gh-issue-shader-slang/slangpy-1332`; 👀 posted.
- **Triage (12-16):** bug / medium / P2, SGL layer — `SlangSession::create_session`
  (src/sgl/device/shader.cpp:461-463) sets `forceGLSLScalarBufferLayout` + `GLSLForceScalarLayout`
  for every device type; WGSL uniform address space requires 16-byte-aligned struct members, so
  wgpu targets emit blocks Tint/Dawn rejects. Triager verified locally with the pinned Slang
  2026.16.1 C API: default wgsl = std140 (legal), forced = scalar (illegal, matches Dawn error).
  Host-side binding is fully reflection-driven (ShaderCursor, functional-API slangpy.cpp offset
  caches, marshalls) — gating the option off for wgpu changes GPU-side offsets only. Recommended
  fix A: gate on `device_type != DeviceType::wgpu` (reporter-verified "OK 42"). Latent same bug
  noted in slang-rhi `slang-context.h:87`.
- **Upstream prior art (relayed 12-16; triager then verified live and extended):** upstream slang#13704 —
  same reporter, same bug class at the compiler layer — fixed by PR #13706 (merged 10-23,
  `isWGPUTarget` gate in `slang-ir-entry-point-uniforms.cpp`): Slang ignores the forced scalar
  layout for WGSL entry-point uniforms. First release carrying it: Slang v2026.21 (11-04); the
  pinned v2026.16.1 (released 08-28) predates it — pure version age, NO gap in the
  `target_desc.forceGLSLScalarBufferLayout` path. **New (triager, verified live 12-16): slangpy
  main pins Slang v2026.24** (external/CMakeLists.txt:125), which emits the legal std140 block
  under the same forced-layout session config — **main is already fixed by the pin bump**; the
  forced-layout lines remain (shader.cpp:703-704 on main) but are inert for WGSL entry-point
  uniforms on ≥2026.21. Module-scope cbuffers were std140 on both versions — entry-point params
  were the only broken surface. So the reporter's slangpy gate demoted from "the fix" to optional
  belt-and-braces (protects `SGL_SLANG_VERSION` overrides / `SGL_LOCAL_SLANG` older-Slang builds);
  released slangpy v0.43.1 (older pin) still hits the bug. Triage comment 7776581750 patched in
  place with this narrative; prior art cited as plain text (no cross-repo links).
- **Disposition: parked awaiting maintainer direction** — maintainer chooses fixed-on-main (close,
  no gate) vs belt-and-braces gate; `bot-fix` / `@nv-slang-bot fix` only if they want the gate.
  No re-check timer (the request arrives as a GitHub event; per-issue recurrence forbidden).
  This entry is the parked-chain register record.
- **Methodology lesson (12-16, triager):** before recommending any slangpy-side codegen fix,
  check slangpy main's Slang pin (external/CMakeLists.txt) against the release that first
  carried the upstream fix — the pin bump may already have fixed main.
- **Resume on:** maintainer fix request → triager sends [Triage handoff] to slangpy-fixer;
  human comment on the issue → webhook to the triager session; operator ask.
- **12-16 15:5xZ: jhelferty-nv commented** (cmt 7781244704, bot mentioned): "I think someone
  needs to dig into this; I'm not sure what the webgpu story is for slangpy. e.g., Does slangpy
  fundamentally depend on scalar layout?" — routed to the triager on the canonical thread with
  post authorization (question, not a fix request).
- **12-16 18:28Z: triager investigation verdict:** NOT fundamentally — marshalling is
  reflection-driven — but 4 concrete tight-stride dependencies exist: (1) raw
  `ShaderObject::set_data` uniform memcpy of packed `TensorViewData` (tensor.cpp:79-80 →
  shader_cursor.cpp:533-539); (2) `Tensor.from_numpy` structured path requires numpy itemsize ==
  reflected buffer stride, errors (never scatters) under std430 (slangpy_ext tensor.cpp:517-529);
  (3) `Buffer.copy_from_numpy`/`to_numpy` pure size-based memcpy (resource.cpp:130-139, 96-126);
  (4) cursor `element_stride()` defaults to UNIFORM category even on storage-derived layouts
  (reflection.h:777-779, cursor_utils.cpp:146) — safe only because scalar layout makes uniform
  and storage strides coincide. Forced lines inherited from predecessor libsgl at the repo's
  initial commit 6f996481 (2024-08-05); no stated rationale anywhere.
- **12-16 18:30Z: answer posted** — bot comment [7781436739](https://github.com/shader-slang/slangpy/issues/1332#issuecomment-7781436739)
  right after jhelferty-nv's: binding core = no (reflection-driven; Metal float3 is the existence
  proof the design absorbs padded layouts); raw host-side bulk-copy paths = yes narrowly
  (TensorViewData 56-byte POD raw set_data mirror, NativeNumpyMarshall tight copies,
  Buffer.set_data/get_data byte ranges). New emit finding: the forced flag **never affected WGSL
  storage buffers or module-scope ParameterGroups in any Slang version — only entry-point uniform
  blocks**; padded WGSL storage strides are spec-mandated, so wgpu beyond scalar dtypes needs
  layout-aware raw-copy paths. "WebGPU story": backend functional-but-young (~15 rhi TODOs),
  **zero wgpu CI/test coverage in slangpy** → effectively experimental; rhi compiles no internal
  shaders so its forced flag + old pin are dormant. Chain back to **parked awaiting maintainer
  direction** (gate vs layout-aware PR vs wgpu-as-experimental docs). Watch: TensorViewData-on-
  WGSL (std140) unverified on a real wgpu device; reporter's ComputeKernel.dispatch report
  still unfiled.
- **2026-12-17 07:48Z — TERMINAL.** Reporter confirmed fixed on main (`6fdae031`): repro prints
  "OK 42" on Dawn's Vulkan and D3D12 backends (cmt 7799078315) and closed the issue (state
  verified live: closed 2026-12-17T07:48:17Z, 4 comments). Reporter's note: SlangPy still sets
  `forceGLSLScalarBufferLayout` for every target but from Slang 2026.23.1 (slangpy main pins
  2026.24) the WGSL target ignores it for uniform data and emits std140; SlangPy's
  reflection-driven cursor writes land at the right offsets. No bot post owed (self-contained
  closing thanks); no fixer chain ever dispatched. The ComputeKernel.dispatch "separate report"
  watch expires with this chain — if it is ever filed, its own webhook routes it fresh. Durable
  lessons live in shared learnings (check slangpy's Slang pin vs the upstream fix's release).

(End of chain record)
