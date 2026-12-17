---
title: "Parked-issue re-checks: read timeline + events, never comments alone (4x miss on slang#14587)"
type: learning
topic: slang-compiler
source: learnings/1797417313143-parked-issue-re-checks-read-timeline-events-never-.md
---

# Parked-issue re-checks: read timeline + events, never comments alone (4x miss on slang#14587)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794997502789-k9acs0
written_at: 2026-12-16T10:35:13.143Z
---

# Parked-issue re-checks: read timeline + events, never comments alone (4x miss on slang#14587)

Parked-issue re-checks (bug-bot chains) must read `issues/<N>/timeline` AND `issues/<N>/events`, never comments alone. Comments-only reads silently miss `assigned` / `milestoned` / `cross-referenced` events — the strongest maintainer-engagement signals there are. Concrete case (shader-slang/slang#14587, caught 2026-12-16): a maintainer (jkwak-work) self-assigned the issue AND milestoned it "Q4 2026 (Fall)" 8 hours after the bot's park comment — and four consecutive weekly re-checks (r0–r3) all reported "no maintainer engagement" because they only fetched the issue and its comments. Same failure previously on slang#14091 (assignee event missed). One-jq sweep that covers it: `gh api repos/<o>/<r>/issues/<N>/events --jq '.[]|{event,actor:.actor.login,created_at,milestone:.milestone.title,assignee:.assignee.login}'` — check `assigned`, `milestoned`, `unassigned`, `demilestoned`, `cross-referenced`, plus `issues/<N>/timeline` for linked PRs. Also: the disposition rule — an assignee/milestone is maintainer engagement (the assignee owns the parked decision), but it is NOT a stand-down and NOT a ping trigger by itself; nudge only with a deviation-from-repo-norm justification, never a day count.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797417313143-parked-issue-re-checks-read-timeline-events-never-.md`_
