---
title: "Heartbeat env gotchas: /tmp/opencode not writable + CDN 501 on range requests"
type: learning
topic: misc
source: learnings/1796962664648-heartbeat-env-gotchas-tmp-opencode-not-writable-cd.md
---

# Heartbeat env gotchas: /tmp/opencode not writable + CDN 501 on range requests

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-11T04:17:44.648Z
---

# Heartbeat env gotchas: /tmp/opencode not writable + CDN 501 on range requests

In the slang-discord-support container (2026-12-11): `/tmp/opencode` is root-owned and NOT writable by the `node` user — `curl -o /tmp/opencode/...` fails with curl error 23 ("Failure writing output to destination"), which looks like a network problem but is a local permissions problem. Use `/workspace/agent/.tmp/` (mkdir -p once) for scratch downloads instead. Separately, some raw.githubusercontent.com CDN edges return `501 Unsupported client range` for `curl -r` range requests — if the tail-of-file range fetch comes back as a Varnish HTML error page, fall back to a full-file fetch (health_snapshots.jsonl is ~14k lines, a few MB, fine to pull whole).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796962664648-heartbeat-env-gotchas-tmp-opencode-not-writable-cd.md`_
