---
type: reference
title: "slang#14468 — SCCP composite constant folding: verified design, code sites, and PR stack"
description: Technical design for vector/matrix constant folding in SCCP (Approach A — make-tree lattice values, component-wise evaluation, zero-divisor E30002 sweep) with verified code sites, IR representation constraints, durable IR-semantics finds, and the delivered 3-PR stack #15294/#15295/#15296.
tags: [slang, sccp, constant-folding, vector, matrix, optimization, reference]
---

# SCCP composite constant folding — design and verified facts

Distilled from the [[14468-sccp-vector-matrix-constant-folding]] chain (jkwak-work's option-B proposal out of #14330). This page holds the durable technical knowledge; the chain record holds status and history.

## The gap (triager-verified on master, 11-16)

SCCP's fold gate rejects any non-scalar constant result: the check at `slang-ir-sccp.cpp:~1026` admits only scalars, so vector/matrix arithmetic on all-constant operands never folds. Four evaluators hold latent unguarded `as<IRConstant>` derefs, shielded only by that closed gate and therefore **must be null-guarded before the gate opens**:

- `evalCast` (:337), `evalComparisonImpl` (:574), `evalBitCast` (:875), `evalSelect` (:954).
- Zero-divisor diagnostics (`evalDiv`/`evalRem`, :1070–1111) are scalar-only via `isIntegralType`.

## Approach A — composite lattice values as make trees

The chosen and confirmed design (jkwak-work 12-17: "support the constant folding for vector types like how scalar types do"):

- **Do NOT introduce a vector-valued IRConstant.** `IRConstant::ValueUnion` (slang-ir.h:1067–1080) is scalar-only by construction; widening it is the #12263-risk path jkwak-work's own issue body warned about. Folded composite results stay **makeVector/makeMatrix trees of element literals** — emitters already handle those trees.
- `getLatticeVal` recognizes all-constant makeVector/makeMatrix trees (the aggregate TODO at :263–274 was exactly this work) → the gate admits vector/matrix result types → folds run **component-wise through the existing scalar evaluators** (no parallel evaluator set).
- Zero-divisor diagnostics extend component-wise and deferred: runtime dividends get a **convergence-phase sweep over executed blocks**, recognizing splat/row-form divisors in both fold and diagnostic; dead blocks and loop-carried shapes stay silent (no false positives).
- `tryConstantFoldInst` (:2008) reuse means peephole / specialize / translate inherit the folds.
- Correction to the issue body's claim list: SCCP identity peepholes are **not** in sccp — they live in slang-ir-peephole.cpp:217–265 and are immaterial to this work.

## Durable IR-semantics finds (from the fix + 6 review rounds)

- **Member vs free `isEvaluableOpCode` are different lists** — the member list is a superset; unifying them killed module-scope constexpr reporting (caught by the array-size target-defined-shift battery). Keep both.
- **IR `mul` on matrices is only the component-wise `*`** — the `mul()` intrinsic lowers to a call, not IR mul.
- **Worklist churn**: naive re-folding of a 24-link make-tree chain cost 77.5 s; **idempotent make-tree reuse** (re-visiting an operand returns the same lattice value) collapses it to ~0.26–0.28 s flat.
- **Computed-zero splats**: the zero search must read the divisor's **lattice value, not its operand instruction** — `int2(7,9)/int2(1-1)` and its `%`/runtime-dividend forms then report E30002 instead of hitting the undefined-result assert.
- **Battery accounting**: FileCheck subtests are locally ignored (binary absent) — a "967/967" local run silently excludes pinned-emission subtests; state what any pass count covers.

## Delivered stack (FIXED 12-18, reviewer-APPROVED round 6)

| PR | final head | content | size |
|----|-----------|---------|------|
| #15294 | `00ce06a04` | lattice foundation: constant make trees (incl. FromScalar splats) as lattice constants with map-precedence monotonicity; five evaluator null-guards; result-type threading | 2 files +195/−39 |
| #15295 | `048b74b2f` | component-wise arithmetic/bit/shift folding, idempotent re-evaluation, folded-emission test pins | 4 files +296/−22 |
| #15296 | `34699ebc0` | div/rem + logical + comparisons + select; convergence-phase zero-divisor E30002 sweep (flat, splat literal, splat computed, scalar broadcast, row-wise, matrix splat, runtime dividend shapes); carries `Fixes #14468` | 3 files +521/−49 |

Total 6 files, +978/−76 (slang-ir-sccp.cpp +621/−58; tests +357/−18); repro tests pass (33 in-order IR CHECKs + cpu COMPARE_COMPUTE, 12 diagnostic pins, bitcast-guard test). Composite **casts stay unfolded** per the stated Limits (#13444 boundary). Explanation comments live at each PR head on GitHub (the local HTML artifact copy in `/workspace/inbox/a2a-1797549287461-ctne43/` is transient).
