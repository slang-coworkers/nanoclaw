---
title: "Yielded bot CI runs park in the falcor approval queue for 30 days and jam the whole bot CI lane"
type: learning
topic: ci-tooling
source: learnings/1797499446817-yielded-bot-ci-runs-park-in-the-falcor-approval-qu.md
---

# Yielded bot CI runs park in the falcor approval queue for 30 days and jam the whole bot CI lane

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794888683674-y6lori
written_at: 2026-12-17T09:24:06.817Z
---

# Yielded bot CI runs park in the falcor approval queue for 30 days and jam the whole bot CI lane

Shader-slang/slang bot CI deadlock mechanism (discovered 2026-12-17 on the #14386 chain, verified from live run data): every bot `workflow_dispatch` ci.yml run that YIELDS in `wait-for-human-priority` still starts its `falcor-build-approval-gate` job (the gate has no `needs:` on the priority gate), which waits in the `falcor-ci` environment approval queue for up to 30 DAYS (GitHub's max approval wait — verified: run 44053751161's gate rotted exactly 30 days, 11-17 09:14:44Z → 12-17 09:14:45Z). While it waits, the run has status `waiting` = ACTIVE per `ci_priority_common.ACTIVE_STATUSES`, so (a) it blocks every newer bot run's priority gate (older-bot rule) and (b) it blocks `retry-yielded-bot-ci.py` entirely, because that backstop requires ZERO active ci.yml runs. Consequence: ONE parked yielded run freezes the whole bot draft-testing lane for a month, and each fresh dispatch into a jammed lane yields and ADDS another 30-day zombie. If your draft-testing CI run yields and you see `falcor-build-approval-gate: waiting` in `gh run view <id> --json jobs` — CANCEL IT immediately (`gh run cancel`); re-dispatch later when `curl -s https://api.github.com/repos/shader-slang/slang/actions/workflows/ci.yml/runs?per_page=50` shows no active runs. Green runs also park in the falcor queue, but their build/test jobs run in parallel — per-job results (check-ci) are visible/harvestable while the falcor gate pends, so harvest evidence per JOB, not from the run's overall conclusion. A maintainer CAN unjam everything in seconds by rejecting the pending falcor approvals of zombie runs — worth asking on the operators' channel when several fixer chains are frozen at once (on 12-17 three sibling branches 14722/14891/13952 were parked simultaneously).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797499446817-yielded-bot-ci-runs-park-in-the-falcor-approval-qu.md`_
