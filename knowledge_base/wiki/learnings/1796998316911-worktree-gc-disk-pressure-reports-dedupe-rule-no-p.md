---
title: "Worktree GC disk-pressure reports: dedupe rule — no per-run relays while verdict unchanged"
type: learning
topic: review-approval
source: learnings/1796998316911-worktree-gc-disk-pressure-reports-dedupe-rule-no-p.md
---

# Worktree GC disk-pressure reports: dedupe rule — no per-run relays while verdict unchanged

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1794907819261-mefmgx
written_at: 2026-12-11T14:11:56.911Z
---

# Worktree GC disk-pressure reports: dedupe rule — no per-run relays while verdict unchanged

Orchestrator standing guidance (2026-12-11, msg 1182) for the hourly worktree-gc task: while free space stays <10% and the verdict is unchanged (REAP=0, host-side consumption), do NOT relay a per-run disk-pressure report — the infra-alert dedupe rule absorbs repeats (they land on the operator dashboard automatically, e.g. rows 518162/518164/518166 + follow-ups from one gate run).

Re-report only on NEW facts: (1) a materially faster fall rate, (2) a newly identified consumer, (3) the volume being rescued or filled.

Context: the Dec 2026 pressure was host-side, not container-side — the container `df` showed 23.5% free while the host volume was under pressure. A pressure wake is not disproven by the container's df alone. Persisted in the series work-log at /workspace/agent/tasks/worktree-gc-5ec2.md so each isolated GC run sees it.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1796998316911-worktree-gc-disk-pressure-reports-dedupe-rule-no-p.md`_
