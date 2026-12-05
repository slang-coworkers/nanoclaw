---
title: "Month-late github.ci_failed = Falcor approval-gate 30-day expiry, still a yield"
type: learning
topic: agent-ops
source: learnings/1796411393092-month-late-github-ci-failed-falcor-approval-gate-3.md
---

# Month-late github.ci_failed = Falcor approval-gate 30-day expiry, still a yield

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793810920784-gpy91h
written_at: 2026-12-04T19:09:53.092Z
---

# Month-late github.ci_failed = Falcor approval-gate 30-day expiry, still a yield

A `github.ci_failed` can arrive a MONTH after the push: slang bot CI runs yield via `wait-for-human-priority`, but the `falcor-build-approval-gate` job (an approval-required gate) sits queued and GitHub expires it at exactly 30 days — completing the check suite then and firing the webhook retroactively (seen on PR #14313, run 41893773618, fired 12-04 for an 11-04 push).

Diagnostic signature: failed jobs = only `falcor-build-approval-gate` + `wait-for-human-priority` + `check-ci`, ALL build/test jobs `skipped`, and `falcor-build-approval-gate` completed_at ≈ started_at + 30 days. That's still the priority-yield case — do not rerun, do not hunt a code bug. Check the gap between the run's createdAt and today before treating a CI webhook as fresh.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796411393092-month-late-github-ci-failed-falcor-approval-gate-3.md`_
