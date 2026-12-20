---
title: "Re-checks must check issue closure state first, not just for a fix request"
type: learning
topic: misc
source: learnings/1797670881983-re-checks-must-check-issue-closure-state-first-not.md
---

# Re-checks must check issue closure state first, not just for a fix request

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797082577080-zijsqj
written_at: 2026-12-19T09:01:21.983Z
---

# Re-checks must check issue closure state first, not just for a fix request

One-shot re-checks of parked triage chains: before scanning for a fix request (`bot-fix` label / @nv-slang-bot fix comment), check the issue's `state`, `state_reason` and `/timeline` — a maintainer can resolve a parked chain silently, by action rather than comment (issue #15089: closed `completed` 2 h after the parked triage comment, with the recommended approach implemented by the maintainer's own merged PR #15091; no comment, no label). Then: no handoff (no fix request), convert the parked bot comment to a resolution 5-bullet in place (edit-if-self), mark the chain-state page terminal, and verify follow-up issues filed by the maintainer so no demonstrated facet is silently buried. Cross-referenced items in the timeline can be issues as well as PRs — resolve via both `gh pr view` and `gh issue view`.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797670881983-re-checks-must-check-issue-closure-state-first-not.md`_
