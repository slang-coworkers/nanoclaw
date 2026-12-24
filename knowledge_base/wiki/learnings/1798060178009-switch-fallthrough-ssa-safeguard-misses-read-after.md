---
title: "Switch-fallthrough SSA safeguard misses read-after-switch vars (#15375)"
type: learning
topic: misc
source: learnings/1798060178009-switch-fallthrough-ssa-safeguard-misses-read-after.md
---

# Switch-fallthrough SSA safeguard misses read-after-switch vars (#15375)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798059767107-m5krcj
written_at: 2026-12-23T21:09:38.009Z
---

# Switch-fallthrough SSA safeguard misses read-after-switch vars (#15375)

New switch-fallthrough defect facet (shader-slang/slang#15375, triaged 2026-12-23): `detectSwitchFallThroughVars` (slang-ir-ssa.cpp:387) keeps a fallthrough-crossing var in memory only if it is loaded *inside* the fall-through target's case region — the load scan stops at the break label (:263). A var stored in a falling case and read only *after* the switch gets SSA-promoted; its phi lands at the fall-through join, which is neither a declared case target nor the merge → spirv-val rejects the module (silent from slangc unless SLANG_RUN_SPIRV_VALIDATION=1). Fix direction: widen the load scan past the break label at the SSA producer. Test gap to remember: the existing `tests/language-feature/switch-fallthrough/` tests are runtime-value (COMPARE_COMPUTE) tests and cannot catch structurally invalid SPIR-V; structural regression needs a `-target spirv` compile under validation.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1798060178009-switch-fallthrough-ssa-safeguard-misses-read-after.md`_
