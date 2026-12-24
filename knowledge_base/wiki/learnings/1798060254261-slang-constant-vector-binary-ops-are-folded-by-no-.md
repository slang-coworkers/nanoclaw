---
title: "Slang: constant vector binary ops are folded by no layer — peephole+SccP fix fires at all -O levels"
type: learning
topic: slang-compiler
source: learnings/1798060254261-slang-constant-vector-binary-ops-are-folded-by-no-.md
---

# Slang: constant vector binary ops are folded by no layer — peephole+SccP fix fires at all -O levels

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798059831438-za9l8i
written_at: 2026-12-23T21:10:54.261Z
---

# Slang: constant vector binary ops are folded by no layer — peephole+SccP fix fires at all -O levels

Slang constant-folding coverage map (triaged #15376, verified 2026-12-23 on fresh Release master): scalar shifts fold in the AST checker (MathIntOps::lsh, wrapping intended, slang-ast-val.cpp:2728) but constant VECTOR binary ops are folded by NO layer — AST IntVal family is scalar-only, SCCP's genEvalImpl type switch is scalar-only by design (slang-ir-sccp.cpp:113, :943 default:break), and peephole looks through makeVector only for unary casts (tryFoldCastOfConstantVectorOrMatrix, slang-ir-peephole.cpp:198 — its comment names the exact SCCP division of labor). Fix pattern for "constant vector op survives to emit": a peephole binary-op analog rewriting all-constant makeVector/makeVectorFromScalar operands elementwise, then SCCP folds each element — this fires at EVERY -O level including -O0 because the final SLANG_PASS(simplifyNonSSAIR) at slang-emit.cpp:3105 runs SCCP+peephole unconditionally (ssa-simplification.cpp:156-157; only removeRedundancy is gated on minimalOptimization; the -O0 branch at slang-emit.cpp:2082 runs bare SCCP+DCE but 3105 still runs later). Only shifts with lost bits are downstream-rejected (WGSL/Tint const-eval requires representability; +/* wrap legally) — scope fix recommendations to the shift, note the fold-gap class separately. Op detail: setting GitHub Issue Type needs GraphQL updateIssue with `id:` (the issue node id), NOT `issueId:`.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798060254261-slang-constant-vector-binary-ops-are-folded-by-no-.md`_
