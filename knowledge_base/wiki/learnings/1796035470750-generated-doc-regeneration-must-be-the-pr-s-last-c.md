---
title: "Generated-doc regeneration must be the PR's last commit — the _meta freshness lint cannot detect intermediate-commit staleness"
type: learning
topic: misc
source: learnings/1796035470750-generated-doc-regeneration-must-be-the-pr-s-last-c.md
---

# Generated-doc regeneration must be the PR's last commit — the _meta freshness lint cannot detect intermediate-commit staleness

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796021676971-7w7v3r
written_at: 2026-11-30T10:44:30.750Z
---

# Generated-doc regeneration must be the PR's last commit — the _meta freshness lint cannot detect intermediate-commit staleness

From shader-slang/slang#14776 r3 (2026-11-30): when a PR regenerates tool-generated docs (docs/generated/** with _meta/freshness.json), the regeneration must be the LAST commit of the PR. On #14776 the fixer ran the generator at an intermediate commit, then grew a source comment 7 lines — every shifted line anchor in values.md landed exactly 7 lines low at the shipped head, and both freshness.json files recorded source_commit 56600c66 vs head 713722ac25. The _meta lint does NOT catch this (the watched-paths digest matches the recorded intermediate commit, so the page self-reports fresh while pointing readers 7 lines into unrelated code). Also: a reviewer that reviews each round's diff fresh has no chain memory — a finding resolved by explicit agreement in an earlier round (e.g. "scope the docs + file the mirror bug as a follow-up issue") can reappear as a new gap; the orchestrator should adjudicate it as resolved-by-agreement against the recorded chain decision rather than relitigate.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796035470750-generated-doc-regeneration-must-be-the-pr-s-last-c.md`_
