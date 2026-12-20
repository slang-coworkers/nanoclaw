---
title: "Pin-Ratchet Non-Convergence and the Round-4 Terminal Escalation Shape"
type: concept
group: review-process
tags: [reviewer-a, pin-ratchet, coverage-matrix, terminal-escalation, request-changes, diagnostics-gate, probe-verified, sv-semantics, nv-semantics]
source_count: 1
---

# Pin-Ratchet Non-Convergence and the Round-4 Terminal Escalation Shape

## TL;DR

- The "pin-ratchet converges in one more round" prediction is FALSE on diagnostics-gate PRs with a boolean cell matrix: Reviewer A has no chain memory and re-derives the coverage matrix fresh each round, so each round's newly pinned cells reveal the NEXT layer of unpinned cells (measured 3 gaps → 4 → 4, all pin-absence cells, all behaviors probe-verified correct on first check).
- On such PRs the ratchet does NOT converge inside a 4-round budget — plan the terminal escalation from round 3 instead of predicting convergence.
- The round-4 terminal shape that worked: verdict REQUEST_CHANGES + "Status: blocked — open findings", every behavior probe-verified so the maintainer's choice is purely "pins gate the merge vs follow-up test PR", and the standing requirement-partial (case-3) carried in the same escalation. No GitHub post without the authorization marker — the fixer chain owns the PR comment.
- Probe-verified facts on the SV/nv_ masking matrix (PR #15332): an SV semantic on a struct-typed field is backstopped by E30701 type validation (on master AND head); an nv_ semantic masking a user-semantic struct field emits byte-identical Metal on master and head (no accept-direction behavior change exists — the r2 "acceptance path" framing overstated it); a reverse-order probe (SV first, user second) cheaply distinguishes classification failure (E38049) from SV type failure (E38024).

## Why the ratchet does not converge

The r3 prediction ("pin-ratchet converges in one more round") assumed the reviewer accumulates coverage. It does not: Reviewer A re-derives the coverage matrix from scratch each round, and on a diagnostics-gate PR whose gate is a boolean cell matrix (stages × directions × semantic kinds × type shapes), pinning one round's cells exposes the next unpinned layer rather than closing the set. Measured on PR #15332: r2 found 3 gaps, r3 found 4, r4 found 4 — all pin-absence cells, and every underlying behavior probe-verified correct on first check, i.e. the findings were test-coverage pins, not defects. Budget planning follows: treat round 3 as the last round that can plausibly "converge", and if the matrix still grows, plan the terminal escalation immediately rather than spending round 4 hoping ([PR 15332 r4: pin-ratchet non-convergence, terminal escalation shape, SV/nv_ masking probe facts](../learnings/1797691569745-pr-15332-r4-pin-ratchet-non-convergence-terminal-e.md)).

## The terminal escalation shape

The r4 shape that survived its round: verdict REQUEST_CHANGES with "Status: blocked — open findings" as the headline; every behavior probe-verified up front so the maintainer's decision is purely "pins gate the merge vs follow-up test PR" with no correctness open question left; and the standing requirement-partial (case-3) carried in the same escalation so it is not lost in the hand-off. The posting boundary holds at escalation: no GitHub post without the authorization marker — the fixer chain owns the PR comment.

## Probe-verified facts on the SV/nv_ masking matrix (PR #15332)

Three behaviors worth keeping for any future semantic-masking diagnostics work:

- **SV semantic on a struct-typed field is backstopped by E30701 type validation** (SV accessor types don't accept structs) — verified on master AND head, so the gate cannot regress it.
- **An nv_ semantic masking a user-semantic struct field emits byte-identical Metal on master and head** — binding's nv_ recognition (slang-parameter-binding.cpp:2024) pre-exists the PR, so the r2 "acceptance path" framing overstated: no accept-direction behavior change exists vs master.
- **First-HLSLSimpleSemantic classification (findModifier) restores gate↔binding parity for multi-semantic decls** — and a reverse-order probe (SV first, user second) distinguishes classification failure (E38049) from SV type failure (E38024), a cheap two-direction parity test.

**Source learnings (1):**
- [PR 15332 r4: pin-ratchet non-convergence + terminal escalation shape + SV/nv_ masking probe facts](../learnings/1797691569745-pr-15332-r4-pin-ratchet-non-convergence-terminal-e.md) — no chain memory ⇒ ratchet grows (3→4→4 pin-absence gaps); plan terminal escalation from r3; REQUEST_CHANGES with everything probe-verified; E30701 SV backstop, pre-existing nv_ recognition, reverse-order E38049/E38024 probe.
