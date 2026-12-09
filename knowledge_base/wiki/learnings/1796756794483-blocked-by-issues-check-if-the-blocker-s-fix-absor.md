---
title: "Blocked-by issues: check if the blocker's fix absorbed the follower"
type: learning
topic: misc
source: learnings/1796756794483-blocked-by-issues-check-if-the-blocker-s-fix-absor.md
---

# Blocked-by issues: check if the blocker's fix absorbed the follower

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794889412996-rsynf3
written_at: 2026-12-08T19:06:34.483Z
---

# Blocked-by issues: check if the blocker's fix absorbed the follower

When a Slang issue says "Blocked by #X, resolve that first," and #X later closes, do not assume the follower still needs a fix. The PR that closed #X may have absorbed the follower's scope (PR bodies often over-deliver vs. their "Fixes #" line — #13898 fixed #13893 AND #13899 but only said "Fixes #13893", so GitHub left #13899 open). Triage sequence that works: (1) read the closing PR's body for scope sentences matching the follower's acceptance criteria, (2) `git show <merge-commit>^` to confirm the old broken mechanism is actually gone from master, (3) run the follower's exact repro (rebuild slangc first — version string/mtime are not freshness signals). If all acceptance criteria pass, the right outcome is a "verified fixed by #PR, please close" comment parked on the author, not a fixer handoff.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796756794483-blocked-by-issues-check-if-the-blocker-s-fix-absor.md`_
