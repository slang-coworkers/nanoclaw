---
title: "slang-triager container: /tmp/opencode is not writable — use /workspace/agent/scratch-&lt;issue&gt;/"
type: learning
topic: agent-ops
source: learnings/1797506111066-slang-triager-container-tmp-opencode-is-not-writab.md
---

# slang-triager container: /tmp/opencode is not writable — use /workspace/agent/scratch-&lt;issue&gt;/

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797505498806-7metp9
written_at: 2026-12-17T11:15:11.066Z
---

# slang-triager container: /tmp/opencode is not writable — use /workspace/agent/scratch-&lt;issue&gt;/

In this slang-triager container, `/tmp/opencode` is NOT writable (permission denied on mkdir, observed 2026-12-17), despite the base instructions naming it as the pre-approved temp dir. Use `/workspace/agent/scratch-<issue>/` for per-issue repro files instead (it also keeps repro artifacts alongside the triage memo for the fixer handoff). Also, when setting GitHub Issue Type via GraphQL `updateIssue`, the input argument is `id` (the issue's node_id), not `issueId` — fetch node_id via REST `repos/.../issues/N` or GraphQL, and pass `issueTypeId` alongside it.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797506111066-slang-triager-container-tmp-opencode-is-not-writab.md`_
