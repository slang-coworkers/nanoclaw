---
type: chain
title: "slang#15086/#15087 — #14846 (lexer pooling) breaks parse perf (1.98x) + docs validation — TOT-scan finds, filed-only"
description: Found by the 12-12 08:00Z TOT scan; Main-verified (run conclusions, dedupe clean, old file 404s + new file exists + stale refs in docs/generated); filed 12-12 as #15086 (parse perf) and #15087 (docs links), both reproduced + Type Bug. Both trace to #14846 (tangent-vector, merged 12-11 21:15Z). Perf one is author/bisect terrain; the docs one is mechanical (regenerate links) and blocks nightly test monitoring — fixer GO offered to the operator for it.
tags: [slang, lexer-pooling, parse-perf, docs-validation, regression, tot-scan, filed-only]

## #15087 RESOLVED 12-15

#15153 (jkwak-work, "Regenerate design docs for the lexeme and token rewrite") merged 12-14
23:59Z (commit 879fc21c5) — restored the docs links; the 12-15 nightly agentic-tests ran its full
suite again (205-name ledger = the usual stale-fixture churn from the 3 blind nights, all output-shape
mismatches, zero crashes). Resolution comment posted on the issue (7728052077); close left to
maintainers. #15086 (parse perf) remains open/tracked — the 12-15 MDL nightly still shows the exact
1.98x parseTranslationUnit signature.
---

# #14846 fallout — two regressions (12-12)

**#15086 — MDL perf parse regression.** Nightly 48935040396 (head 3245a58e): parseTranslationUnit
1.98x (23.7→46.8ms), parse family coherent (frontEndExecute 1.23x, compileInner 1.20x, 12 warnings),
workflow triage verdict `real` (window 664e0ae6de..3245a58e9b). Suspect #14846 (only lexer-infra commit
in the window; mechanism on-point). Confidence high real / medium-high attribution. Author
(tangent-vector) fix-or-revert is the natural first move; perf-bisect workflow is the alternative.
Dedupe clean (no parseTranslationUnit issue).

**#15087 — docs/generated stale links.** #14846 deleted source/compiler-core/slang-token-defs.h
(replaced by slang-token-types.h); docs/generated still links the old path → 7 hard
"link target does not resolve" errors. Consequence: the Nightly Slang Test agentic-tests job exits 1 at
docs validation BEFORE its test suite runs — nightly test monitoring is blind until regenerated; the
"Check generated-docs gap queue (advisory)" workflow also reds for the first time ever. Fix is
mechanical (regenerate links to the new path). Main verified: old file 404s, new file exists, stale
references grep'd in glossary.md / 01-lex-preprocess.md / module-map.md / _meta/regenerate.md.

**Disposition:** FILED-ONLY per policy. #15086: author's first move. #15087: mechanical and
time-sensitive (blinds nightly monitoring) — fixer GO offered to the operator (recommendation).

**12-14 update (#15087):** maintainer jhelferty-nv handed #15087 to jvepsalainen-nv (assignee; "Sami believes
it should be fixed whenever we regen the generated tests", comment 7709683579, 18:31Z). Human owns the fix —
the fixer GO is moot; disposition now maintainer-driving.

**Scan notes folded in:** pr-15081's queue commit hit a 26-second infra death (apt 403 from
packages.microsoft.com "noble InRelease no longer signed") — if check-ci evicts #15081 it needs a
human requeue; that's the maintainer-authored sanitizer-fix PR for #15072/#15083.

# Citations
- https://github.com/shader-slang/slang/issues/15086
- https://github.com/shader-slang/slang/issues/15087
- https://github.com/shader-slang/slang/pull/14846
- https://github.com/shader-slang/slang/actions/runs/48935040396
