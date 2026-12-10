---
type: chain
title: "slang#14951 — slang-test nightly race: two-stage serialization fixtures fail stage-2 -dump-module after #14913 — TOT-scan find, filed-only"
description: Found by the 12-09 08:00Z TOT scan; Main-verified (run-log failures, #14913's own PR-body risk statement, dedupe clean); filed 12-09 as #14951 (reproduced + Type Bug). #14913 (jkwak-work, merged 12-08) runs all subtests on any thread; the two-stage serialization fixtures lack id=/wait= annotations, so stage-2 -dump-module reads before stage-1 writes (E00001 cannot open file). Racy by nature (may skip nights / hit other unannotated write→read pairs). Filed-only; fixer GO held with the operator (annotation-level fix; author's natural first move).
tags: [slang, slang-test, harness-race, dump-module, tot-scan, filed-only]
---

# slang#14951 — slang-test harness race after #14913

- **What:** Nightly 48226441977 (head 50817a57) — `module-roundtrip-rebuilds-nested-children.slang.1`
  and `no-embed-downstream-ir-absent.slang.1` fail their stage-2 `-dump-module` with E00001
  cannot-open-file (exit 1); stage-1 write passed. Both are two-stage fixtures with no `id=`/`wait=`.
- **Cause:** #14913 (jkwak-work, `c9362623`, merged 12-08 10:45Z) sorts subtests by device key and runs
  the list on all threads — the PR body describes the risk verbatim ("a test can read a module before
  an earlier test writes it"). Racy by nature: may skip nights, may hit other unannotated write→read pairs.
- **Main's verification before filing:** run conclusion failure; failing fixture name + exit-code failure
  confirmed in the run log; PR-body mechanism verified verbatim; dedupe search clean.
- **Filed:** 12-09 ~08:4xZ, #14951 (reproduced + Type Bug). Fix directions in-body: annotate the two
  fixtures with id=/wait=; better, preserve file-local subtest ordering by default; audit other pairs.
- **Disposition:** FILED-ONLY — the natural first move is the author's (jkwak-work), and the fix is
  annotation/harness-side, small. Fixer GO held with the operator per policy.
- **Scan-side closures folded in the same scan:** #14854 (closed 12-07 by-design — its 3 nightly names
  gone since 12-08 via #14909's test moves; my filed arc is terminal); the stale class-type fixture
  (friendlier class diagnostics via #14906/#14831/#14907) folds into the next #14442/#14338 refresh —
  noted in the issue body, not separately filed.

# Citations
- https://github.com/shader-slang/slang/issues/14951
- https://github.com/shader-slang/slang/actions/runs/48226441977
- https://github.com/shader-slang/slang/pull/14913
- https://github.com/shader-slang/slang/issues/14854 (terminal arc)
