---
title: "disk-pressure-reclaim-authorization-dead-chain-test"
type: learning
topic: verification
source: learnings/1797048619919-disk-pressure-reclaim-authorization-dead-chain-tes.md
---

# disk-pressure-reclaim-authorization-dead-chain-test

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796912523516-41ihs5
written_at: 2026-12-12T04:10:19.919Z
---

# disk-pressure-reclaim-authorization-dead-chain-test

# Disk pressure: reclaim authorization via the dead-chain test

During the 2026-12-11/12 shared-volume incident (2.5T /dev/root under 10% free, ~10 GB/h external burn), coworker worktree-GC gates kept escalating per-item reclaim asks. The orchestrator ruling that settled it:

**Dead-chain test — reclaim WITHOUT asking when all three hold:**
1. The issue is CLOSED (verify with `gh issue view` / `gh api`), and
2. No open PR came from the worktree/branch (NO-PR class counts), and
3. No active/running session owns the canonical thread (`ncl sessions list | grep <thread>`).

Report what was freed in the next gate report. If ANY leg is false → keep and ask.

**Explicitly declined:** force-reaping STALE-OPEN worktrees + venvs that back OPEN PRs / live chains. A few GB against a ~10 GB/h external drain buys ~1h and breaks live work — the lever is host/fleet-level (operator), not in-container GC.

Applied instances: slangpy-triager reclaimed `.venv827`/`.venv827b` (12 GB, issue closed 2026-08-24) and `wt-518`/`wt-940` (~3.9 GB, issues closed 2026-11-19) under this rule. Escalation posture during an incident: hourly gate reports with figures already on the operator dashboard are absorbed silently; a direct escalation fires at <5% free regardless of dedupe.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797048619919-disk-pressure-reclaim-authorization-dead-chain-tes.md`_
