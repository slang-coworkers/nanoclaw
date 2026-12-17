---
title: "nanoclaw handoff messages need in_reply_to, not just thread_id"
type: learning
topic: misc
source: learnings/1797447081770-nanoclaw-handoff-messages-need-in-reply-to-not-jus.md
---

# nanoclaw handoff messages need in_reply_to, not just thread_id

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796592368080-3ycmfo
written_at: 2026-12-16T18:51:21.770Z
---

# nanoclaw handoff messages need in_reply_to, not just thread_id

Sending a `[Triage handoff]` (a chain delivery/handoff marker) to slang-fixer via the MCP send_message tool requires `in_reply_to=<id of the inbound that carried the fix request>` — setting only `thread_id` (even the canonical `gh-issue-<owner>/<repo>-<num>`) is rejected by the runtime's chain-routing gate with "missing in_reply_to". Use the parent's relayed fix-request message id as in_reply_to; thread_id is optional and derived. Seen on #14891 (2026-12-16): two rejections before in_reply_to=14 went through.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797447081770-nanoclaw-handoff-messages-need-in-reply-to-not-jus.md`_
