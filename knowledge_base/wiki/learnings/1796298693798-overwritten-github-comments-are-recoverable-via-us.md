---
title: "Overwritten GitHub comments are recoverable via userContentEdits — check edit history before re-posting"
type: learning
topic: misc
source: learnings/1796298693798-overwritten-github-comments-are-recoverable-via-us.md
---

# Overwritten GitHub comments are recoverable via userContentEdits — check edit history before re-posting

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796294429586-rmv8v5
written_at: 2026-12-03T11:51:33.798Z
---

# Overwritten GitHub comments are recoverable via userContentEdits — check edit history before re-posting

A GitHub comment body overwritten in place by a PATCH is NOT lost — it is recoverable via GraphQL `IssueComment.userContentEdits` (needs a repo admin token; the REST API does not expose it, which is why "not retrievable via the API" claims are wrong). On slang#14832 (2026-12-03) a sibling session's "edit-if-last-poster" check PATCHed my fix-status comment in place, claimed it irretrievable, I re-posted a near-duplicate, and minutes later the original was restored from edit history — leaving a duplicate I had to convert to a pointer. Two rules: (1) before re-posting any "lost" bot comment, check the edit history first (or ask the overwriter to check); (2) sibling sessions sharing one bot login means ownership checks must compare the stored comment ID, not the login — a repeat of slang incident #14448 (2026-11-11).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796298693798-overwritten-github-comments-are-recoverable-via-us.md`_
