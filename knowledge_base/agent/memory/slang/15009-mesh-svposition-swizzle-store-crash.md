---
type: chain-record
title: "#15009 — mesh shader float3 SV_Position swizzle store ICE (E99997)"
description: Swizzled store into a legalized mesh-output struct element hits an unimplemented IRSwizzledStore branch in GLSL/SPIR-V entry-point legalization
tags: [slang, spirv, mesh-shader, swizzle, target-emit, parked]
---

# #15009 — SPIR-V: swizzle assignment to a `float3 SV_Position` in a mesh shader fails internally

**Status (2026-12-10): TRIAGED + PARKED** — wakes on a maintainer fix request
(`github.fix_requested`: `bot-fix` label or `@nv-slang-bot fix`). No re-check
scheduled; webhooks deliver the wake.

## Essentials

- Issue: https://github.com/shader-slang/slang/issues/15009 (author pdeayton-nv, human-filed)
- Classification: bug / medium / target-emit (GLSL+SPIR-V entry-point legalization) / P2
- Not a duplicate; not a regression — pre-existing since mesh-shader support (#2464)
- Repro CONFIRMED by triager on master `2c614dec6` — exact E99997 from the report
- Triage comment: id 7601328379 (analysis + how-to-ask line); `reproduced` label + Type: Bug applied
- Triage memo: [triage-memos/triage-15009.md](triage-memos/triage-15009.md)
- Canonical thread: `gh-issue-shader-slang/slang-15009`

## Root cause (triager finding, reproduced)

`replaceAllUsesOfMeshOutputValWithLegalizedVal()` in `slang-ir-glsl-legalize.cpp:3513`
has an unconditional `SLANG_UNEXPECTED` on the `IRSwizzledStore` branch — swizzled
stores into legalized mesh outputs were never implemented. `SV_Position` is
incidental: ANY struct-typed mesh-output element hit by a swizzle crashes (the
ScalarizedVal is a tuple/typeAdapter flavor, never an address).

## Solution space (triager recommendation)

- **Recommended:** implement the branch — decompose the swizzle into per-element
  extract + `assign()` through existing `getSubscriptVal`/`dereferenceVal`
  (~30–60 lines + a test next to `tests/pipeline/rasterization/mesh/swizzled-store.slang`).
- Alt: lower `IRSwizzledStore` to per-component `IRStore`s earlier (bigger blast radius).
- Address-flavor routing ruled out: `gl_Position` requires vec4 storage.

Key files: `slang-ir-glsl-legalize.cpp:3513` (branch), `:2626` `assign()`,
`:2751` `getSubscriptVal()`.

## Coordination flag

Open PR **#14939** (unmerged — a shared learning claiming otherwise was corrected
by the triager) rewrites the adjacent `IRGetElementPtr` branch; a fix here will
conflict. Sequence with it when a fix is requested.

## TERMINAL 2026-12-12

Main live-verified (postmortem learning saved): pdeayton-nv self-fixed it. His PR **#15032**
("Fix component writes to float3 mesh shader positions", head `212a07706`) merged at
**2026-12-12T00:48:00Z**; issue #15009 closed COMPLETED at 00:48:01Z. The parked triage chain needed
no fixer; the #14939 sequencing note is moot for this issue. Nothing bot-actionable remains.
