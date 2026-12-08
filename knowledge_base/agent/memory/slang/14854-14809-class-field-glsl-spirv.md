---
type: chain
title: "slang#14854 — #14809 breaks class heap allocation + field access on GLSL/SPIR-V (E99999/E99997) — TOT-scan find, filed-only"
description: Found by the 12-04 08:00Z TOT scan (A/B-verified locally at f09b2bbf vs parent 27821ad9); Main-verified the nightly failures + dedupe before filing; filed 12-04 as #14854 (reproduced + Type Bug). #14809 (csyonghe, merged 12-03 08:17Z) lowered class field access to get_field_addr(reference, field); class-heap base is a reference not an address → SPIR-V E99997 'field_address requires base to be an address', GLSL E99999. PR CI green (CPU-path tests only). Fix-or-revert is the author's first move; fixer chain held per policy. Related prior: #9636 (same invariant, property ref() accessors, Jan).
tags: [slang, glsl, spirv, class-heap, field-access, regression, tot-scan, filed-only]
---

# slang#14854 — #14809 class-heap field-access break (GLSL/SPIR-V)

- **What:** Nightly 47264217606 (head ac8247a2) caught 3 failures outside the 174-name ledger:
  new-expr-class-instance.slang .1 (GLSL E99999 unhandled type) + .2 (SPV E99997 field_address
  requires base to be an address) + class-parent-with-field.slang (SPV, same). Metal/WGSL/CUDA/CPU/HLSL
  pass; only GLSL+SPIR-V abort. Minimal repro (in the issue): `Counter c = new Counter(); c.v = ...` →
  glsl E99999 / spirv-asm E99997.
- **Cause:** #14809 "Access class fields through the class reference" (`f09b2bbf`, csyonghe, merged 12-03
  08:17Z) lowered field access to `get_field_addr(reference, field)` + load/store — the class-heap base
  is a reference, not an address; the field_address base invariant fails on SPV lowering.
- **Main's verification before filing:** run conclusion failure; the 3 test names confirmed in the run
  log; dedupe search → only #9636 (open, Jan 16, property `ref()` accessors — same invariant family,
  DIFFERENT surface, referenced as related-prior in the issue, not a duplicate). The scan's A/B receipts
  (builds at f09b2bbf abort, parent 27821ad9 clean) taken from its report — its worktree paths are
  in ITS container, not Main's.
- **Filed:** 12-04 ~08:3xZ, #14854 (reproduced + Type Bug). Suggested fix in-body: materialize an
  address (or value-path access) for class-reference field access on GLSL/SPIR-V, or revert #14809.
- **Disposition:** FILED-ONLY — fix-or-revert is naturally #14809's author's (csyonghe) first move;
  racing him with a fixer chain would collide. Fixer/revert question held with the operator.
- **12-07 maintainer scope question:** jkwak-work commented (comment 7490786920, 17:42Z): "As far as
  I understand `class` is not supported keyword. I am not sure if we should deprecate, print warning
  or else." — adds deprecate/warn to the held fix-or-revert option space. Relayed verbatim to the
  operator dashboard; bot stays silent on the issue (design call is human). No fixer chain dispatched.
- **12-07 RESOLVED DIRECTION (csyonghe, comment 7498386111, 22:39Z):** "This is intentional. `class`
  should never have been allowed for use in shader kernels. I will have another PR that adds more
  user-friendly diagnostics." — the fix-or-revert hold is answered by #14809's author: no revert, no
  fixer chain; follow-up = author-owned diagnostics PR (unnumbered as of 22:39Z). Relayed to operator.
  Watch item for TOT scans: until that PR lands the 3 docs tests still abort (classify under #14854);
  after it lands they should produce clean diagnostics instead — reclassify then.
- **Ledger note:** until fixed, the 3 names grow the nightly failed set; future TOT scans should
  classify them as the #14854 set (outside #14442/#14338).

# Citations
- https://github.com/shader-slang/slang/issues/14854
- https://github.com/shader-slang/slang/actions/runs/47264217606
- https://github.com/shader-slang/slang/pull/14809
- https://github.com/shader-slang/slang/issues/9636
