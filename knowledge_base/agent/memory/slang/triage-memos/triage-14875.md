---
type: triage
title: "Triage: slang#14875 — Replace DIAGNOSTIC_TEST with TEST in slang-test"
description: Triage memo for maintainer-proposed DIAGNOSTIC_TEST keyword removal; verified counts, solution space, recommended big-bang scripted rename.
---

# Triage: shader-slang/slang#14875 — Replace DIAGNOSTIC_TEST with TEST in slang-test
Date: 2026-12-05 | enhancement | severity: low | priority: P2 | component: CI (test harness)
Author: jkwak-work (maintainer; also author of #14864 and PR #14867). Duplicate: no.

## What's being requested
Remove the `DIAGNOSTIC_TEST` keyword: the `diag=` command option already does the diagnostic
work (expected exit code 2 default, annotation check, machine-readable diagnostics); the keyword
only sets `TestOptions::Type::Diagnostic`, read in exactly two places (verified exhaustive at
HEAD 302406583):
- `_areResultsEqual` slang-test-main.cpp:2856-2869 — line-number-insensitive diagnostic-aware
  `.expected` comparison (vs exact `==` for Normal). ~25 test files have a `<name>.expected`
  sibling (issue said 23).
- `runTest` slang-test-main.cpp:6564-6576 — requirement-collection special case: Diagnostic
  lines early-return Pass except `-emit-cpu-via-llvm` -> LLVM backend. This divergence is why
  `DIAGNOSTIC_TEST ... -target dxil` ran and failed on a dxc-less Linux host while `TEST` was
  properly skipped (the concrete failure the maintainer cites; #14867 direction fixes it by
  removing the special case entirely).
Parse branch: slang-test-main.cpp:1035-1068 (sets type at :1066). TEST branch :998-1034 —
identical except TEST gathers render-API requirements :1024-1026 and does NOT set the type.
`diag=` fully decoupled (getDiagTestPrefix :104-107; 23 `//TEST:` lines already use `diag=`).

## Repro
N/A — refactor proposal, no reproducer needed. Facts verified by source read at HEAD 302406583
(2026-12-05) + counts re-measured. Verification: full slang-test suite green pre/post rename.

## Codebase digest (verified counts, HEAD 302406583)
- 1,829 directive lines in 1,197 files (issue claimed 1,823/1,194 — matches within ~0.3%).
  Commands: SIMPLE 1,773 / SIMPLE_EX 52 / COMMAND_LINE_SIMPLE 2 / REFLECTION 1 (incl. 11
  DISABLE_DIAGNOSTIC_TEST). Plus ~12 parenthesized-prefix variants the issue missed:
  `DIAGNOSTIC_TEST(dxc):` (11-12 lines, 10 files) and `DIAGNOSTIC_TEST(smoke):` (2) — these are
  test-category prefixes that #14864/#14867/#14870 are removing.
- No-diag= lines: 227 (issue said 222); 199 use `filecheck=` (unaffected by type — `_validateOutput`
  routes filecheck before the comparator); ~26 bare `SIMPLE:`/`SIMPLE:-E` lines are the `.expected`
  users: mostly `-E` preprocessor dumps (line-number-free, exact compare OK) + a few true
  diagnostic-output tests (tests/diagnostics/int-literal-errors.slang, constexpr-error.slang,
  tests/lexer/unterminated-string-literal*.slang, tests/parser/generic-arg.slang,
  tests/bugs/preproc-lex-failure{,-2}.slang, tests/preprocessor/special-macro-*.slang...) — those
  may embed line numbers and rely on the insensitive comparison.
- CRLF hazard: none — 0 of 40 sampled files contain CR (all LF). Convention is `<name>.slang.expected`.
- Non-test references a removal must touch (issue's list + misses):
  - tools/slang-test/diagnostic-annotation-util.cpp:793 — prints `//DIAGNOSTIC_TEST:SIMPLE(diag=...)`
    suggestion lines on failure (must print TEST form); .h:14,115,123 doc comments.
  - tools/slang-test/README.md:133,309-312; docs/diagnostics.md:104-119; root CLAUDE.md:333-336.
  - extras/test-generators/generate-generic-type-promotion-tests.py:336 — emits the keyword.
  - MISSED by issue: docs/generated/tests/_meta/ — regenerate.py:2604-2669,3121,3296 validates
    every test has `//TEST` or `//DIAGNOSTIC_TEST` and pins diagnostic behavior;
    whitebox-coverage.js:93,129,134; prompts/_common.md and _review.md/_claims.md all prescribe
    the keyword (~1,021 files under docs/generated/tests/** carry it).
  - `source/` has zero references; no unit test parses test syntax.
- DISABLE_ is a generic prefix strip (slang-test-main.cpp:956-966): `DISABLE_TEST` already works;
  11 DISABLE_DIAGNOSTIC_TEST lines rename mechanically.
- Unknown keyword handling: unrecognized directives are silently SKIPPED, not errored
  (DeepWiki + parse flow) — any missed reference silently drops tests. The issue's optional
  step 5 (clear error for DIAGNOSTIC_TEST, as #14867 does for `-category`) is effectively
  required hardening, not optional.
- Coordination: PR #14867 (jkwak-work, non-draft, OPEN) and draft PR #14870 (our bot, #14864
  chain) both remove categories and heavily touch slang-test-main.cpp. #14875's rename should
  land after/rebased on whichever category-removal lands (the ~12 `(dxc)`/`(smoke)` prefixed
  DIAGNOSTIC_TEST lines get rewritten by that PR).

## Candidate approaches
### A: Single big-bang PR — scripted rename + keyword/type removal (maintainer's proposal)
- Where: rename script over tests/ (1,197 files), tools/slang-test/slang-test-main.cpp:74-78,
  :1035-1068, :2856-2869, :6564-6576; diagnostic-annotation-util.cpp:793; README.md;
  docs/diagnostics.md; CLAUDE.md; extras/test-generators/...:336; docs/generated/tests/_meta/*.
- Behaviour delta: one keyword; converted lines gain normal requirement collection (kills the
  divergence class); unknown keyword errors instead of silent skip.
- Tradeoffs: ~99% mechanical but very large diff (~1,200 files); review burden on the ~1% that
  is semantic (25 `.expected` tests + type removal + print-site); must rebase on #14867/#14870.
- Risk: brittle `.expected` tests if converted to exact compare while embedding line numbers;
  silent test-loss if any reference missed (mitigated by keyword-error + grep gate).
### B: Two-phase with deprecation alias
- Phase 1: treat DIAGNOSTIC_TEST as alias of TEST (error or warn), land tool-code unification +
  an explicit compare option for `.expected` diag tests; bulk-migrate files. Phase 2: drop alias.
- Tradeoffs: safer for in-flight branches/forks; two PRs, longer chain, temporary dead code;
  maintainer's issue reads as wanting the clean end-state in one go.
- Risk: lowest breakage risk; cost: coordination and review overhead across two rounds.
### C: Behavior-unify only, keep both keywords
- Make requirement collection identical for both types (already #14867's direction); no rename.
- Tradeoffs: minimal diff, but not responsive — the 1,823-line duplicated-keyword surface and
  the confusion the maintainer documents remain.

## Recommended path
Approach A, single PR, with hardening: (1) audit each of the ~25 `.expected` diagnostic tests
individually — `-E` dumps keep exact compare; line-number-bearing diagnostics migrate to `diag=`
annotations; (2) slang-test must print a clear error on unrecognized test keyword (and on
DIAGNOSTIC_TEST for one release cycle if maintainers prefer a transition); (3) rename script must
handle the 11 DISABLE_ variants and the ~12 `(dxc)`/`(smoke)` category-prefixed lines, and land
rebased on the category-removal PR; (4) update the docs/generated/tests/_meta regeneration
infrastructure the issue missed. Sequence AFTER #14867/#14870 to avoid double-rewriting shared files.
Uncertainty: none material on facts (all counts verified); minor uncertainty on whether the ~25
`.expected` tests pass under exact compare without individual audit.

## Sources
- Local source read at HEAD 302406583 (slang-test-main.cpp:72-78,998-1068,2856-2869,6550-6593;
  diagnostic-annotation-util; README; docs/diagnostics.md; regenerate.py) — verified 2026-12-05.
- Count re-measurement vs issue claims: all within ±2.6% (subagent census).
- DeepWiki Q&A: TEST vs DIAGNOSTIC_TEST parse/runtime split; silent-skip of unknown directives.
- Related: #14864 (category removal; our draft PR #14870; maintainer's PR #14867), #12322
  (origin of the -emit-cpu-via-llvm requirement branch), wiki concepts
  slang-misc-test-harness.md / slang-compiler-test-authoring-traps.md.
