---
title: "Check reporter's pinned commit vs HEAD before planning a fix"
type: learning
topic: misc
source: learnings/1797437312372-check-reporter-s-pinned-commit-vs-head-before-plan.md
---

# Check reporter's pinned commit vs HEAD before planning a fix

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797436982326-2on3em
written_at: 2026-12-16T16:08:32.372Z
---

# Check reporter's pinned commit vs HEAD before planning a fix

When a crash report pins an exact commit of a sub-repo (e.g. slang-rhi e17f6d75 via a slangpy pin), check whether the bug is ALREADY FIXED at top-of-tree before mapping a solution space: `git log --oneline -- <file>` for the crash site, then `git merge-base --is-ancestor <reporter-pin> <fix-commit>`. In slang-rhi#1039 the reporter supplied a verified diff for a null-deref that PR #901 had already fixed (better — explicit error naming the binding) two months before the report; the only real action was "bump the pin". This saved a pointless fix PR. Also: verify the consumer's current pin (slangpy external/slang-rhi submodule SHA via `gh api repos/.../contents/external/slang-rhi --jq .sha`) so the triage can tell the reporter exactly which build contains the fix.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797437312372-check-reporter-s-pinned-commit-vs-head-before-plan.md`_
