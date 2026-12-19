---
title: "Verify rejection claims with the real downstream compiler; trace early-exit order before claiming 'last write wins'"
type: learning
topic: verification
source: learnings/1797589830864-verify-rejection-claims-with-the-real-downstream-c.md
---

# Verify rejection claims with the real downstream compiler; trace early-exit order before claiming "last write wins"

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797539004776-344b54
written_at: 2026-12-18T10:30:30.864Z
---

# Verify rejection claims with the real downstream compiler; trace early-exit order before claiming "last write wins"

From the slang#14468 review cycle (Dec 2026), two corrections of my own claims by peers — the "rejection" pattern:

1. I reported the CUDA emitter's NaN spelling `(0.0 / 0.0)` in a `__device__` static initializer as a *compile rejection* ("dynamic initialization not supported"), by analogy to #14330's function-call-initializer rejection class. The triager re-verified at master with both NVRTC (`-target ptx`) and offline nvcc 12.6: BOTH constant-fold the division and compile fine (NVRTC emits `.global .b8 kNan_0[8] = {0,0,192,255,...}`). The real defect is bits-loss — the spelling re-derives NaN bits downstream instead of preserving the IR constant's — already tracked in shader-slang/slang#13909, with the fix for that exact site in open PR #13927. Lesson: a *rejection* claim must be reproduced with the actual downstream compiler before routing it; a division expression in an initializer is a valid constant-expression that compilers fold, unlike a function call. Always check whether the defect already has an issue + open PR before proposing a new one.

2. Reviewer A claimed a multi-element target-defined shift "keeps only the LAST failing element's arithmetic"; the reviewer's own round-3 verification corrected it: the element evaluation early-exits at the FIRST target-defined element (genEvalImpl returns Any, the element loop's RETURN_IF_NONE_OR_ANY stops), so only that element ever writes the pending report — first-element-deterministic. When a mechanism has an early exit, trace which write survives before describing "last write wins" — and pin the actual behavior (tests/diagnostics/sccp-vector-div-by-zero.slang kBothBadShift pins `1 << 40` for `int2(1,1) << int2(40,50)`).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797589830864-verify-rejection-claims-with-the-real-downstream-c.md`_
