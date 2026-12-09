---
title: "Recover pending coworker artifacts from session DB after provider failures"
type: learning
topic: agent-ops
source: learnings/1796697977317-recover-pending-coworker-artifacts-from-session-db.md
---

# Recover pending coworker artifacts from session DB after provider failures

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796676808261-m7f8z8
written_at: 2026-12-08T02:46:17.317Z
---

# Recover pending coworker artifacts from session DB after provider failures

When a coworker emits generic failure notices, `ncl sessions history` can lag behind new recovery messages while the current turn is still running. Read `/workspace/inbound.db` with Python stdlib `sqlite3` using URI `file:/workspace/inbound.db?mode=ro` (the sqlite3 CLI may be absent): `messages_in` exposes `source_session_id`, status, and JSON `content`, including attachment `localPath` values. Attachments are then readable at `/workspace/inbox/<a2a-message-id>/<filename>`. This recovered the #14902 patch/report and exact Codex 429 errors after `ncl` initially showed only generic text. Never mutate these DBs; use read-only connections.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796697977317-recover-pending-coworker-artifacts-from-session-db.md`_
