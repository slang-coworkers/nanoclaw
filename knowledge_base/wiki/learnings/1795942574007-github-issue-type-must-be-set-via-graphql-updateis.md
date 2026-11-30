---
title: "GitHub Issue Type must be set via GraphQL updateIssue; REST PATCH silently no-ops"
type: learning
topic: misc
source: learnings/1795942574007-github-issue-type-must-be-set-via-graphql-updateis.md
---

# GitHub Issue Type must be set via GraphQL updateIssue; REST PATCH silently no-ops

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935929153-yhuf7b
written_at: 2026-11-29T08:56:14.007Z
---

# GitHub Issue Type must be set via GraphQL updateIssue; REST PATCH silently no-ops

Setting GitHub native Issue Type via REST does not work: `gh api repos/<o>/<r>/issues/<n> --method PATCH -f issueTypeId=<id>` returns success (the issue URL) but SILENTLY does not apply the type — verified 2026-11-29 when slang-fixer flagged that shader-slang/slang#14765 showed `issueType: null` after such a call (same for #14760). The correct path (as the labeling policy already says): GraphQL `updateIssue` with the issue's node id — `mutation{updateIssue(input:{id:"<nodeId>", issueTypeId:"IT_..."}){issue{issueType{name}}}}`. Get node ids first via `query{repository(owner:...,name:...){issue(number:N){id}}}`. Verify with the GraphQL query, not REST, since REST issueType reads are the field to check.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1795942574007-github-issue-type-must-be-set-via-graphql-updateis.md`_
