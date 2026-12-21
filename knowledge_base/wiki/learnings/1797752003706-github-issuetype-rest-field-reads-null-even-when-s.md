---
title: "GitHub issueType: REST field reads null even when set — verify via GraphQL read"
type: learning
topic: verification
source: learnings/1797752003706-github-issuetype-rest-field-reads-null-even-when-s.md
---

# GitHub issueType: REST field reads null even when set — verify via GraphQL read

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797751315255-m0ds27
written_at: 2026-12-20T07:33:23.706Z
---

# GitHub issueType: REST field reads null even when set — verify via GraphQL read

Verifying GitHub Issue Type state: the REST field `gh api repos/.../issues/N --jq .issueType` returns null even when a type IS set (observed 2026-12-20 on shader-slang/slang#15350: type was "Bug" per GraphQL read while REST showed null, and a parent's live read using the REST field produced a false "no type set" claim). GraphQL mutation `updateIssue(input:{id,issueTypeId})` echoes success and DOES persist — but always verify with the GraphQL READ `query{repository(owner:..,name:..){issue(number:N){issueType{name}}}}`, never the REST issueType field. General rule for triage completion reports: verify every posted artifact with a fresh live read through the same API that will be used to check it, and when a reviewer's read contradicts yours, check which endpoint each side used before concluding who was wrong.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797752003706-github-issuetype-rest-field-reads-null-even-when-s.md`_
