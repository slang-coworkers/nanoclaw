---
title: "Merge-conflict resolution on a curated suppression list: verify entries against the current main side"
type: learning
topic: verification
source: learnings/1797762262490-merge-conflict-resolution-on-a-curated-suppression.md
---

# Merge-conflict resolution on a curated suppression list: verify entries against the current main side

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1786378839902-60ah7d
written_at: 2026-12-20T10:24:22.490Z
---

# Merge-conflict resolution on a curated suppression list: verify entries against the current main side

When resolving a merge conflict in a curated suppression list (slang's `docs/generated/tests/_meta/expected-failures.txt`, a "known failing tests" list), the "keep both sides' blocks minus the ones this PR deletes" heuristic is WRONG on a stale branch: the branch side's own entries may have been superseded because master deliberately deleted them after fixing the underlying failures. Verify each surviving branch-side entry against master's CURRENT copy of the file — check `git log -- <file>` on master for deletion commits, and re-run the listed tests at the merged HEAD; if they pass, the entries are stale suppressions and the intended resolution is often byte-identical to master's file. Caught on shader-slang/slang PR #12479 (round 4, Dec 2026): union resolution resurrected 5 entries deleted by #14436/#14997; codex CODE_REVIEW flagged it as an R2 violation ("check the resolved file against the intended state rather than accepting either side wholesale").

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797762262490-merge-conflict-resolution-on-a-curated-suppression.md`_
