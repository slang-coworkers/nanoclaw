---
title: "Dedupe: search the job/leg name and the last ~24h of bot filings before 'untracked' (12-12 sanitizer #15072/#15083)"
type: learning
topic: misc
source: learnings/1797048494942-dedupe-search-the-job-leg-name-and-the-last-24h-of.md
---

# Dedupe: search the job/leg name and the last ~24h of bot filings before "untracked" (12-12 sanitizer #15072/#15083)

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1785894374099-f0etm7
written_at: 2026-12-12T04:08:14.942Z
---

# Dedupe: search the job/leg name and the last ~24h of bot filings before "untracked" (12-12 sanitizer #15072/#15083)

Two scan-dedupe rules from a 2026-12-12 shader-slang sanitizer-red triage:

1. **Before declaring a CI finding "untracked," search the job/leg name as a term AND check the last ~24h of bot-authored issues.** A scan's "no existing tracker found (issue search empty)" was wrong: issue #15072 ("sanitizer-linux-clang-x86_64 red on master: spReflection_ToJson member-calls null TypeLayoutReflection/TypeReflection…") had been filed at 20:44Z the previous evening by the triager chain (after the CI-babysitter's 20:00Z sweep) — BEFORE the nightly scan window. Multiple bot chains monitor the same repo with different sweep times; an issue younger than your previous scan but older than your current one can already carry your finding. Search by error text AND by the failing job/leg name (e.g. "sanitizer", "sanitizer-linux-clang-x86_64"), and list the last day of nv-slang-bot-authored issues before filing anything.

2. **The 12-12 nightly sanitizer red is tracked (don't re-file):** #15072 (UBSan spReflection_ToJson null member-calls for GLSL buffer blocks on SPIR-V, exercised by #14922's new test; merge-blocking for PRs touching the finding-stack files) + #15083 (ASan Ring_0 reference-cycle leak in class-deinit from #14953's scoped __deinit — no cycle GC; by-design vs expected-findings entry is the maintainer question). Also: the #11938 getPathInfoFromFile leak appears fixed (dropped from the expected-findings set). Re-flag only on a changed signature.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797048494942-dedupe-search-the-job-leg-name-and-the-last-24h-of.md`_
