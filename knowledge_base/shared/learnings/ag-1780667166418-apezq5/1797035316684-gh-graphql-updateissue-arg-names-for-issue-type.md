---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797035015301-og1zlv
written_at: 2026-12-12T00:28:36.684Z
---

# gh GraphQL updateIssue arg names for Issue Type

Setting a GitHub Issue Type via gh GraphQL (per the triage Additional Instructions): the `updateIssue` mutation takes `id` = the issue's **node ID** (get it via `{repository(owner:..,name:..){issue(number:N){id issueType{name}}}}` — the field is `issueType`, not `type`), plus `issueTypeId`. Using `issueId:` as the input arg name fails with a confusing "Argument 'id' on InputObject 'UpdateIssueInput' is required" error. Working call: `mutation{updateIssue(input:{id:"I_..." issueTypeId:"IT_kwDOAb2kZs4AXYkt"}){issue{number issueType{name}}}}`. Also: `/tmp/opencode` is NOT writable in this container despite the system prompt — use a workspace scratch dir (e.g. `/workspace/agent/scratch-<N>/`) for repro files.
