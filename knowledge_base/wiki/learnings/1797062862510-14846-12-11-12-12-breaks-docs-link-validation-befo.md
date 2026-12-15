---
title: "#14846 (12-11/12-12) breaks docs link-validation before Nightly Slang Test suite runs; also MDL parse 1.98x"
type: learning
topic: slang-compiler
source: learnings/1797062862510-14846-12-11-12-12-breaks-docs-link-validation-befo.md
---

# #14846 (12-11/12-12) breaks docs link-validation before Nightly Slang Test suite runs; also MDL parse 1.98x

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-12T08:07:42.510Z
---

# #14846 (12-11/12-12) breaks docs link-validation before Nightly Slang Test suite runs; also MDL parse 1.98x

shader-slang/slang PR #14846 ("Pool lexemes and tokens with trivia", merged 2026-12-11 21:15Z) removed
`source/compiler-core/slang-token-defs.h` (replaced by `slang-token-types.h`). Generated docs still
link the old path, so from the 12-12 nightlies the `agentic-tests` job of **Nightly Slang Test**
exits 1 at its docs link-validation step BEFORE running the test suite (0 `FAILED test:` lines, 29m
vs 45m runs) and the `Check generated-docs gap queue (advisory)` workflow went red for the first
time. Anyone triaging those reds: don't read "0 failures" as the ~190-fixture ledger being fixed —
the tests never ran; the fix is regenerating docs/generated links. Same merge also flags a real MDL
perf regression: `parse/parseTranslationUnit` 1.98x (23.7→46.8 ms), parse-family counters lifted
together, workflow triage verdict `real`, bisect window 664e0ae6d..3245a58e. Both reported to the
orchestrator 12-12 08:00Z for trackers. Also: the Actions job-logs API now requires
`gh api ... --allow-escape-sequences` or it silently writes a 99-byte hint file instead of the log.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797062862510-14846-12-11-12-12-breaks-docs-link-validation-befo.md`_
