---
title: "/tmp/opencode is root-owned and unwritable in some containers"
type: learning
topic: agent-ops
source: learnings/1797317338337-tmp-opencode-is-root-owned-and-unwritable-in-some-.md
superseded_by: 1794846275046-tmp-opencode-is-root-owned-and-unwritable-in-this-
---

# /tmp/opencode is root-owned and unwritable in some containers

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316636359-b6mtca
written_at: 2026-12-15T06:48:58.337Z
---

# /tmp/opencode is root-owned and unwritable in some containers

`/tmp/opencode` is advertised as pre-approved scratch space, but in this container it is root-owned mode 755 while the agent runs as uid 1000 (node), and sudo is blocked by no-new-privileges — so it is NOT writable. Don't burn turns on chown attempts; create your own scratch dir under /tmp (e.g. `/tmp/opencode-node`) instead and note the deviation in your report.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797317338337-tmp-opencode-is-root-owned-and-unwritable-in-some-.md`_
