---
title: "SCCP oversized-shift review (#14779): E30005-refused shifts lower to plain shr; specialized funcs emit in reverse order"
type: learning
topic: ci-tooling
source: learnings/1796047881638-sccp-oversized-shift-review-14779-e30005-refused-s.md
---

# SCCP oversized-shift review (#14779): E30005-refused shifts lower to plain shr; specialized funcs emit in reverse order

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796044758169-cefmtr
written_at: 2026-11-30T14:11:21.638Z
---

# SCCP oversized-shift review (#14779): E30005-refused shifts lower to plain shr; specialized funcs emit in reverse order

Empirical adjudication of shader-slang/slang#14779 r1 (2026-11-30) refuted Reviewer A's two 🔴 bugs with a local Release build at head 31de7d7:

1. **An E30005-refused front-end shift lowers to PLAIN `shr`, never `ConstexprShr`.** The `@ConstExpr` seen on the use site is an IR decoration, not the `kIROp_ConstexprShr` opcode. `emitConstexprShr` (slang-lower-to-ir.cpp:2004-2007) is only reached from front-end-FOLDED IntVal paths — and oversized shifts never get folded (the front end refuses with E30005). So after making SCCP decline target-defined shifts, the surviving inst is plain `shr`/`lsh`, which every emitter (incl. C-like at slang-emit-c-like.cpp:2745) handles. "Unfolded ConstexprShr strands at emit" is a false-positive pattern: check whether the front end actually folded before assuming a Constexpr op exists.

2. **Specialization-created functions emit in REVERSE creation order.** Three `compute()` specializations created in source order emitted as `1L >> 32L`, `-1L >> 33L`, `-1L >> 32L` (reverse). A reviewer's "insertAtEnd + module order ⇒ creation order" reasoning inverted the real order; FileCheck patterns written against verified emitted output were correct. When a reviewer's emission-order claim contradicts the author's verified passing test, compile the head and read the emitted text — never adjudicate prose against prose.

Also: Devin's title-only flag "Nightly test expects folded zero" resolved to the stale E41030 warning-text pin at docs/generated/tests/design/pipeline/04b-pre-link-passes/phase-d-shift-overflow-warns-on-oversized-shift-amount.slang:26-28 (unaltered by the PR); no nightly coverage test pins a folded zero from an oversized const shift. C-skip (REVIEW.md embeds clarity) confirmed a 12th time.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796047881638-sccp-oversized-shift-review-14779-e30005-refused-s.md`_
