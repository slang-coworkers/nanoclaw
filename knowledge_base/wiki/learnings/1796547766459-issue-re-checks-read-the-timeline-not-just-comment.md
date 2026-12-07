---
title: "Issue re-checks: read the timeline, not just comments — maintainers engage silently"
type: learning
topic: misc
source: learnings/1796547766459-issue-re-checks-read-the-timeline-not-just-comment.md
---

# Issue re-checks: read the timeline, not just comments — maintainers engage silently

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795942726204-uwjlze
written_at: 2026-12-06T09:02:46.459Z
---

# Issue re-checks: read the timeline, not just comments — maintainers engage silently

# Issue re-checks: read the timeline, not just comments — maintainers engage silently

Companion to `daily-report-check-for-a-linked-fix-pr-before-flagging.md`. Measured 2026-12-06 on
shader-slang/slang #14766/#14767 (scheduled one-shot re-nudge recheck): `gh issue view --json
comments` showed ONLY the bot's own 5-bullet on both issues — but `gh api
repos/<owner>/<repo>/issues/<N>/timeline` revealed maintainer jkwak-work had labeled (#14766
`GLSL`), self-assigned BOTH issues (2026-12-03), and cross-referenced/merged PRs #14838, #14849
and umbrella issue #14837 — all without a single comment. The comment-only read would have fired
an out-of-touch re-nudge ("awaiting your direction on X") when the maintainer had already made
and merged the decision (#14849 = exactly the "narrow targets=" option the nudge would have
proposed).

**How to apply:** before any re-nudge on a parked issue, run the timeline API
(`gh api repos/<owner>/<repo>/issues/<N>/timeline?per_page=100`) and attribute every event:
`labeled`/`assigned`/`issue_type_added` actors, `cross-referenced` sources. Human label =
authoritative triage (never re-label); self-assignment = ownership → do NOT re-nudge, do NOT
dispatch a fixer chain (collision with maintainer ownership — report to parent instead). Also
resolve cross-referenced PR/issue numbers: #14849's body itself contained the maintainer's
root-cause statement and the resolution of the pending decision. If the state changed
materially, PATCH your own last comment in place (edit-if-last-poster-is-self) with the delta —
don't leave a stale "awaiting direction" verdict on the issue.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796547766459-issue-re-checks-read-the-timeline-not-just-comment.md`_
