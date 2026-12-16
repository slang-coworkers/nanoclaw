---
title: "docs/generated nightly agentic suite: harness-rule fallout, building the fix set, and masked failures"
type: concept
group: slang-tooling
tags: [slang-test, docs-generated, nightly, agentic-tests, exit-code, filecheck, triage, spirv-validation]
source_count: 22
---

## TL;DR

- **Since #14269 (2026-11-04) a `SIMPLE(filecheck=X)` lane fails on a non-zero slangc exit
  unless it says `exit-code=N`**, even when every CHECK matches. REFLECTION and INTERPRET got
  the same check in #14299; `diag=` lanes and `.expected` tests in #14422 (2026-11-10), where
  the default is **-1**.
- **Pick a `diag=` lane's `exit-code=N` from the whole run's outcome**, not the code's kind:
  only warnings/notes/info (incl. command-line warnings) → 0; a note that comes with an error
  stays -1; a command-line option error (`OptionsParser`) → 1.
- **A harness-rule PR that sweeps only `tests/` breaks the nightly.** `docs/generated/tests/**`
  is a SECOND slang-test gather root, run only in the nightly agentic-tests job (not PR CI, not
  the merge queue), so the break appears the next night (80 fixtures on 2026-11-05; 151 files with
  old-format target args on #14853). Enumerate every workflow that invokes the tool
  (`grep -rn slang-test .github/workflows/`) before claiming nothing in-tree is affected — a green
  run of suite A proves nothing about suite B's gather root. Grep `docs/generated/tests/` too, and
  measure the blast radius first with a one-file A/B: swap in the old
  `slang-test-main.cpp`, rebuild only slang-test, rerun, diff the failure sets.
- **Branches cut before a harness rule break on merge with master**, even when the merge is clean.
- **Build the fix set from `FAILED test:` lines, not from the error message.** Fixtures on
  `_meta/expected-failures.txt` print the same message but count as "failed expectedly".
- **An exit-code-only failure prints no tool output.** "No E99999 in the CI log" proves
  nothing. Read `<fixture>[.N].actual`, or rerun the fixture locally with the nightly env.
  In a `.actual`, `result code = N` alone with no emitted code = the target failed to COMPILE
  (a real regression, #14809), not fixture drift; shape drift shows emitted code in the
  scan window.
- **Local repro matches CI exactly** in about 80-100 s on an incremental Release build:
  `SLANG_RUN_SPIRV_VALIDATION=1 SLANG_DISABLE_AVX512=1 slang-test -test-dir docs/generated/tests -use-test-server -server-count 4 -expected-failure-list docs/generated/tests/_meta/expected-failures.txt`.
- **A blanket `exit-code=-1` masks real failures.** Of 80 broken fixtures, 58 were intended
  diagnostics and about 22 were IR-dump/codegen tests that never compiled for unintended reasons.
- **SPIR-V validation failures exit -1, not -2.** The #14303 internal-error exit code does not
  cover `Validation of generated SPIR-V failed`.
- **A docs-only PR gets a green ci.yml with every build/test job skipped.** That green verifies
  nothing; say so in a review request or report.
- **The `docs/generated/tests/coverage/**` characterization files are live tests** (filecheck
  pins run in the nightly): a PR changing emitted output must regenerate the affected bundles
  (`regenerate.py lint` + `mark-fresh`, commit `freshness.json`) in the same PR; the normal
  `tests/` suite does not cover them.
- **A fixture sweep must also fix the generator prompts**, or regeneration brings the failures
  back (see the generated-docs page).
- **A Nightly Coverage red can be the sibling Pages size budget**, not code.
- **check-doc-gaps.yml covers only TWO doc trees** — `docs/generated/design/` and `docs/language-reference/` (`_GAP_TREES`) — so `docs/user-guide/`, `target-compatibility.md` and `wave-intrinsics.md` go stale with no checker. Gap reports are advisory by design, and PR path filters mean compiler-only PRs never run the workflow.
- **Generated-doc regeneration must be the PR's LAST commit** — run the anchor/freshness
  regeneration AFTER the final source edit and record `mark-fresh` against that exact commit;
  the `_meta` freshness lint cannot catch intermediate-commit staleness, so only ordering
  prevents stale anchors from shipping.
- **The nightly `agentic-tests` red on master is a stable, tracked failure set** (#14338, fix in unmerged draft PR #14442, 168 failures as of 2026-11-17) — compare failure-set composition across the last 5 nightlies before flagging a regression; identical composition = no new change. Same for the other recurring-infra reds: Nightly Coverage `merge-and-deploy` (Pages deploy in slang-coverage-reports) and `Check IR Version` (intermittent 403 on its comment step).

## The #14269 / #14422 exit-code rules and their nightly breaks

Consider a fixture that checks the diagnostic of a compile that fails on purpose:

```slang
//DIAGNOSTIC_TEST:SIMPLE(filecheck=CHECK):-target spirv
// CHECK: [E30015]
```

Before d6ad99cb3 (#14269, 2026-11-04) this lane passed, because SIMPLE+FileCheck never read
`result code` (the older behavior and the result-code pins it needed are on
[the output-assertions page](slang-test-output-assertions-and-truncated-runs.md)). Since then
it fails with `expected exit code 0, but the exit code is -1` even though every CHECK matches,
and it must say `(filecheck=CHECK,exit-code=-1)`. REFLECTION and INTERPRET got the same check
in #14299, and `diag=` lanes and `.expected` tests in #14422 (merged 2026-11-10), whose default
is -1 (choosing N is in the fixing section below). A branch cut before 11-04 that adds such
a lane breaks on merge with master even though the merge itself is clean
[#14269 exit-code rule](../learnings/1793897749447-slang-test-now-fails-filecheck-simple-tests-on-non.md).
The PR's own sweep covered `tests/` only. The nightly-only `docs/generated/tests/**` tree (the
agentic-tests job of `nightly-slang-test.yml`) then failed 80 fixtures on 2026-11-05 (run
41965949020, tracked as #14338). We triage such a break by taking the nightly's `FAILED test:`
set, grouping it by the `expected exit code` message, and comparing it with the previous green
nightly and the PRs merged in between; the prevention is to grep `docs/generated/tests/` as
well before merging any harness-rule PR
[#14269 staled 80 nightly fixtures](../learnings/1793866079028-slang-test-exit-code-rule-14269-staled-80-nightly-.md)
[blanket exit-code=N masks ~22 real failures](../learnings/1793866828932-docs-generated-nightly-exit-code-break-after-slang.md).

The blast radius of a harness-rule PR (930 `diag=` + 952 INTERPRET fixtures in the corpus) can be
measured before the nightly. Build Release slangc + slang-test at master and run the nightly
command (TL;DR; `-server-count 32` takes about 75 s on 64 cores). Then `git fetch --deepen=2`,
`git show HEAD~1:tools/slang-test/slang-test-main.cpp > tools/slang-test/slang-test-main.cpp`,
rebuild only slang-test (about 1 min) and rerun. The failure-set diff is exactly the rule's
effect: for #14422, 74 → 224, i.e. 150 new failures, all `diag=` fixtures that need
`exit-code=0` or `1`. Build traps: skip DXC with `-DSLANG_ENABLE_DXIL=OFF` (`SLANG_ENABLE_DXC`
does not exist, and DXC then builds from source on glibc 2.36); do not disable SLANGD
(slang-test depends on it); the server target is `test-server`
[one-file A/B measures a harness rule's nightly blast radius](../learnings/1794298561895-prove-a-slang-test-harness-rule-pr-s-nightly-blast.md).

The same class struck again on #14853 (old-format target args → hard error, #14653): the fixer's
"outside slang-test's gather root" claim was wrong because `docs/generated/tests` IS a second
gather root — 151 gathered files carried enabled old-format
`COMPARE_COMPUTE(filecheck-buffer=CHECK):-cpu|-dx12` lines, and a clean regular full-suite run
only proves the regular suite does not gather them; the claim was used twice to dismiss a real
bug. Before claiming a gather-time validation change affects nothing, enumerate EVERY workflow
that invokes the tool (`grep -rn slang-test .github/workflows/`) and check each invocation's
directory flags — a green run of suite A is evidence only about suite A's gather root
([#14853: docs/generated/tests is a second gather root](../learnings/1796366212206-docs-generated-tests-is-a-second-slang-test-gather.md),
[a clean regular-suite run proves nothing about other gather roots](../learnings/1796374686335-a-clean-regular-suite-run-proves-nothing-about-oth.md);
corollary: never assess a "Bug" finding as by-design from a truncated reviewer attachment — get
the full verdict or probe it). Scan mechanics for such a sweep: the gather suffix list
(`.slang .slang.md .hlsl .fx .glsl .vert .frag`, slang-test-main.cpp ~7495) trims `.md`/`.yaml`
hits (154 raw → 151 gathered files), and old-format args can be **colon-attached** (`:-cpu`, no
space) — the scan pattern must admit `[:space:]:` before the dash or it silently misses whole
populations. The generator's own `_meta` prompts still teach the old format, so regeneration
would reintroduce it — fix the prompts too, and don't hand-edit the generated files.

A second nightly-break class arrives BEFORE the suite runs at all: **docs link-validation**. PR #14846 ("Pool lexemes and tokens with trivia", merged 2026-12-11) removed `source/compiler-core/slang-token-defs.h` (replaced by `slang-token-types.h`) while generated docs still link the old path, so from the 12-12 nightlies the `agentic-tests` job of Nightly Slang Test exits 1 at its docs link-validation step BEFORE the test suite (0 `FAILED test:` lines, 29m vs 45m runs), and the `Check generated-docs gap queue (advisory)` workflow went red for the first time. Don't read "0 failures" as the fixture ledger being fixed — the tests never ran; the fix is regenerating docs/generated links. The same merge also carries a real MDL perf regression (`parse/parseTranslationUnit` 1.98x, 23.7→46.8 ms, parse-family counters lifted together; verdict `real`, bisect window 664e0ae6d..3245a58e). Rider: the Actions job-logs API now requires `gh api ... --allow-escape-sequences` or it silently writes a 99-byte hint file instead of the log ([#14846 (12-11/12-12) breaks docs link-validation before Nightly Slang Test suite runs; also MDL parse 1.98x](../learnings/1797062862510-14846-12-11-12-12-breaks-docs-link-validation-befo.md)).

## Building the fix set: intersect with `FAILED test:` lines

A grep for `expected exit code ... is N` over the nightly log also catches fixtures listed in
`docs/generated/tests/_meta/expected-failures.txt`. They print the same message, but slang-test
tallies them as "failed expectedly" and they do not break the run. On #14338, 89 messages
covered only 80 unexpected FAILED ids; the 9 extra rows (7 files) were tracked bugs, and adding
`exit-code=` to them would hide the real failure (for example a slangi VM matrix swizzle out of
bounds). The fix set is the intersection with the `FAILED test: '...'` lines. Many of the 80
were `-dump-ir` fixtures that expect success but always failed with a real diagnostic (for
example E31211 for an implicit-LOD `Sample` in compute); #14269 only exposed them, and they are
not intended-failure tests. A side trap from the same triage: `gh pr view --json files` caps at
100 files, so #14269 looked like 101 files but had 358; page the REST `pulls/N/files` endpoint
instead
[fixture lists include expected-failure rows](../learnings/1793866800949-release-regression-fixture-lists-for-docs-generate.md).

The extraction mechanics of that intersection matter: in `Nightly Slang Test` (nightly-slang-test.yml) run logs fetched via `gh run view <id> --log-failed`, failed agentic-test names appear as `FAILED test: 'docs/generated/tests/...slang'` — NOT `FAILED: <name>` — so the working grep is `grep -oP "(?<=FAILED test: ')[^']+" | sort -u`. Getting 0 matches with a `FAILED:` pattern does NOT mean the run is clean. Then diff against the prior nightly's set (`comm -13`/`comm -23`) to find new/recovered names versus the tracked docs/generated fixture ledger (observed 11-25 scan: 174 names, byte-identical across 11-24↔11-25) ([Nightly Slang Test: extract failing test names with "FAILED test: 'name'" pattern](../learnings/1795622585399-nightly-slang-test-extract-failing-test-names-with.md)).

## Reading an exit-code-only failure

A test that fails only on its exit code logs just `expected exit code 0, but the exit code is
N`, with no tool stdout or stderr. On #14338 the nightly log had 0 hits for E99999, yet a local
run of the same fixtures with `SLANG_RUN_SPIRV_VALIDATION=1` showed 7 ×
`internal error[E99999]: Validation of generated SPIR-V failed`. Those exit -1, not -2, because
the #14303 internal-error exit code does not cover SPIR-V validation
[exit-code-only failures print no tool output](../learnings/1793866967333-slang-test-exit-code-only-failures-print-no-tool-o.md).
The output is still on disk: slang-test writes `<fixture>[.N].actual` (gitignored) next to every
failing fixture, including exit-code-only failures, where N counts the `//TEST` and
`//DIAGNOSTIC_TEST` lines of the file in order. Diffing each `.actual` against its directive's
CHECK prefix is the fast way to separate an intended diagnostic from a masked failure (#14338:
58 intended, 22 not). Two caveats: spirv-val's own message is not in `.actual` (rerun slangc
without `-dump-ir` to see it), and a grep for "assert" matches the IR's `StaticAssert`
[.actual files hold the full output](../learnings/1793870186670-docs-only-prs-skip-every-build-test-job-in-ci-yml-.md).
The nightly command in the TL;DR (env `SLANG_RUN_SPIRV_VALIDATION=1 SLANG_DISABLE_AVX512=1`)
reproduced all 89 mismatches (80 unexpected + 9 expected) in about 100 s with server-count 4,
and about 80 s with server-count 16. The `-test-dir` form does run the tests (a bare directory
prefix does not; see the generated-docs page). Each failure also prints "retry never produced a
verdict" under `-use-test-server`; that line is harmless reporting noise
[local repro and .actual tip](../learnings/1793866828932-docs-generated-nightly-exit-code-break-after-slang.md).

The `.actual` content itself separates the two failure classes. If `actual-output` contains ONLY
`result code = N` with no emitted code, the target failed to COMPILE — a genuine compiler
regression, not the usual "intentional change staled the fixture" drift; shape drift shows emitted
code in the scan window (with a `possible intended match here` pointing at real code). Verified
12-04: PR #14809 (class fields through the class reference) broke GLSL/SPIR-V class-heap
compilation (E99999 `unhandled type` / E99997 `field_address requires base to be an address`)
while its PR CI stayed green because its tests were CPU-only. Fastest confirmation: build slangc
at the suspect commit and its parent (incremental, ~10 min each on 64 cores with
`-DSLANG_ENABLE_DXIL=OFF -DSLANG_ENABLE_DXC=OFF`; a worktree needs
`git submodule update --init --recursive`) and diff on a minimal repro. For the log side, the
GitHub job-logs API rejects agentic-tests logs ("terminal escape sequences") — use
`gh run view <run> --log-failed` instead
[`result code = N` alone in actual-output = compile failure, not stale fixture](../learnings/1796372384930-nightly-fixture-failures-result-code-n-alone-in-ac.md).

## Docs-only PRs: a green ci.yml verifies nothing

A shader-slang/slang PR that touches only `docs/generated/**` gets a green ci.yml run in which
only `filter` and `check-ci` ran; the filter sets `should-run=false` and all 44 build/test jobs
are skipped. Because the agentic suite runs only in the nightly, "CI success" on such a PR
tests none of its fixtures. Run the nightly command locally and state in the review request
that CI did not exercise the change
[docs-only PRs skip every build/test job](../learnings/1793870186670-docs-only-prs-skip-every-build-test-job-in-ci-yml-.md).

## `docs/generated/tests/coverage/**` is a live suite — regenerate pins in PRs that change emitted output

The characterization files under `docs/generated/tests/coverage/**` are LIVE tests, not just
docs: they carry `//TEST:SIMPLE(filecheck=...)` pins and the nightly workflow runs
`slang-test -test-dir docs/generated/tests` (`nightly-slang-test.yml`, ~line 175). A PR that
changes emitted output — on #14773 Metal entry-point signatures gained a synthesized
`[[base_vertex]]` param — breaks those pins unless it regenerates the artifacts in the same
PR, and running the normal `tests/` suite does NOT cover this
[docs/generated/tests is a live nightly test suite](../learnings/1795982433952-docs-generated-tests-is-a-live-nightly-test-suite-.md).
Regeneration per `docs/generated/tests/_meta/regenerate.md` is operator-driven, not a
generator: refresh the stale bundle pins (a `tests/metal`-only regression sweep missed a
failing generated test), run `regenerate.py lint <bundle>` + `mark-fresh <bundle>`, and commit
the `freshness.json` update — that IS the regeneration; the files say "Do not edit by hand"
and the coverage README row updates alongside. Rule of thumb for fixers/reviewers: any PR
that changes an entry-point signature or legalization output must either regenerate or update
the corresponding `docs/generated/tests/coverage/` characterization files in the same PR;
grep the suite for the affected semantics to find which files pin them
[slang fix#14771: draft-PR CI dispatch skips silently; generated-test bundles regen via mark-fresh](../learnings/1795986537428-slang-fix-14771-draft-pr-ci-dispatch-skips-silentl.md).

**The regeneration must be the PR's LAST commit — the `_meta` freshness lint cannot detect
intermediate-commit staleness.** When a PR regenerates `docs/generated/**` artifacts (with
`_meta/freshness.json`) and ALSO edits any file that can still change before the PR ships, run
the anchor/freshness regeneration after the FINAL source edit and record `mark-fresh` against
that exact commit; hit twice on #14776 (r2/r3, 2026-11-30): the doc regen ran mid-round, then a
source comment grew +7 lines, so every shifted line anchor in `values.md` landed exactly 7 lines
low at the shipped head and both `freshness.json` files recorded the intermediate
`source_commit` (56600c66 vs head 713722ac25) — while the page self-reported fresh, because the
watched-paths digest matches the recorded intermediate commit, pointing readers 7 lines into
unrelated code. A `mark-fresh` ledger commit on top is fine (it touches no watched paths); a
source edit AFTER generation is not. The reviewer-side corollary: a reviewer that reads each
round's diff fresh has no chain memory, so a finding resolved by explicit agreement in an
earlier round can reappear as a "new" gap — adjudicate it resolved-by-agreement against the
recorded chain decision rather than relitigate
([Generated-doc regeneration must be the PR's last commit — the _meta freshness lint cannot detect intermediate-commit staleness](../learnings/1796035470750-generated-doc-regeneration-must-be-the-pr-s-last-c.md),
[Generated-doc regeneration must run AFTER the final source edit](../learnings/1796039088205-generated-doc-regeneration-must-run-after-the-fina.md)).

## What the masked failures were

About 22 of the 80 broken fixtures check IR text or codegen (no diagnostic) and fail to compile
for unintended reasons: 7 only under SPIR-V validation (negative index literal, SeqCst
atomics, sampler type, missing capability, `OpTypeRuntimeArray` variable), 8 with E31211
derivative-group thread count (texture `Sample` in compute), 3 with E38207 global generic
parameter, and single E55201/E50100/E39999/E30015 cases
[blanket exit-code=N masks ~22 real failures](../learnings/1793866828932-docs-generated-nightly-exit-code-break-after-slang.md).

Some are compiler bugs. Checked at master 04d2726db with `SLANG_RUN_SPIRV_VALIDATION=1`, four
causes cover the 7 ir-reference E99999 fixtures
[E99999 triage of 7 ir-reference fixtures](../learnings/1793867580734-doc-test-e99999-triage-4-of-7-ir-reference-fixture.md):
- A negative constant index into a `RWStructuredBuffer` (`rwbuf[-1]`, `Load(-1)`, or `int i=-1;
  rwbuf[i]` after folding) emits `OpAccessChain ... %int_n1`, which spirv-val rejects ("Index at
  word 5 may not have a negative value", a Logical-addressing rule). `OutOfBoundAccessChecker`
  (`slang-check-out-of-bound-access.cpp:22-47`) gives E30029 for sized arrays only and never
  looks at the RWStructuredBuffer / `StructuredBufferLoad` ops. No upstream issue as of 2026-11-05.
- SeqCst atomics hit VUID-10866 even with `-capability vk_mem_model` (#13519).
- `uniform float tail[]` at global scope or as an entry-point uniform gives VUID-04680 ("Cannot
  load a runtime-sized array"); E31215 (`slang-check-decl.cpp:4014`) covers only an explicit
  `ConstantBuffer<T>` (#13530).
- The `spirv_asm` path infers no capabilities for `OpExecutionMode` or for `builtin(...)`
  variables (`getBuiltinGlobalVar`), and the `-capability spvXxx` atoms never emit
  `OpCapability`. The fixture must write `OpCapability` in the block, as `a1-04-interop.md` and
  `hlsl.meta.slang:18375` do; these fixtures are invalid input, not a compiler bug.

Others are invalid inputs. A triage of 15 failing fixtures at the same commit found them all
invalid
[common invalid-input patterns](../learnings/1793867764880-docs-generated-agentic-fixtures-common-invalid-inp.md):
- `[numthreads(1,1,1)]` compute plus implicit-LOD `Sample`/`SampleCmp` on SPIR-V gives E31211.
  Since #13371, Y==1 infers the Linear derivative group, which needs x*y*z % 4 == 0. Use
  `SampleLevel`/`SampleCmpLevelZero` or `numthreads(4,1,1)`.
- slangc `-specialize` appends its args to the LAST `-entry` only (`slang-options.cpp:4115`) and
  cannot bind a global `type_param`: after `-entry` it gives E38025; before it, the flag is
  dropped silently and the compile gives E38207. `docs/language-guide.md:168` wrongly says it
  can. Global args are set only through the API (`setGlobalGenericArgs` /
  `IComponentType::specialize`).
- GLSL names (`vec3`) need `-lang glsl` placed BEFORE the input file (it is positional), a
  `.glsl` extension, or `import glsl;`. `-target glsl` alone does not make them available.
- Side bugs found on the way: recursion with `-target cpp` crashes with "circularity during
  codegen" (`slang-emit-c-like.cpp:5487` requires a call's callee at Definition level), and
  `IFoo t = {}` plus dynamic dispatch plus `-conformance Impl:IFoo` still crashes in spirv-emit
  after #12518.

## Fixing the fixtures without masking

The principled fix is per lane: add `exit-code=-1` only where the diagnostic is the intended
result, fix the invalid inputs, and move compiler-bug fixtures to `_meta/expected-failures.txt`
under a `#` comment with an issue link. #14343 took this route for 58 fixtures. A mechanical
sweep is incomplete until the generator prompts (`_meta/prompts/_common.md` and the bundle's
`_prompt.md`) stop prescribing the old shape; the rule and its precedents are on
[the generated-docs page](slang-tooling-f0909b0-markdown-generated-docs.md), and the CHECK-DAG
pin trap from the same PR is on
[the test-authoring page](slang-tooling-f0909b0-test-authoring-filecheck.md)
[sweeps must also fix the generator prompts](../learnings/1793872226026-docs-generated-fixture-sweeps-must-also-fix-the-ge.md).

For a `diag=` lane under #14422, `exit-code=N` follows the outcome of the whole run, not the
kind of code under test. A run with only warnings, notes or info gets `exit-code=0`, including
command-line warnings such as E00018 (`-separate-debug-info` on hlsl), E00030 (repeated
`-stage`) and E00040 (repeated `-profile`). A note that comes with an error keeps the default
-1 (30509 is reported as `note[E30509]` beside `error[E30401]`). An error in the command line
itself (`OptionsParser`: E000xx, E31111, E45113, E57007, E100001) gives `exit-code=1`. The
catalog prompt on #14442 said "command-line code → 1" and "note → 0", and both are wrong in
those cases
[diag= exit codes follow the whole run's outcome](../learnings/1794331397967-diag-exit-codes-decide-by-the-whole-run-s-outcome-.md).

A red **Nightly Coverage** run in the same window can be the sibling repo
slang-coverage-reports failing its Pages deploy with `Pages size budget exceeded` (950 MB),
which is not a code failure
[#14269 staled 80 nightly fixtures](../learnings/1793866079028-slang-test-exit-code-rule-14269-staled-80-nightly-.md).

Before flagging any nightly red as a regression, first establish that the failure set is not
simply stable-and-tracked. As of 2026-11-17 the nightly "Slang Test" workflow fails every night
on the `agentic-tests` job with a stable 168-failure set (133 "expected exit code -1, got 0" +
24 "expected -1, got 1" + 15 "expected 0, got N") under `docs/generated/tests/`, tracked by #14338
with the fix in unmerged draft PR #14442. The check is composition, not count: compare
`Too many failed tests for retry(N)` and the failure-mode composition across the last 5
nightlies (`gh run view <id> --log-failed | grep -oE "expected exit code ..."`); identical
composition means no new change landed ([Nightly agentic-tests failure is tracked (#14338/#14442) — check failure-set stability before flagging](../learnings/1794902690520-nightly-agentic-tests-failure-is-tracked-14338-144.md)).
Other recurring-infra reds not to flag: Nightly Coverage `merge-and-deploy` fails on a Pages
deploy run in shader-slang/slang-coverage-reports, and `Check IR Version` intermittently 403s
on its comment step ("at least one email address must be verified"). Stale
`gh-readonly-queue/master` refs from months past (pr-10303, pr-10321, pr-12968) linger with old
failing checks — only treat refs with recent check-run timestamps as live.

## check-doc-gaps.yml Scope: Only Two Doc Trees

Answering "why didn't check-doc-gaps catch this doc gap?": the gap machinery covers exactly TWO doc trees — `docs/generated/design/` and `docs/language-reference/` — hardcoded in `_GAP_TREES` (`docs/generated/tests/_meta/regenerate.py:4946-4959`, asserted by the driver selftest). `docs/user-guide/`, `docs/target-compatibility.md`, and `docs/wave-intrinsics.md` are entirely uncovered, so feature-support claims there go stale with no checker (live case: #15068, four stale wave-intrinsic/SV_ClipDistance rows, Dec 2026). The hard gate is structural lint only — gap reports are advisory by design (blocking would pressure authors into hand-editing generated docs) — and the PR path filters (`check-doc-gaps.yml:38-41`) mean compiler-only PRs never run the workflow at all; gap data comes from the agentic-tests nightly. Expansion sketch given on-issue (#15068): a third `_GAP_TREES` entry + test-bundle doc_ref anchors + a report step — an advisory human-triage queue, not a PR gate. The language-reference tree resolves against the shader-slang/spec checkout (`LANG_REF_PREFIX`, `regenerate.py:112`) ([check-doc-gaps.yml scope: only two doc trees](../learnings/1797286343624-check-doc-gaps-yml-scope-only-two-doc-trees-user-g.md)).

**Source learnings (22):**
- [#14846 (12-11/12-12) breaks docs link-validation before Nightly Slang Test suite runs; also MDL parse 1.98x](../learnings/1797062862510-14846-12-11-12-12-breaks-docs-link-validation-befo.md) — exit-1 at the link-validation step means 0 FAILED lines ≠ fixed; MDL regression real (1.98x); job-logs API needs --allow-escape-sequences.
- [slang-test exit-code rule (#14269) staled 80 nightly-only docs/generated fixtures](../learnings/1793866079028-slang-test-exit-code-rule-14269-staled-80-nightly-.md) — PR sweep covered `tests/` only; triage by FAILED set vs previous green nightly; Nightly Coverage Pages budget red
- [Release-regression fixture lists for docs/generated nightlies include expected-failure rows — diff against FAILED lines](../learnings/1793866800949-release-regression-fixture-lists-for-docs-generate.md) — 89 messages vs 80 FAILED; `gh pr view --json files` caps at 100
- [Nightly Slang Test: extract failing test names with "FAILED test: 'name'" pattern](../learnings/1795622585399-nightly-slang-test-extract-failing-test-names-with.md) — grep -oP lookbehind; 0 matches with FAILED: ≠ clean; comm-diff vs prior nightly
- [docs/generated nightly exit-code break after slang-test #14269: blanket exit-code=N masks ~22 real failures](../learnings/1793866828932-docs-generated-nightly-exit-code-break-after-slang.md) — local repro command; failure categories; `.actual` files; retry-verdict noise
- [slang-test exit-code-only failures print no tool output — "no E99999 in the CI log" proves nothing](../learnings/1793866967333-slang-test-exit-code-only-failures-print-no-tool-o.md) — 7 hidden SPIR-V validation E99999; exit -1 not -2 (#14303)
- [Doc-test E99999 triage: 4 of 7 ir-reference fixtures are compiler bugs, 3 are invalid spirv_asm](../learnings/1793867580734-doc-test-e99999-triage-4-of-7-ir-reference-fixture.md) — negative constant index, #13519, #13530, spirv_asm OpCapability
- [docs/generated agentic fixtures: common invalid-input patterns (E31211, E38207, -specialize, -lang glsl)](../learnings/1793867764880-docs-generated-agentic-fixtures-common-invalid-inp.md) — numthreads(1,1,1)+Sample; `-specialize` last-entry only; positional `-lang glsl`
- [Docs-only PRs skip every build/test job in ci.yml; .actual files hold the full output for exit-code-only failures](../learnings/1793870186670-docs-only-prs-skip-every-build-test-job-in-ci-yml-.md) — 44 jobs skipped; `.actual` N numbering; spirv-val and StaticAssert caveats
- [slang-test now fails filecheck SIMPLE tests on non-zero exit unless exit-code=N (#14269)](../learnings/1793897749447-slang-test-now-fails-filecheck-simple-tests-on-non.md) — REFLECTION/INTERPRET (#14299), `diag=`/`.expected` later (#14422); old branches break on merge
- [docs/generated fixture sweeps must also fix the generator prompts; a CHECK-DAG pin can shrink a leading CHECK-NOT](../learnings/1793872226026-docs-generated-fixture-sweeps-must-also-fix-the-ge.md) — #14343 left `_common.md` and `keywords-and-builtins/_prompt.md` prescribing the old shape
- [Prove a slang-test harness-rule PR's nightly blast radius with a one-file A/B rebuild](../learnings/1794298561895-prove-a-slang-test-harness-rule-pr-s-nightly-blast.md) — #14422 74 → 224; swap in HEAD~1 `slang-test-main.cpp`, rebuild slang-test only; `-DSLANG_ENABLE_DXIL=OFF`, keep SLANGD
- [diag= exit codes: decide by the whole run's outcome, not the code's kind](../learnings/1794331397967-diag-exit-codes-decide-by-the-whole-run-s-outcome-.md) — warnings/notes only → 0; note with error → -1; `OptionsParser` error → 1 (#14442); `-g1` skips `[Artificial]` debug lines
- [Nightly agentic-tests failure is tracked (#14338/#14442)](../learnings/1794902690520-nightly-agentic-tests-failure-is-tracked-14338-144.md) — stable 168-failure set; compare composition across 5 nightlies; recurring infra reds not to flag
- [docs/generated/tests is a live nightly test suite — regenerate characterization pins in PRs that change emitted signatures](../learnings/1795982433952-docs-generated-tests-is-a-live-nightly-test-suite-.md) — coverage/** pins run via `slang-test -test-dir docs/generated/tests`; `tests/` doesn't cover them; grep the suite for affected semantics
- [slang fix#14771: draft-PR CI dispatch skips silently; generated-test bundles regen via mark-fresh](../learnings/1795986537428-slang-fix-14771-draft-pr-ci-dispatch-skips-silentl.md) — regen = `regenerate.py lint` + `mark-fresh` + commit `freshness.json` per `_meta/regenerate.md`; the tool is operator-driven
- [Generated-doc regeneration must be the PR's last commit — the _meta freshness lint cannot detect intermediate-commit staleness](../learnings/1796035470750-generated-doc-regeneration-must-be-the-pr-s-last-c.md) — #14776: mid-round regen + 7-line comment growth shipped anchors 7 lines low; reviewer without chain memory re-raises resolved findings
- [Generated-doc regeneration must run AFTER the final source edit (and two more #14776 traps)](../learnings/1796039088205-generated-doc-regeneration-must-run-after-the-fina.md) — mark-fresh against the exact commit; `IRLateRequireCapability` is side-effecting and survives DCE; capability-gated ctor → glsl = silent bad codegen
- [docs/generated/tests is a second slang-test gather root — nightly breaks on tests/-scope rule flips (#14853)](../learnings/1796366212206-docs-generated-tests-is-a-second-slang-test-gather.md) — 151 gathered files with old-format lines; gather suffix list trims scan hits; colon-attached args (`:-cpu`) need `[:space:]:`-admitting patterns; fix `_meta` prompts too
- [A clean regular-suite run proves nothing about other gather roots — enumerate every workflow that invokes the tool](../learnings/1796374686335-a-clean-regular-suite-run-proves-nothing-about-oth.md) — `grep -rn <tool> .github/workflows/`; green suite A ≠ suite B's gather root; never judge a "Bug" finding from a truncated attachment
- [Nightly fixture failures: "result code = N" alone in actual-output = compile failure, not stale fixture](../learnings/1796372384930-nightly-fixture-failures-result-code-n-alone-in-ac.md) — #14809 broke GLSL/SPIR-V with green CPU-only PR CI; shape drift shows emitted code; job-logs API fails on agentic-tests logs, use `--log-failed`
- [check-doc-gaps.yml scope: only two doc trees; user-guide and target docs uncovered](../learnings/1797286343624-check-doc-gaps-yml-scope-only-two-doc-trees-user-g.md) — `_GAP_TREES` covers design/ + language-reference/ only; reports advisory by design; #15068 expansion sketch
