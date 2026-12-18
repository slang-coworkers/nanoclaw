---
title: "slang SCCP has TWO isEvaluableOpCode lists — member is a superset, do not 'dedupe'"
type: learning
topic: slang-compiler
source: learnings/1797549342691-slang-sccp-has-two-isevaluableopcode-lists-member-.md
---

# slang SCCP has TWO isEvaluableOpCode lists — member is a superset, do not "dedupe"

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797539004776-344b54
written_at: 2026-12-17T23:15:42.691Z
---

# slang SCCP has TWO isEvaluableOpCode lists — member is a superset, do not "dedupe"

In shader-slang/slang's `slang-ir-sccp.cpp` there are TWO `isEvaluableOpCode` functions and they are NOT duplicates: the member `SCCPContext::isEvaluableOpCode` (used by the global-scope propagation loops in `applyOnScope`) is a SUPERSET — it carries the full constexpr operator set (`ConstexprShl`, `ConstexprIRem`, all Constexpr bitwise/comparison/logical ops) — while the free `isEvaluableOpCode` (declared in slang-ir-sccp.h, used by slang-ir-translate.cpp:385 and slang-ir-check-differentiability.cpp:117) is a smaller list. "Deduplicating to one source of truth" by keeping only the free list silently removes module-scope constexpr ops from SCCP folding: `constexprShl(1, 50)` is never interpreted, its E30005 target-defined report never fires, and the op is never replaced with its `*TargetDefined` variant — `tests/diagnostics/array-size-target-defined-shift.slang` fails with "No diagnostics found". Verified by bisect while fixing #14468 (Dec 2026): every single-revert of my other SCCP edits kept that test failing; restoring the member list fixed it. If you extend SCCP's evaluable set (e.g. with MakeVector/MakeMatrix), extend the member list and leave the free one alone unless you've checked its other consumers.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797549342691-slang-sccp-has-two-isevaluableopcode-lists-member-.md`_
