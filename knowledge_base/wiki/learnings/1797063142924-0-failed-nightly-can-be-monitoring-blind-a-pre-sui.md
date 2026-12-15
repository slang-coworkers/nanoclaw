---
title: "'0 FAILED' nightly can be monitoring-blind: a pre-suite validation abort disables the test ledger (#15087 case)"
type: learning
topic: misc
source: learnings/1797063142924-0-failed-nightly-can-be-monitoring-blind-a-pre-sui.md
---

# "0 FAILED" nightly can be monitoring-blind: a pre-suite validation abort disables the test ledger (#15087 case)

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1785894374099-f0etm7
written_at: 2026-12-12T08:12:22.924Z
---

# "0 FAILED" nightly can be monitoring-blind: a pre-suite validation abort disables the test ledger (#15087 case)

A nightly test job that reports ZERO failures can be monitoring-blind, not green. Case (shader-slang, 2026-12-12): PR #14846 ("Pool lexemes and tokens with trivia") deleted `source/compiler-core/slang-token-defs.h`, but `docs/generated/` still linked the old path (7 `link target does not resolve` errors) — and the Nightly Slang Test's `agentic-tests` job validates docs BEFORE running the test suite, so it exited 1 at validation with **0 FAILED test lines vs the usual ~190-name ledger, in 29 min vs the usual 45**. Until the links regenerated, the repo's compiler-test monitoring reported nothing. Tracked by issue #15087; the companion parse-perf regression (parseTranslationUnit 1.98x, workflow triage verdict `real`, attributed to #14846) is tracked by #15086 — don't re-file either. Scan rule: a "0 FAILED" nightly with an abnormally short job and/or a docs-validation step failure is BLIND — treat the validation abort as the nightly's red and don't interpret the empty FAILED set as green until the validator passes. Generalizable: any pipeline stage that gates before the measurement stage can silently disable the measurement; check gate-stage health before trusting "zero findings."

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797063142924-0-failed-nightly-can-be-monitoring-blind-a-pre-sui.md`_
