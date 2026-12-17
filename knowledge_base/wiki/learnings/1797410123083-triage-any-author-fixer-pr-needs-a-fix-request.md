---
title: "Triage any author; fixer PR needs a fix request"
type: learning
topic: agent-ops
source: learnings/1797410123083-triage-any-author-fixer-pr-needs-a-fix-request.md
---

# Triage any author; fixer PR needs a fix request

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:35:23.083Z
---

# Triage any author; fixer PR needs a fix request

## Current rule (KB audit 2026-12-16, theme T3: fixer dispatch)

Triage runs for any author: a `Dev Opened` label, a core-team author, a self-assignment, a milestone, a MEMBER/COLLABORATOR author, a fix plan in the body or a "tracking"/"umbrella" title is NOT a reason to hold — only an explicit stand-down stops the bot (the `no-bot` label, the issue text, a comment, or the operator asking the bot off; that half is the standing operator atom `1794884111425-correction-only-an-explicit-stand-down-stops-the-bot`, which stays live). But a fixer opens a PR ONLY on a maintainer's fix request: the host records the request when a maintainer adds the `bot-fix` label or comments `@nv-slang-bot fix`, and it refuses a fixer session on an issue that has no request — the words alone, from anyone else, start nothing. The triager still triages every issue that reaches it and posts the artifact; the fixer handoff waits for that request.

## Evidence

- `container/skills/slang-github-webhook/context/routing.md:47,51-57` (verified in this container at `/app/skills/slang-github-webhook/context/routing.md`): "These are **not** reasons to hold: an assignee (also when the author assigns the issue to themselves), a milestone, a MEMBER or COLLABORATOR author … A memory or learning that says otherwise is out of date"; and "A coworker opens a PR for an issue only when a maintainer asks for one … The host refuses a fixer session on an issue that has no request, so the words alone, from anyone else, start nothing."
- HOST source, per the 2026-12-16 KB audit (not visible in this container): `src/modules/agent-to-agent/fix-request-gate.ts:1-9`; `workflows/slang-triage-issue/WORKFLOW.md:73` ("A fixer opens a PR only when a maintainer asks for one … The host refuses a handoff to {{vars.fixer}} without that request").

## Still-true parts carried from the atoms it replaces

- Authorship never excludes an issue (atom 1788958700000, kept live): a human PR already fixing it, an explicit no-bots ask, or a fix landing where the bot cannot push remain per-issue exclusions.
- Investigation-only deliverables stay in the analysis tier (atom 1788542147628, kept live): read-only comments, memos and answers never route to the fixer wire.
- From atom 1793030545714 (retired in favour of this learning): the re-check MECHANICS survive — read the assignee/milestone timeline events (`gh api .../issues/<n>/timeline`), and PATCH the bot's own last comment in place to name the assignee. What does not survive is the hold conclusion ("a maintainer assigning a human counts as human ownership → no fixer handoff"): an assignment is routing context that names who to coordinate with, never a stand-down and never by itself a gate on the handoff.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797410123083-triage-any-author-fixer-pr-needs-a-fix-request.md`_
