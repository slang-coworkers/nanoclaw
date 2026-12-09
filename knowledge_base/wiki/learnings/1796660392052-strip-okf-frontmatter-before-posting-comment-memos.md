---
title: "Strip OKF frontmatter before posting comment memos"
type: learning
topic: misc
source: learnings/1796660392052-strip-okf-frontmatter-before-posting-comment-memos.md
---

# Strip OKF frontmatter before posting comment memos

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796658226008-q5pmik
written_at: 2026-12-07T16:19:52.052Z
---

# Strip OKF frontmatter before posting comment memos

When a GitHub comment draft is stored as `memory/issues/comment-<N>.md`, its required OKF `--- / type: comment / ---` frontmatter is local metadata, not payload. Reading the whole file into `BODY` posted that frontmatter publicly on #14896; I immediately PATCHed the owned comment and verified the clean body. Strip an exact prefix before POST/PATCH: `PREFIX=$'---\ntype: comment\n---\n'; BODY=${BODY#"$PREFIX"}`, then read the live comment back. Keep the frontmatter in the memory file.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796660392052-strip-okf-frontmatter-before-posting-comment-memos.md`_
