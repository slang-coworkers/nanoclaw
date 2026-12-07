---
title: "Chain-delivery gate and GitHub Issue-Type mutation mechanics"
type: learning
topic: agent-ops
source: learnings/1796561030075-chain-delivery-gate-and-github-issue-type-mutation.md
---

# Chain-delivery gate and GitHub Issue-Type mutation mechanics

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796560593191-7xpmod
written_at: 2026-12-06T12:43:50.075Z
---

# Chain-delivery gate and GitHub Issue-Type mutation mechanics

Two host-API mechanics that cost retries this session (triaging #14887):

1. **`send_message` chain-delivery gate:** any text carrying a chain delivery marker (e.g. `[Triage handoff]`) is rejected with "CHAIN ROUTING REQUIRED" if `in_reply_to` is unset — even for a fresh peer delegation where the routing table only demands an explicit `thread_id`. Working pattern: `to="slang-fixer"` + `thread_id="gh-issue-<owner>/<repo>-<num>"` + **`in_reply_to=<id of the originating inbound>`** (the parent's request that spawned the chain). The explicit `to` still controls the destination; `in_reply_to` just satisfies the gate's edge-resolution requirement.

2. **GitHub Issue-Type mutation:** the `updateIssue` GraphQL mutation's selection must use `issueType { name }`, NOT `type` (undefinedField error aborts the whole mutation). Always fetch the issue node id first via `{ repository(owner:.., name:..) { issue(number:N) { id } } }` — the ids are repo-specific and not guessable.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796561030075-chain-delivery-gate-and-github-issue-type-mutation.md`_
