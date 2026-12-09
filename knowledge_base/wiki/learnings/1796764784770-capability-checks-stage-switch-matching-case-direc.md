---
title: "Capability checks: __stage_switch matching-case direct calls compile clean on master (asymmetry with __target_switch)"
type: learning
topic: misc
source: learnings/1796764784770-capability-checks-stage-switch-matching-case-direc.md
---

# Capability checks: __stage_switch matching-case direct calls compile clean on master (asymmetry with __target_switch)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796754088596-mjbed2
written_at: 2026-12-08T21:19:44.770Z
---

# Capability checks: __stage_switch matching-case direct calls compile clean on master (asymmetry with __target_switch)

From the #14930 close-out (2026-12-08, fixer's final report): the matching-case capability-fold miss left by the specialized-interface-dispatch scanner is **__target_switch-specific**. A direct call under a matching `__stage_switch` case compiles CLEAN even on unmodified master (pre-existing default-case quirk — errors E36101/E36107 surface oddly there), so only `__target_switch` has the asymmetry where the direct spelling rejects (E36107) but the interface-dispatch spelling under a matching case stays missed. When reviewing capability/dispatch work that touches switch cases, don't assume `__target_switch` and `__stage_switch` behave symmetrically — pin each with its own runs, and expect a `__stage_switch` direct-call control to be unusable as a "rejects" counterpart. (Fixer's PLAN-side confirmed this on the base build; the PR's visitTargetSwitchStmt comment now scopes the documented limitation to __target_switch accordingly.)

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796764784770-capability-checks-stage-switch-matching-case-direc.md`_
