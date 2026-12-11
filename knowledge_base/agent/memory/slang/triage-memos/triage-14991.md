---
type: triage
---
# Triage: shader-slang/slang#14991 — Add a nightly workflow that runs the CI tests with compiler options
Date: 2026-12-10 | feature-request | medium | P2 | CI (+ tools/slang-test)

## What's being requested
A nightly GH workflow that runs the same slang-test suite as ci.yml once per forced compiler
option: `-disable-non-essential-validations`, `-minimum-slang-optimization`, `-g0..-g3`,
`-O0..-O3`, `-obfuscate`. Plus: matching flags in slang-test (slangc names), and one skip-list
file per option (`tests/skip-force-<opt>.txt`, format of `tests/skip-list-debug.txt`).
Author: jkwak-work (MEMBER). No labels, no comments, Type blank.

## Repro
N/A (feature). Verification = run slang-test with each new flag and confirm the flag reaches
every spawned slangc command line and the skip entries are honored.

## Codebase digest (file:line pointers)
- slang-test option parse chain: `tools/slang-test/options.cpp:176`; fields `options.h:35-190`;
  help `options.cpp:46-124`.
- `-O0..-O3` ALREADY slang-test flags: `options.cpp:417-420` → `Options::defaultOptimizationLevel`
  (`options.h:120-122`), default `-O0`; injected at index 0 only if the test has no explicit -O:
  `SlangTest::addDefaultSlangOptimization` `tools/slang-test/slang-test-optimization-options.h:78-84`
  (13 call sites). Render tests: `addDefaultRenderTestSlangOptimization` :141 via `-Xslang`.
- Per-test cmdline choke point: `_initSlangCompiler` `tools/slang-test/slang-test-main.cpp:2586-2645`
  (sets exe slangc, already injects `-verbose-paths` :2592 and every `-capability` :2595-2599);
  spawn via `spawnAndWait` :2356; same argv feeds exe/in-process/test-server modes.
- slangc flag names confirmed in `source/slang/slang-options.cpp`: `-O*` :906-909, `-g*` :891-894,
  `-obfuscate` :910-913, `-minimum-slang-optimization` :535-538, `-disable-non-essential-validations` :539-542.
- Skip list: `-skip-list`/`-exclude-list` `options.cpp:612-625`; loader `_readTestListFile`
  `options.cpp:131-163` (per-line, `#` comments, trim, Path::simplify); file-prefix match
  `shouldRunTest` `slang-test-main.cpp:7687-7701`; subtest match (pre-dispatch)
  `slang-test-main.cpp:7471-7487` + `source/core/slang-test-tool-util.cpp:268-300`.
  Model file `tests/skip-list-debug.txt`; wired in `.github/workflows/ci-slang-test.yml:236`.
- Expected-failure (alternative): `options.cpp:575-610`, exact-match reclassify AFTER run
  `tools/slang-test/test-reporter.cpp:818-821,1080-1085`; cannot suppress crashes (README.md:106-110).
- **Skip accounting caveat**: skip-list skips are invisible in totals (only verbose log
  `slang-test-main.cpp:7480-7485`); mass skipping shows "100% passed". Ignored counts DO print
  (`test-reporter.cpp:828-870`).
- CI: `ci.yml` NOT reusable, no matrix; delegates to `ci-slang-test.yml` (reusable,
  `workflow_call` :4, inputs :5-35) and `ci-slang-test-container.yml` (:4-19). slang-test argv
  built as bash array `ci-slang-test.yml:154-247` (exec :247; container variant :132-204).
  Adding `extra-slang-test-args` input = ~5-line passthrough each, NOT structural surgery.
- Nightly precedent: `cmake-options.yml` (weekly, schedule+dispatch wrapper, matrix from
  `.github/cmake-options-matrix.json` via fromJSON at `cmake-options-build.yml:111-113`);
  many nightlies exist (coverage 0 2, sanitizer 0 2, slang-test(agentic) 0 4, falcor 0 5,
  vkglcts 07:00); stagger policy documented README.md:235-256 (workflows README).
- CI never passes `-O0..-O3` to slang-test today (grep: only sanitizer -O0 for a C file).

## Constraints
- **nv-slang-bot[bot] CANNOT push `.github/workflows/*.yml`** (no App workflows permission;
  rejected at push). Workflow YAML = maintainer-pushed. Bot ships: slang-test C++, skip files,
  and `.github/compiler-options-matrix.json` (NOT under workflows/, pushable).
- ~5,900 test files; forced arg affects thousands of spawns; diag/golden tests will newly fail
  under `-g3`/`-obfuscate` → skip lists will be sizeable; first runs seed them (issue says so).

## Candidate approaches
### Approach A: per-flag slang-test options + auto skip-list (ISSUE'S LETTER — recommended)
  - Where: flags in `options.cpp:176` chain + `options.h`; injection in `_initSlangCompiler`
    `slang-test-main.cpp:2586`; auto-load `tests/skip-force-<opt>.txt` via `_readTestListFile`
    keyed on active flag; render path via `slang-test-optimization-options.h:141`.
  - Behaviour delta: slang-test gains `-g0..-g3`, `-obfuscate`, `-disable-non-essential-validations`,
    `-minimum-slang-optimization` (O-levels exist); each forces the arg + its skip file.
  - Tradeoffs: self-documenting, one flag per nightly job; matches maintainer spec; ~10 parse
    entries but all feed one shared injection helper. Larger than B.
  - Risk: semantics choice (below); skip-list seeding churn.
### Approach B: generic pass-through (`-append-slangc-arg`, repeatable)
  - Where: one option → append in `_initSlangCompiler`; workflow pairs option with
    `-skip-list tests/skip-force-<opt>.txt` via the matrix JSON.
  - Tradeoffs: ~50 lines, future-proof (covers #11988-style needs if expressible); but
    diverges from the issue's prescribed shape; CI must carry the pairing.
  - Risk: arg-order edge cases (mitigate: insert at index 0 per
    `slang-test-optimization-options.h:74-77` rationale).
### Approach C: CI-only — RULED OUT as whole answer
  - Only `-O0..-O3` rows possible (flags exist); `-g`/`-obfuscate` need slang-test changes.
  - Could still be step 0 for the -O rows if maintainers want immediate coverage.

## Open design point (needs maintainer settle, flagged in comment)
"Force" vs "insert-if-absent": existing `-O*` flags are default-if-absent (a test's explicit
-O wins). Issue text says "adds the option to the command line of each test". Recommend
insert-if-absent for `-g`/`-O` (tests pinning a level keep it — they test that level) and
plain append for boolean flags; jkwak-work to confirm.

## Recommended path
A, per the maintainer's spec, over one shared injection helper in `_initSlangCompiler`:
- Suspected files: `tools/slang-test/options.{h,cpp}`, `tools/slang-test/slang-test-main.cpp:2586`,
  `tools/slang-test/slang-test-optimization-options.h`, 9-11 new `tests/skip-force-*.txt`.
- Verify: `./build/Release/bin/slang-test -g3 -v tests/compute/` shows `-g3` on every spawned
  slangc line; an entry in `tests/skip-force-g3.txt` is skipped; same for other flags.
- Accept when: all listed flags accepted+propagated+skip-honored; slang-test suite green with
  none of the flags set (no behavior change without flags).
- Size: ~120-160 changed lines (excl. skip-file contents) → stack: PR1 slang-test mechanism+flags;
  PR2 skip-file seeds from first runs; PR3 (maintainer-pushed) nightly-compiler-options.yml +
  matrix JSON + `extra-slang-test-args` passthrough in ci-slang-test(-container).yml.

## Related (not duplicates)
- #11988 nightly with SpvOpt enabled — same pattern, would share the mechanism.
- #12247 slang-test -O3 has 79 failures with spirv-opt suite-wide — seeds skip-force-O3 thinking.
- #13125 CI validation levels L0/L1/L2 — umbrella this slots into.
- #14091, #14004 known -obfuscate bugs — initial skip-force-obfuscate.txt entries or fixed first.
- #7497 obfuscation/debug-info test coverage — related gap.

## Sources
Local checkout digests (options/skip/CI subagents) + DeepWiki (confirms: no generic pass-through
today; ci-slang-test.yml reusable; cmake-options.yml weekly matrix pattern) + gh issue search.
Judgment call: proceeded despite "core team + no reproducer" skip rule — that rule targets bug
reports; this is a maintainer-authored feature request with full spec + acceptance criteria.
