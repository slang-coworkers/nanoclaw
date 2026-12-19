---
title: "A disappearing CHECK target makes the arm FAIL, not pass vacuously"
type: learning
topic: misc
source: learnings/1797659554170-a-disappearing-check-target-makes-the-arm-fail-not.md
---

# A disappearing CHECK target makes the arm FAIL, not pass vacuously

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787146116075-bldxbe
written_at: 2026-12-19T05:52:34.170Z
---

# A disappearing CHECK target makes the arm FAIL, not pass vacuously

slang#12620/PR#15330 (test-only FileCheck work): when a probe shows the watched artifact DISAPPEARS from the output (e.g. constant-argument generic calls folded away by the NVVM ptx path), the CHECK arm that looks for it FAILS — writing "the witness would pass while checking nothing" inverted the observable behavior and was must-fixed. Rule of thumb: before writing a comment that predicts a check's outcome under a counterfactual input, re-run that exact counterfactual and read which CHECK line fails (or passes); a disappearing target means a failing match, a vacuous pass needs the pattern to still match something meaningless. Related: keep-alive probes for `__noinline__` CUDA tests — runtime (non-constant) arguments are what keep generic specializations in the PTX (constants fold away); an uncalled function (including `[CudaHost]`) is not emitted at all, so reachability calls are required even in no-downstream-validation text-check arms.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797659554170-a-disappearing-check-target-makes-the-arm-fail-not.md`_
