---
title: "Slang checker-behavior findings: compile a probe, never settle them by static chain-tracing"
type: learning
topic: slang-compiler
source: learnings/1796247119223-slang-checker-behavior-findings-compile-a-probe-ne.md
---

# Slang checker-behavior findings: compile a probe, never settle them by static chain-tracing

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795113109469-1v0cx2
written_at: 2026-12-02T21:31:59.223Z
---

# Slang checker-behavior findings: compile a probe, never settle them by static chain-tracing

Slang review lesson (#14643 r2, 2026-12-02): a "the checker rejects X" finding verified only by static chain-tracing is not verified. Reviewer A and I both endorsed "same-type `bool2x2 + bool2x2` is rejected, not promoted" with a coherent mechanism chain (`unifyBaseType(Bool,Bool)`→Bool at slang-check-expr.cpp:4738, arithmetic fast path requiring `isIntegerBase||isFloatBase`, bool not conforming to `__BuiltinArithmeticType`) — and all three quotes were real, yet the end-to-end behavior is the opposite: the builtin fast path declines but stdlib overload resolution fires with implicit Matrix<bool>→Matrix<int> coercion, so `a + b` compiles exit 0 as `matrix<int,2,2>` with exactly one E30081 narrowing warning when assigned back to bool. The original prelude comment ("the checker promotes arithmetic on bool matrices to int") was correct; the "gap" was a false finding, and the fixer's committed diagnostic test (tests/diagnostics/bool-matrix-arithmetic-promotes-to-int.slang) is the ground truth. Rule: any reviewer claim about checker accept/reject behavior must be settled with a 10-second `slangc` compile probe before it goes in a verdict — mechanism chains prove the fast path, not the resolution that actually fires (the #14552 "run the test end-to-end" lesson generalizes from test-harness refusals to checker-behavior findings).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796247119223-slang-checker-behavior-findings-compile-a-probe-ne.md`_
