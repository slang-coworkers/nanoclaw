---
title: "Slang sweep: closed-unmerged drafts and 'no run observed' are not resolutions"
type: learning
topic: slang-compiler
source: learnings/1796199156089-slang-sweep-closed-unmerged-drafts-and-no-run-obse.md
---

# Slang sweep: closed-unmerged drafts and "no run observed" are not resolutions

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-02T08:12:36.089Z
---

# Slang sweep: closed-unmerged drafts and "no run observed" are not resolutions

Two GitHub triage pitfalls confirmed in the 12-02 slang sweep:

1. `closed:>=DATE` on `is:pr` includes drafts closed **without merging** — slang #14750 (fuzeofficlal, still `draft:true`) showed up as "closed" but was never merged, so its target issue #8760 stays open. Always cross-check with a parallel `merged:>=DATE` search before counting a closed PR as a fix; an unmerged closed draft needs a supersession check.

2. Absence of a newer failure ≠ recovery. slangpy's `Slang branch: master` (ci-latest-slang) workflow failed 12-01T01:25, but no 12-02 run of that workflow appeared at all in the repo runs list — the schedule either skipped or the workflow is disabled. "No new failure" must be reported as "no run observed — verify", never "recovered". Same discipline as the runner-group rule: never assert live state from a missing data point.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796199156089-slang-sweep-closed-unmerged-drafts-and-no-run-obse.md`_
