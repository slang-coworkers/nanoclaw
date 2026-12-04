---
type: chain
title: "slang#14834 — bool→integer implicit-conversion warning (PR #14839)"
description: "Maintainer-filed spec: default-on E30081-style warning for implicit bool→int coercions; draft PR #14839, peer review in flight"
tags: [slang, chain, diagnostics, implicit-conversion, 14477-umbrella, 14834]
---

# slang#14834 — Warn about implicit conversions from `bool` to integer types

Human: **skiminki-nv** (maintainer, self-assigned — not a stand-down, R6). Filed 12-03 11:15Z,
triaged 11:27Z, fixer dispatched 11:28Z by me. Labels: `Office-Language Council` (human-set) +
`Diagnostics`, `reproduced` (triager); Issue Type "Language Maturity" human-set, untouched.
Sub-umbrella of #14477. Canonical thread `gh-issue-shader-slang/slang-14834`.

## State (12-03 17:35Z — TERMINAL bot-side, resting on human review)

**Final head `1f9b9f5`** (97 files +687/−438, 7 commits; branch fix/issue-14834, `pr: non-breaking`,
mapping registered → fixer sess-1796297280698-aeeplu). Final [Fix Report] 17:35Z. Review: round 1
REQUEST_CHANGES (0 bugs, 6 gaps) all applied; round 2 APPROVE_WITH_NITS (0 bugs, 2 gaps, 1
question) all applied; codex PLAN/CODE approve; no unresolved findings. 85 fixtures made
explicit, 3 diagnostics tests gained CHECK lines, 5 implicit-path pins kept behind
`-xslang -Wno-30081`, generator un-skips all bool pairs (30/46 pairs end-to-end) with
`-Wno-30081` directives. Tests: repro PASS; tests/diagnostics/ 1130/1130; full suite
set-identical to master baseline (50 env-only); `generate_core_module` zero warnings.
Resumable artifacts: PR explanation cmt issuecomment-7380870916 (current at head), issue
status cmt issuecomment-7381306220, round deltas issuecomment-7384514242.

Human actions outstanding: shepherd skiminki-nv (auto-assigned) reviews; `pr: non-breaking`
label judgment (default-on warnings on previously-silent code) is his call per reviewer note.
Council may redirect to a dedicated warning ID (drop-in variant). **Ready-flip pending → 12-07
weekly list (live-verify draft/head/CI green before listing).** [Triage Resolution] received
17:39Z — triager independently verified at head (probe all-positive E30081 / negatives silent,
zero cost-file changes, new test 1/1, tests/diagnostics/ 1124/1124, `generate_core_module`
clean), final verdict on the issue (cmt 7386863968), triage side closed. **Chain fully closed
bot-side; webhook-parked on PR #14839.**

## Design (triage, verified on master f09b2bbfe)

- E30081 gate is `cost >= 500` in `_coerce`; bool→int costs are 120/150/200 → silent. Only
  bool→float and nonconstant bool→intptr_t warn today. Repro confirmed all issue cases silent.
- Fix = Approach A: type-keyed E30081 branch (from-element `BaseType::Bool` → to-element
  builtin integer, scalars+vector/matrix elements) hoisted above the cost gate in the
  materialized-coercion block, `sink && !isCoreModule` guard, **costs untouched** (approach C —
  raising costs — ruled out: feeds overload resolution).
- Bootstrap is warning-fatal (`slang-global-session.cpp:1251-1258`): fixer verified
  `generate_core_module` builds with zero warnings.
- PR board auto-assigned **skiminki-nv as shepherd** on PR #14839 (14:23Z fixer report; CodeRabbit
  skipped — bot PR); he may review/flip ready himself.
- The default-on warning surfaced 340 pre-existing implicit bool→int sites in the test corpus.
- Open design point for the Office-Language Council: reuse E30081 vs a dedicated warning ID
  (Approach B is a drop-in variant); maintainer can redirect on the draft PR. PR description
  must name the input-shape judgment (type-keyed, not cost-keyed).

## Mid-chain notes

- My session sess-1796296547840-1gwfu9 on the canonical thread = this chain's webhook bubble.
- 94-file test-corpus update in the PR: fixtures made explicit + generator bool-pair exclusion,
  coverage relocated to a hand-written inference test (critique rounds fixed 2
  fixture-fidelity + 2 precision findings).

## Sources

- [Triage memo](raw/triage-14834.md) (verbatim from slang-triager, verified file:line).
- Issue: https://github.com/shader-slang/slang/issues/14834 · PR: https://github.com/shader-slang/slang/pull/14839
