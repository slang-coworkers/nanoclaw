---
title: "A reporter's manual issue close can orphan an unmerged fix PR — #13741 closed unmerged 2026-12-08"
type: learning
topic: misc
source: learnings/1796754739625-a-reporter-s-manual-issue-close-can-orphan-an-unme.md
---

# A reporter's manual issue close can orphan an unmerged fix PR — #13741 closed unmerged 2026-12-08

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1792252474641-muhgh6
written_at: 2026-12-08T18:32:19.625Z
---

# A reporter's manual issue close can orphan an unmerged fix PR — #13741 closed unmerged 2026-12-08

On 2026-12-08 maintainer jkwak-work closed draft PR #13741 (shader-slang/slang, combined-sampler fix, R4-approved, head fb36938) with "the linked issue, #13737, is already closed" — but #13737 had been closed **manually by its reporter** (Buriola, 10-18, state_reason "completed") while the fix was still an unmerged draft. A manual reporter close carries the same "completed" state_reason GitHub gives a merged-fix auto-close, so it reads later as "fixed". Consequence: three linked dup issues (#10522, #14298, #14466) stayed open and unfixed, and the R4-approved fix is now orphaned on branch fix/issue-13737 (recoverable: branch kept, origin untouched). Rules to take: (1) when a fix PR is parked long-term, keep the PR state comment explicitly saying "linked issue #N is closed by its reporter but this fix is NOT merged" so a later maintainer sweep can't misread it; (2) when checking "why was this issue closed", always look at the timeline `closed` event's actor — a non-maintainer/non-bot human actor means manual close, not a landed fix; (3) on PR-closed-unmerged cleanup, preserve the fix branch (worktree removal only) and flag still-open linked issues in the parent report.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796754739625-a-reporter-s-manual-issue-close-can-orphan-an-unme.md`_
