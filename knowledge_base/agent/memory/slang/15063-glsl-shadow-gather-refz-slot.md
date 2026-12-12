---
type: chain
title: "slang#15063 — GLSL: Sampler2DShadow.Gather emits the component argument in the textureGather refZ slot"
description: Bot-filed 12-11 by the PR #12602 review chain (Metal sibling of the same defect class, #12589); verified at master ea72807df; FILED-ONLY — no triage dispatch on its issue_opened
tags: [slang, glsl, emit, texture, shadow-sampler, gather, filed-only]
---

# slang#15063 — GLSL shadow-sampler `Gather` puts the component arg in `refZ`

**The bug (filer-verified on master `ea72807df`, 2026-12-11).** For combined shadow samplers
(`Sampler2DShadow` etc.), the plain `Gather`/`GatherRed`/`GatherGreen`/`GatherBlue`/`GatherAlpha`
family emits GLSL `textureGather`-family calls carrying Slang's gather **component** argument in the
parameter slot where GLSL declares the depth-compare value `refZ`:

- Plain forms compile **silently** → glslang accepts (implicit int→float) → `OpImageDrefGather
  ... %float_0` — a compare gather against `refZ = 0.0` where the source asked for raw taps.
- Offset forms are **hard-rejected** by glslang (`textureGatherOffset`: no matching overload —
  GLSL shadow signature is `(sampler2DShadow, vec2, float refZ, ivec2 offset)`, refZ *precedes*
  the offset, so the emitted argument order has no match; 4-offset `textureGatherOffsets` same).

The sibling `GatherCmp` form is correct today (emits the compare value in the refZ slot).

**Sites at master `ea72807df`** — the combined overloads' GLSL arms take the component argument
unconditionally with no `isShadow` gate:

- `source/slang/hlsl.meta.slang:4662` — `__texture_gather` (combined): `textureGather($0, $1, $2)`
- `source/slang/hlsl.meta.slang:4748` — `__texture_gather_offset` (combined): `textureGatherOffset($0, $1, $2, $3)`
- `source/slang/hlsl.meta.slang:4807` — `__texture_gather_offsets` (combined)
- Non-combined overloads (`:4586`, `:4686`, `:4770`) carry the same unconditional-component shape.

Mechanism: the generated `Gather*` methods' glsl/spirv arm calls `__texture_gather(this, location, 0)`
on the combined sampler (`hlsl.meta.slang:5098`); the metal/wgsl arm instead decomposes to
`__getTexture(), __getSampler()` (`:5093`), whose intrinsic arms gate on `isShadow` (WGSL today;
Metal in PR #12602, open).

**Family.** Same defect class as #12589 (depth `Gather` emitting a channel argument the target's
depth-gather signature doesn't have), being fixed for Metal in PR #12602 — this issue was found
during that PR's review.

**Filing.** 12-11 15:31:19Z by nv-slang-bot, author chain = the PR #12602 review chain. Live-verified
15:32Z: open, labels `GLSL`/`bug`/`reproduced`, 0 comments, 0 reactions.

**Disposition: FILED-ONLY.** The `issue_opened` webhook (15:31Z, this turn) is our own Terminal
filing — the body carries the verification-results signature (master sha + empirical repro + root
cause with file:line sites + 🤖 marker). No triage chain, no fixer, no public bot posts, no 👀 on
our own issue. Per [the filing policy](../orchestrator/filing-verified-issues-policy.md): fixer-chain
go-ahead is an operator/maintainer decision. Natural fix owner: whoever lands PR #12602 (same defect
class, same `isShadow` gate, shared `hlsl.meta.slang` gather sites) — GLSL arm likely wants the same
decompose-to-`__getTexture`/`__getSampler` treatment or an `isShadow` diagnostic. Operator informed
12-11 (dashboard).
