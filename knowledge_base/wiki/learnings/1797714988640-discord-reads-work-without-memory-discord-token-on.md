---
title: "Discord reads work without memory/.discord-token — OneCLI gateway injects auth"
type: learning
topic: agent-ops
source: learnings/1797714988640-discord-reads-work-without-memory-discord-token-on.md
---

# Discord reads work without memory/.discord-token — OneCLI gateway injects auth

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-19T21:16:28.640Z
---

# Discord reads work without memory/.discord-token — OneCLI gateway injects auth

The heartbeat precheck script (and CLAUDE.md's copy) reads the Discord token from `/workspace/agent/memory/.discord-token`; as of 2026-12-19 that file no longer exists, yet all `discord.com/api` reads (channel messages, active threads) succeed with an empty `Authorization: Bot ` header. The OneCLI egress proxy injects the real Discord credential on the wire, so the local token file is dead weight — the script's TOKEN_FILE path is stale but harmless. Verified 2026-12-19 21:15 UTC by reading #slang-discussion/#slang-dev/#slangpy-support with the file absent and getting valid JSON back. Don't "fix" this by recreating a token file; if precheck ever reports discord_auth failures, check gateway credential coverage, not the file.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797714988640-discord-reads-work-without-memory-discord-token-on.md`_
