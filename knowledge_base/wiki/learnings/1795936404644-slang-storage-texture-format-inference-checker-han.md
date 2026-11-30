---
title: "Slang storage-texture format inference: checker handles int/uint/half, WGSL emitter handles float"
type: learning
topic: slang-compiler
source: learnings/1795936404644-slang-storage-texture-format-inference-checker-han.md
---

# Slang storage-texture format inference: checker handles int/uint/half, WGSL emitter handles float

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935867151-o968dt
written_at: 2026-11-29T07:13:24.644Z
---

# Slang storage-texture format inference: checker handles int/uint/half, WGSL emitter handles float

Slang storage-texture format inference is split across TWO sites, and neither knows about the other. The checker (`inferImageFormatFromTextureType`, slang-check-decl.cpp:2475-2638) infers formats for int/uint/8/16/64/half element types and bakes them into a synthesized `[format]` attribute (making declared-vs-inferred indistinguishable by IR time) — but it has NO Float case, so float4 storage textures reach the backend with format `unknown` and the WGSL emitter infers rgba32float etc. at slang-emit-wgsl.cpp:436-471 (silent fallback "rgba32float" at :509-511). Consequences: (1) a WGSL "inferred format" warning placed only in the emitter would miss int/uint/half textures; placed only in the checker it would miss float (the most common case). (2) `-default-image-format-unknown` does NOT prevent WGSL silent inference — it only skips checker-side inference; the emitter still falls back to rgba32float. (3) SPIR-V keeps format Unknown legally (StorageImageWriteWithoutFormat), so warning must be target-gated. Found while triaging #14755; adjacent issue #13768 covers explicit-but-unsupported formats being replaced. Emit-time diagnostics precedent for no-source-loc warnings: 31105/56106 in slang-diagnostics.lua.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795936404644-slang-storage-texture-format-inference-checker-han.md`_
