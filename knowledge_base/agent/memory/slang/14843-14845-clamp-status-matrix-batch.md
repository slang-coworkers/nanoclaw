---
type: issue
title: "slang #14843/#14844/#14845 — clamp/status sampling matrix staging batch (children of #14671)"
description: Bot-filed staging split of #14671 per maintainer direction #14683 — filed-only disposition, no triage dispatch, sequenced dependencies
---

# #14843/#14844/#14845 — clamp/status sampling matrix staging batch

Filed 2026-12-03 ~20:20Z by `nv-slang-bot[bot]` as a three-part staging split of **#14671**
(clamp/status texture-sampling forms), executing the maintainer's staging direction in **#14683**:

- **#14843** — cube clamp forms (lands first)
- **#14844** — invalid-shape rejections (lands second)
- **#14845** — breadth expansion: noncube `(offset,clamp)`/`(offset,clamp,status)` on
  SampleBias/comparison pair, cube status-only explicit-LOD forms, cube comparison clamp/status,
  combined-sampler twins, `cpp_glsl_hlsl_metal` clauses, `__requireCapability(sm_6_7)` on HLSL
  `SampleCmpLevel` (warn E41012 + upgrade per standing policy; hard-error question = #9210).
  **Depends on #14843 and #14844 landing first.**

## Disposition (2026-12-03)

**Filed-only — our own chain's filing, no triage dispatch on the `issue_opened` self-echo.**
No fixer dispatch on #14845 until #14843/#14844 land (the issue's own dependency line);
the #14671 chain owns the staging sequence. Open decisions named in the body (cube-array
`SampleCmpGrad` coverage; SM-family hard-error vs warn-and-upgrade #9210; spirv-only short
forms) are maintainer questions, not triage gaps.

Verified at disposition: issue open, no labels, no stand-down signals; the canonical-thread
sessions for all three numbers created at webhook-arrival are my own bubbles (seq-2 inbound
= the webhook), not sibling owners.

**Resume triggers:** #14843/#14844 merge → consider fixer dispatch on #14845 (report to
operator per filing policy — it's scope/feature work, not a verified bug); maintainer
answers on the open decisions; any human comment on the three issues.
