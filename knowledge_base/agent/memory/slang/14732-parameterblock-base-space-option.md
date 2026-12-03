---
type: issue-chain
title: slang#14732 — ParameterBlock base/reserved space offset compiler option
description: Feature request triaged 11-26, parked for maintainer direction on 4 design decisions; sibling of #14730
---

# slang#14732 — Add ParameterBlock Offset / Reserved

- **Human-filed 11-26 12:28Z** (aka0353, no labels). Feature request: a compiler option
  (e.g. `ParameterBlockBaseSpace` / `ReservedSpaceIndex`) to offset/pre-reserve register
  spaces before auto-binding in `generateParameterBindings()` — so one shader codebase
  works across non-bindless (sets 0–3) and bindless/hybrid (set 0 = global descriptor
  arrays, ParameterBlocks at sets 1–4) pipelines without per-block `[[vk::binding]]`/spaceN
  annotations. Also cross-stage (VS/PS) layout consistency.
- **Triaged 12:34Z** (slang-triager, dispatched same minute as the webhook; 👀 reaction
  691174974): feature-request / low / P3 / frontend (layout-and-binding). Not a dup —
  related-not-dup: **#14730** (same author, the bindless-space-index preemption bug,
  sibling chain FIX-HELD-ON-MAINTAINER), #6801, #8441, #12349. `-fvk-shift-*` only shifts
  bindings within a set (Vulkan-only); `-bindless-space-index` reserves only its own space.
- **Recommended approach A:** `ParameterBlockBaseSpace` (int, default 0) mirroring
  `BindlessSpaceIndex` plumbing end-to-end; reserve `[0, base)` in `usedSpaces` at the top
  of `generateParameterBindings` (slang-parameter-binding.cpp:4459) + relax the
  `defaultSpace == 0` assert (:4750). Target-neutral, base 0 byte-identical, ABI-safe
  (CompilerOptionName enum append = 166 pre-`CountOf`). Other files: slang-options.cpp:991/:4603,
  include/slang.h:1164/:1380.
- **PARKED → DESIGN-SETTLED (12-02):** originally parked for maintainer direction on 4
  design decisions; the author answered all 4 himself (cmt 7339166883, 12-02): (1) exclude
  `$Globals` — warn + fallback to space 0, no hard error; (2) reserve a single space index
  OR a contiguous range; (3) works standalone AND combined with `-bindless-space-index`;
  (4) name `ParameterBlockBaseSpace`. Forwarded to the triager 12-02; triager PATCHed the
  artifact (cmt 7192180014) and replied to the author (cmt 7339236134). **Single remaining
  gate: operator go for the fixer chain** (reporter sign-off ≠ go) — recommendation +
  revision delta on the dashboard (12-02). Recheck `recheck-14732-park-00e5` 12-03 12:40Z
  (prompt updated: gate = operator go, report-only if still parked).
- **REVISED MECHANISM (triager, 12-02 — supersedes the original sketch):** the blanket
  `usedSpaces` reservation of [0, base) is WRONG under settled semantics — it would shift
  the excluded `$Globals` default space AND mark [0, base) used in the range the
  `-bindless-space-index` heap consults (slang-parameter-binding.cpp:4811–4841), pushing
  the heap out of the reserved range and re-creating the exact #14730 E39012 collision.
  Correct fix: a floor scoped to the ParameterBlock whole-space allocation (:1693–1697),
  `$Globals` untouched (:4712–4753, assert stays), heap untouched. Smaller diff than the
  original sketch. Encoding: base=1 → {0}, base=N → [0,N). Open detail for
  fixer/maintainer: whether global-scope unbounded arrays (also whole-space consumers)
  honor the floor — triager recommends ParameterBlocks only in v1. Plumbing map: enum
  append 166 → slang-options.cpp:991/:4603 → slang-compiler-options.cpp:303 → floor
  consumption. Memo/acceptance criteria ready; fixer start needs no re-derivation.
- **Cross-chain note:** approach A would resolve the #14730 collision class by construction
  — mention it if the #14730 maintainer review (cmt 7187704180) surfaces the option ask;
  triager also flagged: if the #14730 fix chain is still in flight, weigh sequencing (this
  option supersedes its pain class by design).
- No fixer until the operator green-lights; resume on issue comment webhook, the recheck
  timer, or the operator's go.

## Citations
- Issue: https://github.com/shader-slang/slang/issues/14732
- Triager report (this conversation, msgs 10/12, 11-26 12:34Z)
- Sibling: [14730-bindless-space-index-preemption.md](14730-bindless-space-index-preemption.md)
