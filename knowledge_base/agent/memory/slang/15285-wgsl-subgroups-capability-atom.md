---
type: triage
---
# Triage: shader-slang/slang#15285 — WGSL capability atom for subgroups (host can withhold wave ops)
Date: 2026-12-17 | feature-request | medium | P2 | frontend (capability system, slang-capabilities.capdef) | parked on maintainer direction

## Ask
WebGPU `subgroups` is an optional device feature, but every subgroup capability alias carries a
bare `wgsl` arm (capdef:2611-2706), so `-target wgsl` vacuously satisfies all wave-op
requirements; capability joins are add-only, so a host (slang-rhi pattern: one
`CompilerOptionName::Capability` per device capability) has no atom to withhold. Program
compiles → fails later in the WebGPU implementation on `enable subgroups;`. Origin:
slang-rhi#1040 concluded the check belongs in the compiler. Author (albertrodriguezclo)
offered to implement once direction is clear. Related: #14383 (SV_Wave* emit
`@builtin(subgroup_*)` without `enable subgroups;`).

## Triager findings (verified repro on build 2026.13.1-50-g3649fb982; author verified on master c99061e6da)
- `WaveActiveSum` compiles to `enable subgroups;` + `subgroupAdd`, exit 0, even with
  `-capability wgsl -restrictive-capability-check`.
- After swapping `| wgsl` → `| wgsl_subgroups`, a withheld requirement is
  compatible-but-not-implied (slang-capability.cpp:618-643) → lands in the implicit-upgrade
  path gated on explicit capability/profile request (slang-check-shader.cpp:2012-2015)
  ⇒ bare `-target wgsl` stays silent (the non-breaking option falls out automatically);
  capability-declaring hosts get warned → hard error with restrictive check.

## Solution space (triager memo, posted as issue comment 7822505353)
- **A (recommended):** author's proposal — `def wgsl_subgroups : wgsl;` + swap the 9 subgroup
  aliases + gate SV_Wave* builtins. ~40-60 lines, non-breaking. Touchpoints:
  capdef:2611-2706 (append new def; regen a4-02 doc), hlsl.meta.slang:12-16,
  slang-ir-legalize-varying-params.cpp:5369-5395 (shares touchpoint with #14383).
- **B:** A + un-gate the implicit-upgrade diagnostic for undeclared targets (hard opt-in,
  matches WebGPU) — checker policy change with cross-target blast radius.
- **C:** host-side text validation — ruled out upstream in slang-rhi#1040.

## State
**PARKED for direction 12-17**: the backward-compat call (bare `-target wgsl` keeps silent
subgroups vs hard opt-in) belongs to the capabilities owner. Triage 5-bullet posted on the
issue (cmt 7822505353) with the cost-asymmetry finding that may shrink the decision.
No fixer dispatch (no fix request; scope/feature ask). Triager scheduled a one-shot
re-check. Issue Type set to Feature. 👀 + dispatch: my webhook session, canonical thread.
