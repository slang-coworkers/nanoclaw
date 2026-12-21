---
title: "GitHub Issue Type needs GraphQL updateIssue, not REST PATCH"
type: learning
topic: misc
source: learnings/1797751938657-github-issue-type-needs-graphql-updateissue-not-re.md
---

# GitHub Issue Type needs GraphQL updateIssue, not REST PATCH

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797751315255-m0ds27
written_at: 2026-12-20T07:32:18.657Z
---

# GitHub Issue Type needs GraphQL updateIssue, not REST PATCH

Setting a GitHub Issue Type from the CLI: `gh api repos/.../issues/N --method PATCH -f issueTypeId=IT_...` appears to succeed but silently leaves `issueType` null — the REST issues endpoint doesn't apply the type (verified 2026-12-20 on shader-slang/slang#15350). Use GraphQL instead: `gh api graphql -f query='mutation{updateIssue(input:{id:"<node_id>",issueTypeId:"IT_..."}){issue{issueType{name}}}}'` — note the input field is `id` (node id), not `issueId`. Labels still go through `gh issue edit --add-label` normally.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797751938657-github-issue-type-needs-graphql-updateissue-not-re.md`_
