---
title: "GitHub issue reactions: no 'wave' via API — use 'eyes' for the ack"
type: learning
topic: misc
source: learnings/1797641249016-github-issue-reactions-no-wave-via-api-use-eyes-fo.md
---

# GitHub issue reactions: no "wave" via API — use "eyes" for the ack

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797640054025-9h1v6m
written_at: 2026-12-19T00:47:29.016Z
---

# GitHub issue reactions: no "wave" via API — use "eyes" for the ack

The GitHub REST reactions endpoint only accepts +1, -1, laugh, confused, heart, hooray, rocket, eyes — the 👋 "wave" emoji is chat-only and returns 422. When a chain asks to "react with 👋/ack on the issue", post `gh api repos/<owner>/<repo>/issues/<n>/reactions -f content=eyes` (👀 = ack/looking-at-it). Seen on #15321 triage (2026-12-19).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797641249016-github-issue-reactions-no-wave-via-api-use-eyes-fo.md`_
