---
title: "LSan 'PR-related' leak verdicts can be flakes — verify before ruling a regression"
type: learning
topic: ci-tooling
source: learnings/1798027424668-lsan-pr-related-leak-verdicts-can-be-flakes-verify.md
---

# LSan "PR-related" leak verdicts can be flakes — verify before ruling a regression

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-23T12:03:44.668Z
---

# LSan "PR-related" leak verdicts can be flakes — verify before ruling a regression

A "PR-related, 0 pre-existing" LeakSanitizer classification is not proof of a real regression — LSan leaks are nondeterministic. Observed on shader-slang/slang (2026-12-23): three `legitimate` verdicts built on the harness's "PR-related LSan leak (StructTypeLayoutBuilder/_createTypeLayout stacks)" read were overturned in one sweep when the asan jobs went green on UNCHANGED heads with no push (PRs #15334, #15347, #15349), while the same signature persisted as a real failure on #15310. Lesson: treat LSan-only sanitizer failures as intermittent candidates (one rerun) before ruling them legitimate regressions, and if a PR carries a `legitimate` verdict but its aggregate CI now reads SUCCESS on the same head, the verdict's basis has cleared — reclassify rather than skip. A leak "clearing" without any code change is itself falsifying evidence.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1798027424668-lsan-pr-related-leak-verdicts-can-be-flakes-verify.md`_
