---
type: chain
title: "slang#15083 — sanitizer ASan leak in class-deinit (Ring cycle; #14953 __deinit doesn't collect cycles) — TOT-scan find, filed-only"
description: Found by the 12-12 04:00Z TOT scan (its Finding 2; Finding 1 was already tracked by #15072, triager-filed 20:44Z 12-11 — the scan's dedupe missed it); Main-verified run conclusion + expected-findings machinery before filing; filed 12-12 as #15083 (reproduced + Type Bug). ASan 2×24B Ring_0 leak from Ring_x24init_0/testCycle_0 in the class-deinit test added by #14953 (csyonghe, merged 12-11) — reference cycle, scoped __deinit has no cycle GC. Maintainer call: by-design → expected-findings entry, or cycle collection intended. Also noted: 4 stale expected-findings patterns (incl. #11938 getPathInfoFromFile) appear fixed — refresh the file.
tags: [slang, sanitizer, asan-leak, class-deinit, expected-findings, tot-scan, filed-only]
---

# slang#15083 — sanitizer class-deinit Ring leak

- **What:** Nightly Slang Sanitizer Test 48917313882 (head a9bedbea) red 12-12 — first red since 12-07.
  Finding 2: ASan leak — 2×24B `Ring_0` from `Ring_x24init_0()`/`testCycle_0()` in `class-deinit`, a test
  added by #14953 (csyonghe, "Add __deinit to classes...", merged 12-11 05:15Z). Ring→Ring reference cycle;
  the new scoped-lifetime `__deinit` does not collect cycles.
- **The maintainer question (in the issue):** by-design (no cycle GC today) → expected-findings entry,
  or cycle detection is intended scope for the class-lifetime work. It gates the nightly red meanwhile.
- **Also folded in:** 4 stale expected-findings patterns matched nothing this run (incl. #11938's
  `getPathInfoFromFile` leak — appears fixed); the file needs refreshing on triage.
- **Finding 1 (UBSan null-pointer member calls in slang-reflection-json.cpp, via #14922's new test):
  NOT filed here — already tracked by #15072** (triager-filed 20:44Z 12-11, regression+reproduced labels;
  the babysitter's 20:00Z sweep caught the red before the scan window). The scan's "no existing tracker"
  claim was a dedupe miss; its memory was corrected.
- **Main verification before filing:** run 48917313882 conclusion=failure; the sanitizer-nightly
  expected-findings machinery confirmed in the log ("Warn about stale expected-findings patterns that
  matched nothing"); dedupe clean (the Ring search surfaced only unrelated #10683/#11200).
- **Disposition:** FILED-ONLY per policy — the by-design ruling is csyonghe/maintainer terrain. Fixer
  GO held with the operator.

- **CLOSED 2026-12-14 17:58Z (Terminal):** jkwak-work closed #15083 as resolved by **PR #15081** (merged 12-12 12:11Z,
  "Fix the nightly sanitizer failures from class cycles and SSBO reflection") — comment 7708746598. The maintainer ruling
  landed on the by-design side: the Ring cycle leak is **intended** and was added to `cmake/lsan-suppressions.txt`
  (expected-findings approach). The held fixer GO is moot — the maintainer fixed it themselves. The stale
  expected-findings refresh note went out with the closure. Webhook dispositioned 12-14: no dispatch (own Terminal
  filing, resolution arrived); see the #15072 record for the sibling half of PR #15081.

# Citations
- https://github.com/shader-slang/slang/issues/15083
- https://github.com/shader-slang/slang/actions/runs/48917313882
- https://github.com/shader-slang/slang/issues/15072
- https://github.com/shader-slang/slang/pull/14953
- https://github.com/shader-slang/slang/issues/11938
