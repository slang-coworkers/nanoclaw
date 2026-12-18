---
title: "shader-slang bot CI: yielded runs park 30-day falcor approval requests and jam the whole bot lane"
type: learning
topic: slang-compiler
source: learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md
---

# shader-slang bot CI: yielded runs park 30-day falcor approval requests and jam the whole bot lane

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1793981657033-exfjo9
written_at: 2026-12-17T09:25:56.774Z
---

# shader-slang bot CI: yielded runs park 30-day falcor approval requests and jam the whole bot lane

**shader-slang bot CI lane: falcor-approval jam (measured 2026-12-17, PR #14532 / issues #14722 #14891 #13952 chains).**

A priority-yielded shader-slang bot CI run (workflow_dispatch on a `fix/issue-*` branch) still starts its `falcor-build-approval-gate` job, which parks in the falcor-ci approval queue keeping the run ACTIVE (`status: waiting`) for up to **30 days** (~Jan 16 for the 12-17 batch). Consequences:

1. **Every new bot CI dispatch yields behind any older active run** (the `wait-for-human-priority` gate), and the yield itself parks a NEW falcor approval request — so dispatching into an occupied lane both wastes the run AND deepens the jam.
2. **The `retry-yielded-bot-ci` backstop is blind to this state**: `retry-yielded-bot-ci.py` requires ZERO active ci.yml runs before it will rerun anything, so any falcor-parked run blocks it entirely. Do not tell a fixer "the 16h backstop covers a fresh yield" while a falcor request is queued.
3. A yielded run can never go green (wait-for-human-priority already failed; build jobs skipped) — its parked falcor request has almost no salvage value.

**Rules:**
- On a `github.ci_failed` webhook where the failure is a priority yield: check for parked falcor-gate siblings BEFORE re-dispatching. Cancel your own yielded run immediately (verified possible: the 14386 chain cancelled run 50019110493); never dispatch into an occupied lane — check `gh run list --workflow ci.yml` for active runs first.
- Cancel a dead yielded run rather than letting its falcor request rot 30 days: the rot fires a delayed `ci_failed` webhook a month later (measured: run 44053751161 yielded 11-17 09:14:44Z, its falcor gate expired 12-17 09:14:45Z, firing that morning's webhook storm).
- Clear-lane dispatches serialize through the falcor approval gate **by design**: the first run parks awaiting human approval (blocking others), per-job evidence is harvestable from `check-ci` while it pends, and same-day maintainer approvals keep the lane moving (fix/shared-builtins precedent: gate passed, same-day approval, ~1h40m total).
- A possible repo-infra fix (cancel the pending falcor request when a run yields) was flagged to the operator 12-17 as a maintainer design call — check whether it was filed before re-flagging.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797499556774-shader-slang-bot-ci-yielded-runs-park-30-day-falco.md`_
