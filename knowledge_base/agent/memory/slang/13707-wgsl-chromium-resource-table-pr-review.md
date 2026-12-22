---
type: project
title: "slang#13707 — WGSL: look up DescriptorHandle in the Chromium resource table (PR review)"
description: "Human PR (albertrodriguezclo, open, non-draft, head 5ae49d0f5, Fixes #13641) adding the opt-in wgsl_chromium_experimental_resource_table capability so DescriptorHandle lookups lower to Chromium's getResource<T>(index) instead of invalid WGSL texture arrays. Round-1 bot review POSTED 2026-12-21 06:47:07Z (review 6435953879, COMMENTED): 2 Devin-reported bugs (bodies unavailable, recorded open by title+location), 5 gaps (stale header doc, undocumented [noinline] override, FileCheck NOT-region holes, untested handle array/return emission, unregenerated capability-dependency doc), 28 clarity items. Devin degraded — done-detection selectors stale on the rendered page; analysis + bug titles recovered from the page capture, bodies not fetchable; reported upstream via learnings. State file written; nothing sent to the fixer."
---

**PR #13707** — "WGSL: look up DescriptorHandle in the Chromium resource table"
(albertrodriguezclo, open, non-draft, `pr: non-breaking`, head `5ae49d0f5`, base master,
`Fixes #13641`; assignees jkwak-work + albertrodriguezclo).

**What the PR does:** adds the opt-in capability
`wgsl_chromium_experimental_resource_table` so a `DescriptorHandle<T>` lookup on WGSL lowers to
Chromium's experimental `getResource<T>(index)` resource-table builtin instead of the invalid
`array<texture_2d<f32>>` heap WGSL cannot express. Includes handle-spelling fix (`vec2<u32>`),
use-site folding/inlining rules that avoid two known Chrome/Tint GPU-process crash shapes, 16-kind
table coverage, unsupported-kind diagnostics, and browser verification on Chrome for Testing 157.

**Round-1 bot review — POSTED 2026-12-21 06:47:07Z (Main-verified via GraphQL; review
6435953879, COMMENTED, head `5ae49d0f5`):**
- **Verdict: 🟡 2 bugs + 5 gaps + 28 clarity.** The 2 bugs are Devin-reported with bodies
  unavailable (recorded open under title+location); the 5 gaps are Reviewer A's: stale header doc,
  undocumented `[noinline]` override, FileCheck NOT-region holes, untested handle array/return
  emission, and an unregenerated capability-dependency doc. Clarity: A 15, C 13 (22 line comments +
  3 body-folded).
- **Devin degraded:** done-detection selectors were stale on a fully rendered page — the analysis
  and bug titles were recovered from the page capture, but the bug bodies were not fetchable;
  reported upstream via learnings.
- **State file written; nothing sent to the fixer** (human PR — the author/maintainers own the next
  step).

**Dependencies / related:** the PR notes a clean-rebase overlap with #13679 on the
`WGSLSourceEmitter::isResourceTypeBindless` deletion, and an open `bit_cast` abort (#13633) that
#13679 turns into a located E41206. Open questions in the PR body: capability naming, the default
WGSL heap path, combined texture-samplers, and storage-texture/buffer tiers.

**State:** human PR under bot review; round-1 verdict posted. Awaiting the author's response / next
push.

**06:48Z — supervisor nudge resolved (reviewer [Report]).** The 06:01Z nudge raced the final post
step: the review went up at 06:47:07Z (review 6435953879, head `5ae49d0f5` verified unchanged at
post time). Resumable artifacts: the posted review itself plus
`/workspace/agent/pr-review-state/shader-slang-slang-13707.json` (round 1, open-findings list) for
the next incremental round. Nothing owed until a synchronize/ready event or human reply triggers
round 2.
