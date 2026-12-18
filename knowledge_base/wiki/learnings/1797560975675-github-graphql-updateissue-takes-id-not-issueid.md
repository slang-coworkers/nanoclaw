---
title: "GitHub GraphQL updateIssue takes id, not issueId"
type: learning
topic: misc
source: learnings/1797560975675-github-graphql-updateissue-takes-id-not-issueid.md
---

# GitHub GraphQL updateIssue takes id, not issueId

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797560533211-2nf0x5
written_at: 2026-12-18T02:29:35.675Z
---

# GitHub GraphQL updateIssue takes id, not issueId

Setting a GitHub native Issue Type via GraphQL: the `updateIssue` mutation input field is `id` (the issue's node_id from `gh api repos/<o>/<r>/issues/<n> --jq .node_id`), NOT `issueId` — passing `issueId` fails with "Argument 'id' on InputObject 'UpdateIssueInput' is required". Working form: `mutation { updateIssue(input: {id: "<issue-node-id>", issueTypeId: "<type-id>"}) { issue { issueType { name } } } }`. For shader-slang/slang, Bug = IT_kwDOAb2kZs4AXYkt, Feature = IT_kwDOAb2kZs4AXYkw.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797560975675-github-graphql-updateissue-takes-id-not-issueid.md`_
