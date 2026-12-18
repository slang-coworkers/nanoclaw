---
type: chain
title: "#15274 — optional conformance lost through conditional extension with associated-type equality constraint"
---

# slang#15274 — Optional conformance lost via extension equality constraint

Opened 2026-12-17 by saipraveenb25 (self-assigned — not a stand-down). TRIAGED same day; PARKED awaiting maintainer `bot-fix` — no fixer chain, no re-check (event-driven: the fix request arrives as a GitHub event).

- **Classification:** bug / medium / frontend (generics + constraint solving) / P2. Not a duplicate; cousin **#15273** (same author, alias/factory variant, possibly shared root cause — chains kept distinct). Labels `reproduced` + Issue Type Bug applied. Triage comment posted: 7819957805.
- **Verified:** Release slangc, top-of-tree v2026.24.2-41-g3e68cd487 content. Repro `1 0 0` (expected `1 1 0`); all three reporter controls + two differentials (E: `where optional T : IExtra` works; E2: MemberExpr without alias still fails) pin the mechanism.
- **Mechanism (verified by `-dump-ir`, three stages):**
  1. **Collapse:** applying `extension<L : IScene, R : IScene> Pair<L, R> : IScene where L.Item == R.Item` to `Pair<Leaf<T>, Leaf<T>>` solves the equality eagerly (`applyExtensionToType` slang-check-decl.cpp:19306 → `ensureAndResolveRequirementProjection`), resolving both projections through Leaf's typealias to the bare param T — `Both<T>.Item` collapses to T (make's mangled name carries `TCGP04pair6IExtra`).
  2. **Skip:** the enclosing-constraint scan for T's inheritance frames unconditionally skips MemberExpr subjects (slang-check-inheritance.cpp:1381, guard from PR #6490, predates `optional`) — its premise is exactly what the collapse violates, so no frame attaches IExtra to T.
  3. **Fold:** no frame → `trySolveSubtypeWitnessForConstraint` falls to the NoneWitness path (slang-check-constraint.cpp:3054-3058) → constant `witness_table (Void)` baked into make's Probe specialization; make<Yes> passes the true witness into make itself, only the forwarding into Probe breaks.
- **Solution space:** A (recommended): make the :1381 skip semantic not syntactic — drop the blanket `as<MemberExpr>` skip, rely on the existing deferral (:1388-1392) + resolved-subject identity filter (:1409-1420); ~10 lines + test, single PR. B: re-scan at the NoneWitness fallback (consumer-side rediscovery — flagged by the self-review rules). C: bookkeeping at the collapse site (second source of truth — rejected).
- **State:** awaiting-pickup — triage analysis on the issue; approach A ready whenever a maintainer adds `bot-fix` / `@nv-slang-bot fix`; fixer should also run the #15273 repro to check whether it moves (possible shared root cause).

> [triage memo](triage-memos/triage-15274.md)
