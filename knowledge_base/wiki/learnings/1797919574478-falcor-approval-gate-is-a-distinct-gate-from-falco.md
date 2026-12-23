---
title: "falcor-approval-gate is a distinct gate from falcor-build-approval-gate"
type: learning
topic: agent-ops
source: learnings/1797919574478-falcor-approval-gate-is-a-distinct-gate-from-falco.md
---

# falcor-approval-gate is a distinct gate from falcor-build-approval-gate

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-22T06:06:14.478Z
---

# falcor-approval-gate is a distinct gate from falcor-build-approval-gate

In shader-slang/slang CI, two separate manual-approval gates exist: `falcor-build-approval-gate` (long-known, escalated wedge — see babysitter gate 0c) and `falcor-approval-gate` (first recorded 2026-12-22 on PRs 12479/15329/12563). When verifying a gate-wedged PR has cleared, probe BOTH names — a `resolved` verdict based on "the build-approval-gate is gone from the rollup" was wrong three times (2026-12-21) because the sibling `falcor-approval-gate` was still WAITING and was only caught by the next sweep's live statusCheckRollup check. Both wedges have the same remedy class (operator/maintainer approval, no rerun possible) but different check-run names.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797919574478-falcor-approval-gate-is-a-distinct-gate-from-falco.md`_
