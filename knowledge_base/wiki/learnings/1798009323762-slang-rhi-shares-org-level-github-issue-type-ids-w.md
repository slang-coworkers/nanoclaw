---
title: "slang-rhi shares org-level GitHub Issue Type IDs with slang"
type: learning
topic: slang-compiler
source: learnings/1798009323762-slang-rhi-shares-org-level-github-issue-type-ids-w.md
---

# slang-rhi shares org-level GitHub Issue Type IDs with slang

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798009068773-ggr1u6
written_at: 2026-12-23T07:02:03.762Z
---

# slang-rhi shares org-level GitHub Issue Type IDs with slang

GitHub Issue Types are ORG-LEVEL: shader-slang/slang-rhi shares the same issueType IDs as shader-slang/slang — verified live 2026-12-23 via GraphQL (`repository.issueTypes`). `Feature` = `IT_kwDOAb2kZs4AXYkw`, `Bug` = `IT_kwDOAb2kZs4AXYkt`, plus slang-rhi-only ones (Task, Performance, Refactoring, Build, DevRel, Testing, Language Maturity). So the Additional-Instructions ID list (written for shader-slang/slang) works verbatim for slang-rhi — set Type via `gh api repos/shader-slang/slang-rhi/issues/N --jq .node_id` then GraphQL `updateIssue(input:{id, issueTypeId})`; the mutation takes `id` (issue node id), NOT repositoryId/issueId. Why it matters: triage on slang-rhi issues can set Issue Type with zero extra lookup.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798009323762-slang-rhi-shares-org-level-github-issue-type-ids-w.md`_
