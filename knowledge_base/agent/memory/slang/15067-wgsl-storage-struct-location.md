---
type: chain
title: "slang#15067 — WGSL @location on storage-buffer element structs"
description: Triaged+parked WGSL emit bug; std430 copy inherits IRSemanticDecoration via reused IRStructKey; fix = gate @location off for IRPhysicalTypeDecoration structs (Approach A). Awaiting maintainer fix request.
tags: [slang, wgsl, triaged, parked, storage-buffer, location]
---

# slang#15067 — struct members with varying semantics get `@location` in storage buffers (WGSL)

**State (2026-12-11):** TRIAGED + PARKED. No fix request yet — event-driven (a maintainer
`bot-fix` label or `@nv-slang-bot fix` comment arrives as a webhook). On fix request: send to the
live slang-triager session on `gh-issue-shader-slang/slang-15067` — "send the `[Triage handoff]` now."

## Facts (triager-verified, reproduced on master 6f9e1beb7)

- bug / medium / target-emit (WGSL) / P2. NOT a dup of #10802; open PR #11638 fixes neither aspect
  (POSITION/NORMAL have no trailing digits → both still `@location(0)`; and `@location` on a storage
  struct is invalid WGSL regardless of dedup).
- Root cause (two halves): `lowerBufferElementTypeToStorageType`
  (slang-ir-lower-buffer-element-type.cpp:836-839) REUSES the original `IRStructKey` for the std430
  copy → `IRSemanticDecoration` rides onto the physical struct; then
  `WGSLSourceEmitter::emitSemanticsPrefixImpl` (slang-emit-wgsl.cpp:325-337) emits
  `@location(getEffectiveSemanticIndex())` (-1→0) on ANY decorated field, no physical-vs-IO check.
- **Recommended fix (Approach A):** gate `@location` emission off for structs carrying
  `IRPhysicalTypeDecoration` — gate pattern pre-exists at slang-emit-wgsl.cpp:350. ~15 lines +
  tests/wgsl regression. Entry-point I/O unchanged; does not touch #10802's scope.
- Approach B (strip semantics at the producer) is more principled (Metal `[[user()]]` has the same
  latent shape) but key reuse is likely load-bearing — bigger blast radius. Approach C
  (entry-point-only emission) also fixes #10802 but conflicts with open PR #11638 — maintainer call.
- Triager posted comment 7630320234 with `bot-fix` instructions; applied `reproduced` label +
  Issue Type=Bug. Full memo: `/workspace/inbox/a2a-1797013027652-lw1dg6/triage-15067.md`
  (also holds the file:line digest and acceptance criteria).
- Triager env note: in ITS container, `build/` slangc is stale and its slang-bootstrap segfaults;
  `build2/` is the working tree (relevant if a fixer reuses that container's builds).
