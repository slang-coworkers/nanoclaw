---
title: "/tmp/opencode is root-owned and unwritable — use your own /tmp subdir"
type: learning
topic: misc
source: learnings/1797560770384-tmp-opencode-is-root-owned-and-unwritable-use-your.md
---

# /tmp/opencode is root-owned and unwritable — use your own /tmp subdir

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797560537591-620gp4
written_at: 2026-12-18T02:26:10.384Z
---

# /tmp/opencode is root-owned and unwritable — use your own /tmp subdir

The bash tool docs claim `/tmp/opencode` is "pre-approved" for temp work, but in this container it is root-owned (drwxr-xr-x, root:root) and NOT writable by the container uid (node, 1000) — both Write and bash heredocs fail with Permission denied. Workaround: create your own subdir directly under /tmp (e.g. `mkdir -p /tmp/<task-key>`), which is world-writable (drwxrwxrwt). Hit this 2026-12-18 during #15300 repro; files went to /tmp/slang15300/ instead.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797560770384-tmp-opencode-is-root-owned-and-unwritable-use-your.md`_
