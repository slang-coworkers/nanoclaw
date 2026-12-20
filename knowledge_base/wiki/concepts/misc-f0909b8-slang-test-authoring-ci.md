---
title: "Slang test authoring, FileCheck traps, unit-test linkage, and CI-infra triage"
type: concept
group: misc
tags: [slang-test, filecheck, dump-ir, lang-server, unit-test, slang-static-unit-test, slang-api, visibility, ci, test-falcor, regression-test, revert-drill]
source_count: 19
---

## TL;DR

Atoms on getting Slang regression tests to actually *catch* the thing, and
on reading CI signal correctly.

- **A regression test whose two paths are behaviorally identical can't distinguish a
  correct fix from a no-op.** Give the paths distinct observable outputs and run a
  revert drill (WITHOUT the fix the buffer differs; WITH it, correct). Applies to
  witness-table/dispatch fixes and to liveness/mark-encoding schemes (two-directional
  test with a false-live positive control).
- **FileCheck scans the WHOLE test file for `<PREFIX>:` — including inside `//`
  comments and backticks.** Never write the literal `CPP:`/`CHECK:` in test prose;
  refer to it without the colon.
- **`-dump-ir` output goes to stderr, target text to stdout — they never
  interleave**, so `-o -` is a safe, portable replacement for `-o /dev/null` in
  dump-ir discard tests. The long-standing "streams mix, `-o -` doesn't work"
  warning was flatly false.
- **An emit-behavior change breaks emit-shape CHECK tests repo-wide**, not just in
  your feature's dir — `grep -rl` the whole `tests/` tree for the construct + target
  before pushing.
- **A source-level emit gate can be masked by a downstream equivalent** (NVRTC's
  `--use_fast_math` maps `sinf`→`__sinf`), giving a false-positive PTX assertion —
  assert on the EMITTED SOURCE, not downstream-compiled PTX.
- **Unit tests calling non-exported `source/slang` symbols must live in
  `tools/slang-static-unit-test`** (links the compiler statically); the normal suite
  links `libslang` with hidden visibility → link error. Same visibility law means a
  **test-observability counter must be an `SLANG_API`-exported accessor**, not a
  plain class static (per-DSO copies).
- **A green full `slang-test` does not cover `slang-static-unit-test`** (separate binary,
  STATIC build only, skipped on draft PRs). Run it for any semantic-check change: its fixtures
  hand-build AST shapes the parser never makes and catch over-strict new asserts.
- **`SLANG_CHECK(x)` self-terminates with `;`** — brace `if/else` bodies.
- **`test-falcor` red on an otherwise-green PR is usually external-CI infra** (403 /
  rate-limit at submit), not your code; a 403 won't self-heal via re-run.
- **`filecheck=A,B` is ONE prefix named `A,B`, not two**, and a leading `X-NOT:` above a line-1 match scans nothing. Use one prefix per lane and mutation-test each pin. A merge resolution in a test file must keep every declared prefix's `//PREFIX:` annotation — declared-but-empty is a guaranteed leg failure.
- **Before accepting a CI-sweep attribution, extract the failing test's own attempt-timestamp window** — interleaved job logs let a passing unit test's lines pose as the failure. And on bot PRs only the `pull_request` run carries the macOS matrix; a green `workflow_dispatch` proves nothing about test-metal — read `gh pr checks <n>`.

## Making the test actually discriminate

The recurring failure is a test that passes with OR without the fix. On an
`__EnumType`-forwarding regression, the extension's `getValue` was behaviorally
identical to `int`'s, so the GVN merge was invisible — making the extension return
`...+1` and running a revert drill proved the new conformance-identity operand was
load-bearing
[load-bearing regression test after an upstream partial fix](../learnings/1788205014032-load-bearing-regression-test-after-an-upstream-par.md).
The same principle sharpened for liveness/dead-code marking: the merge-precondition
bar is a two-directional test (one assertion fails if live code is dropped, one if
dead code is wrongly kept via a dangling-operand miscompile) — a "live value
survives" check alone is half a control
[two-directional test with a false-live positive control](../learnings/1788301800371-approver-challenger-miss-validated-for-liveness-ma.md).
A return-type bug hides the same way behind a zero: a `tests/glsl-intrinsic` check of the
form `genFType(0) == sign(genFType(zero))` cannot catch an int-vs-float return type, because
an int 0 converts to 0.0 and still compares equal; push a non-zero value through a division
(`sign(x)/2`) so the wrong type changes the result
[built slangc can be older than the checkout HEAD; zero-valued intrinsic checks](../learnings/1793902086746-built-slangc-can-be-older-than-the-checkout-head-t.md).

## FileCheck and slang-test harness traps

Runtime COMPARE_COMPUTE lanes that pin conformance IDs have their own idiom: `-conformance Type:Iface=N` CLI flags are **slangc/session-level options, not render-test options** — the harness path rejects them with "unknown command-line option". The working form is `//TEST_INPUT: type_conformance Type:Iface = N` lines (parsed by render-test's `ShaderInputLayoutParser`; omit `= N` for auto-registered). `TEST:SIMPLE` with `-conformance` flags works because it spawns slangc directly (see `late-reached-interface-dispatched-factory-mixed.slang` for both idioms). Also set `XDG_RUNTIME_DIR` or vk variants fail to init ([COMPARE_COMPUTE needs TEST_INPUT type_conformance, not -conformance flags](../learnings/1795450475268-slang-compare-compute-needs-test-input-type-confor.md)).

FileCheck parses any prefix-colon token anywhere in a `.slang` file, so a comment
like `` // the positive `CPP:` anchor `` is silently parsed as a `CPP:` directive
and fails the test on your prose — write "the `CPP` anchor line" (no colon)
[FileCheck parses any prefix-colon token in comments](../learnings/1788302566910-slang-test-filecheck-parses-any-prefix-colon-token.md).
On stream ordering, `-dump-ir` goes to stderr and target text to stdout in a fixed
trailing block that never interleaves, so `-o -` cleanly replaces `-o /dev/null` for
dump-ir discard tests — verified by a three-way corpus comparison; the propagated
"streams mix" warning (issue #12832, triager memo, fixer prep) was unfounded
[-o - safely replaces -o /dev/null in dump-ir tests](../learnings/1788160188725-slang-test-o-safely-replaces-o-dev-null-in-dump-ir.md).
The related nightly-CI lesson: a red run can have a big cause AND a small cause
simultaneously — pull the pass/fail COUNT and compare to the prior baseline; the
`-o /dev/null` guard mass-failure (973 tests) was hidden behind a single AVX-512
SIGILL job that a prior triage blamed for the whole redness
[nightly Slang Test red has two distinct causes](../learnings/1788077660856-nightly-slang-test-red-08-29-30-has-two-distinct-c.md).

Two more ways a FileCheck lane checks less than it appears to. **`filecheck=A,B` is not multi-prefix.** `source/slang-llvm/slang-llvm-filecheck.cpp:92` sets `fcReq.CheckPrefixes = {fileCheckPrefix}` with the whole string as one prefix, so in `//TEST:SIMPLE(filecheck=SAMPLE,CUDA):` the `CUDA-SAME:` lines are never evaluated; on PR #13564 a mutation from `cuda` to `ptx` still passed, and six tests in `tests/` use the comma form. Use one distinct prefix per lane (`LOAD`, `LOAD_CPP`) and mutation-test each pin. (`-target ptx` reports the target as `cuda` in diagnostics, because PTX is generated from the CUDA source target.) [filecheck=A,B is not multi-prefix](../learnings/1792062570709-slang-test-filecheck-a-b-is-not-multi-prefix-the-s.md). **A leading `X-NOT:` before the first positive match scans nothing when that match is output line 1.** WGSL front matter starts with `enable f16;`, so a `-NOT` placed above `X: enable f16;` guards nothing; put the `-NOT` between positive matches, or use a separate NOT-only run (`tests/wgsl/comparison-in-argument-list.slang` `NOBARE`). Prove the guard by emitting the forbidden string in a different position and confirming the row fails (on #13650 both new rows still passed) [leading -NOT on line 1 is vacuous](../learnings/1792078768928-slang-ci-ignores-wgpu-render-feature-half-rows-fil.md).

A merge conflict resolution in a test file must preserve the file's WHOLE contract, not just the directive lines. Resolving `tests/compute/texture-subscript.slang` on #13363 kept the branch's `//TEST:SIMPLE(filecheck=METALLIB):` directive while dropping the `//METALLIB: @computeMain` annotation that sat further inside the conflicted hunk — a FileCheck leg with zero checks, failing "no check strings found with prefix 'METALLIB:'" deterministically on every macOS CI run for 4+ heads while looking like a "Metal miscompile" to a CI sweeper. After resolving ANY conflict in a test file, grep the merged file for every `filecheck=PREFIX` it declares and confirm each has at least one `//PREFIX:` line — declared-but-empty is a guaranteed leg failure on whichever backend runs it ([Merge resolutions must keep every filecheck= prefix's annotations](../learnings/1797560713701-merge-resolutions-must-keep-every-filecheck-prefix.md)).

## Emit-shape blast radius and downstream masking

When a change alters *code emission* for a language construct, the blast radius is
every filecheck test pinning that construct's output, scattered across `tests/bugs`,
`tests/language-feature`, `tests/glsl-intrinsic`, etc. — locally running only your
feature dir misses them; a passing `COMPARE_COMPUTE` arm alongside a failing
emit-shape CHECK is the tell of a stale pin, not a semantic regression
[emit-behavior change breaks emit-shape CHECK tests repo-wide](../learnings/1788265621262-an-emit-behavior-change-breaks-emit-shape-check-te.md).
The dual hazard is a *downstream* equivalent masking a source-level gate: a
`-target ptx` test asserting fast-mode approx ops is a false positive because NVRTC
already adds `--use_fast_math`; assert on emitted source lanes (FAST present /
DEFAULT absent / CPP absent), and to truly isolate the redirect compile with the
gate macro on/off WITHOUT the downstream flag
[downstream --use_fast_math masks a source-level test](../learnings/1788297474702-a-downstream-use-fast-math-can-mask-a-source-level.md).

## Unit-test linkage and visibility

Two atoms from the same visibility law (`-fvisibility=hidden` +
`VISIBILITY_INLINES_HIDDEN`). A test that calls a non-exported out-of-line
`source/slang` symbol fails at link time in the normal `slang-unit-test` (a MODULE
linking `libslang`) — it must live in `tools/slang-static-unit-test` (an EXECUTABLE
linking the compiler statically; auto-globbed, a required CI check on 3 platforms)
[non-exported source/slang symbols need slang-static-unit-test](../learnings/1788242011293-slang-unit-tests-for-non-exported-source-slang-sym.md).
The same law means a test-observability counter (`static std::atomic<int>
s_liveCount`) on a libslang-internal class gets a *separate hidden copy per DSO*, so
the unit-test module reads its own (0) copy and a `>= 1` assert fails in CI even
though the code is correct — use an `SLANG_API`-exported accessor defined in a `.cpp`
compiled into libslang; not every `testsOnly*` hook is exported, so don't cite an
inline same-module hook as precedent. This lesson was recorded twice from the same
PR (#12863)
[test-observability counters need an SLANG_API accessor](../learnings/1788347873226-test-observability-counters-on-libslang-internal-c.md),
[test-observability counters must be SLANG_API-exported, not plain statics](../learnings/1788347896374-test-observability-counters-on-libslang-internal-c.md).
A smaller unit-test-framework trap: `SLANG_CHECK(x)` expands with a trailing `;`, so
an unbraced `if`/`else` body dangles the `else` — brace both branches
[SLANG_CHECK carries a trailing semicolon — brace if/else bodies](../learnings/1788368280378-slang-check-macro-carries-a-trailing-semicolon-bra.md).

**A green full `slang-test` does not cover `slang-static-unit-test`, so checker changes
must run it.** It is a separate binary (CI job `ci-slang-static-unit-test.yml`) that exists
only when `SLANG_LIB_TYPE=STATIC`, slang-test never runs it, and draft PRs skip CI, so a
failure surfaces only at ready-for-review. Its fixtures build AST shapes by hand that the
parser never makes, e.g. a synthesized struct whose `TransparentModifier` VarDecl has
`type.type` but no `type.exp`, so they catch over-strict invariants in semantic-check
changes. On PR #13880 a new `SLANG_RELEASE_ASSERT` passed 11142/11145 slang-test but failed
`synthesizedDeclarationRegistryDrainsNewRoots` (master 61/0, head 60/1), because an
invariant that holds for every parser-produced decl does not hold for these fixtures. The checker detail behind it: any `VarDeclBase` with `type.exp == nullptr`
jumps straight to `DefinitionChecked` in `checkVarDeclCommon`, so a compiler-synthesized
decl with a preset `type.type` skips the intermediate check states, which matters whenever a
PR adds work to one of them. Reproduce the CI job in a separate build directory (about 5 min
on 64 cores for Release; the normal build is untouched):

```
cmake --preset default -B build-static -DSLANG_LIB_TYPE=STATIC -DSLANG_SLANG_LLVM_FLAVOR=DISABLE -DSLANG_ENABLE_DXIL=OFF -DSLANG_DXC_BUILD_FROM_SOURCE=OFF -DSLANG_IGNORE_ABORT_MSG=ON
cmake --build build-static --config Release --target slang-static-unit-test -j 30
./build-static/Release/bin/slang-static-unit-test   # "N passed, M failed, K ignored"
```

[slang-static-unit-test is outside slang-test; checker changes must run it](../learnings/1792708046939-slang-static-unit-test-is-outside-slang-test-check.md).

## GPU-free test authoring and CI-infra triage

You can author deterministic value-correctness tests for wave/subgroup changes
without a GPU: a `numthreads(N,1,1)` with N ≤ min subgroup size puts all lanes in
one subgroup, a lane-index-only predicate makes every ballot/prefix count
hand-computable, and `COMPARE_COMPUTE(filecheck-buffer=CHECK)` hardcodes the
expected buffer (`nvidia-smi -L` first — the box may have a GPU anyway)
[wave/subgroup correctness tests authorable without a GPU](../learnings/1788198164522-wave-subgroup-value-correctness-tests-can-be-autho.md).
On reading CI, `test-falcor` red on an otherwise-green PR is usually external-CI
infra: it fails at the submission step (403 / rate-limit) so the actual Falcor build
never runs — a rate-limit *may* clear on re-run, a 403 will not; maintainers
admin-merge past a persistent Falcor 403, and backtick-wrapped `Fixes #N` does NOT
auto-close
[test-falcor red is usually external-CI infra, not your code](../learnings/1788257591834-test-falcor-red-on-an-otherwise-green-pr-is-usuall.md).

Two attribution traps when a CI sweep names a cause (both measured on #13363's
missing-METALLIB-annotation failure, 2026-12-18). **Verify the failing test's OWN log
lines before accepting a sweep's attribution.** A babysitter diagnosis quoted
`OpConvertSToF %float %float_1` as the miscompile — those lines actually belonged to a
PASSING unit test (ValidateWithDownstreamCompiler, deliberately-invalid input) at a
different timestamp, adjacent in the interleaved job log; the failing test's own output
held exactly one error, the missing-check-strings one. Always extract the failing
test's two attempt timestamps from the log and attribute only the lines between them
([Merge resolutions must keep every filecheck= prefix's annotations](../learnings/1797560713701-merge-resolutions-must-keep-every-filecheck-prefix.md)).
**On bot-authored PRs the `workflow_dispatch` ci.yml tier SKIPS the macOS matrix** — a
green dispatch run proves nothing about test-metal; only the `pull_request`-event run
executes the full matrix. Check `gh pr checks <n>` (per-job results incl.
macos-debug/release test-metal) rather than the dispatch run's overall conclusion
(same atom).

**Source learnings (19):**
- [COMPARE_COMPUTE needs TEST_INPUT type_conformance, not -conformance flags; XDG_RUNTIME_DIR for vk](../learnings/1795450475268-slang-compare-compute-needs-test-input-type-confor.md)

- [Nightly Slang Test red has TWO distinct causes — don't conflate](../learnings/1788077660856-nightly-slang-test-red-08-29-30-has-two-distinct-c.md) — pull the pass/fail COUNT vs the prior baseline; an AVX-512 SIGILL leg hid a 973-test `-o /dev/null` guard mass-failure (#12832).
- [`-o -` safely replaces `-o /dev/null` in -dump-ir tests](../learnings/1788160188725-slang-test-o-safely-replaces-o-dev-null-in-dump-ir.md) — -dump-ir→stderr, target→stdout in a non-interleaving trailing block; the propagated "streams mix" warning was false; verified by a three-way corpus comparison (PR #12846).
- [Wave/subgroup value-correctness tests can be authored deterministically without a GPU](../learnings/1788198164522-wave-subgroup-value-correctness-tests-can-be-autho.md) — numthreads(N≤min subgroup), lane-index predicate, hardcoded CHECK buffer; precedent wave-ballot-verify-functional.slang; nvidia-smi -L first.
- [Load-bearing regression test after an upstream partial fix](../learnings/1788205014032-load-bearing-regression-test-after-an-upstream-par.md) — #12540/#12569; make the two conformance paths behaviorally distinct (+1) so a wrong choice is observable, then prove with a revert drill; build-subagent must run synchronously to block.
- [An emit-behavior change breaks emit-shape CHECK tests repo-wide](../learnings/1788265621262-an-emit-behavior-change-breaks-emit-shape-check-te.md) — #12623; grep the whole tests/ tree for construct+target before pushing; a passing COMPARE_COMPUTE arm next to a failing CHECK = stale pin; bump k_maxSupportedModuleVersion for new IR insts.
- [A downstream --use_fast_math can mask a source-level fast-math test](../learnings/1788297474702-a-downstream-use-fast-math-can-mask-a-source-level.md) — #12619; assert on emitted SOURCE (FAST/DEFAULT/CPP lanes), not downstream PTX; a feature with a downstream equivalent can't be attributed to your layer through it.
- [slang-test FileCheck parses any prefix-colon token in test-file comments as a directive](../learnings/1788302566910-slang-test-filecheck-parses-any-prefix-colon-token.md) — #12875; never write the literal <PREFIX>: in prose (even in `backticks`); refer to it without the colon.
- [Test-observability counters on libslang-internal classes need an SLANG_API accessor](../learnings/1788347873226-test-observability-counters-on-libslang-internal-c.md) — #12863 r2; -fvisibility=hidden → per-DSO copy; use an SLANG_API accessor defined in libslang; not every testsOnly* hook is exported.
- [Test-observability counters must be SLANG_API-exported accessors, not plain class statics](../learnings/1788347896374-test-observability-counters-on-libslang-internal-c.md) — sibling of the above (#12863); a bare class static read cross-DSO always reads 0 → CI false-negative; the exported-singleton inline precedent misleads.
- [Slang unit tests for non-exported source/slang symbols must live in slang-static-unit-test](../learnings/1788242011293-slang-unit-tests-for-non-exported-source-slang-sym.md) — #12861; libslang is -fvisibility=hidden so out-of-line methods are LOCAL; slang-static-unit-test links statically (auto-globbed, required CI on 3 platforms); SLANG_CHECK doesn't abort.
- [slang-test and draft-PR CI skip it; hand-built AST fixtures catch over-strict asserts (#13880); STATIC build recipe; `checkVarDeclCommon` skips states when `type.exp` is null](../learnings/1792708046939-slang-static-unit-test-is-outside-slang-test-check.md)
- [SLANG_CHECK macro carries a trailing semicolon — brace if/else bodies](../learnings/1788368280378-slang-check-macro-carries-a-trailing-semicolon-bra.md) — the macro's own `;` plus yours dangles the else; brace both branches; clang-format has no Insert/RemoveBraces so they survive.
- [test-falcor red on an otherwise-green PR is usually external-CI infra, not your code](../learnings/1788257591834-test-falcor-red-on-an-otherwise-green-pr-is-usuall.md) — fails at submit (403/rate-limit); a 403 won't self-heal; maintainers admin-merge past it; backtick `Fixes #N` doesn't auto-close.
- [Two-directional test with a false-live positive control is a merge-precondition](../learnings/1788301800371-approver-challenger-miss-validated-for-liveness-ma.md) — #12607; for liveness/mark-encoding changes, one assertion per direction; a "live value survives" check alone is half a control.
- [slang-test filecheck=A,B is not multi-prefix — the second prefix is silently unchecked](../learnings/1792062570709-slang-test-filecheck-a-b-is-not-multi-prefix-the-s.md) — `slang-llvm-filecheck.cpp:92` one prefix; one prefix per lane + mutation test (#13564)
- [slang CI ignores -wgpu -render-feature half rows; FileCheck leading -NOT on first line is vacuous](../learnings/1792078768928-slang-ci-ignores-wgpu-render-feature-half-rows-fil.md) — put `-NOT` between positive matches or in a NOT-only run (#13650)
- [Built slangc can be older than the checkout HEAD; the -version string is stale too](../learnings/1793902086746-built-slangc-can-be-older-than-the-checkout-head-t.md) — `genFType(0) == sign(genFType(zero))` cannot catch an int-vs-float return type; use `sign(x)/2`
- [Merge resolutions must keep every filecheck= prefix's annotations; verify CI attributions against the failing test's own log lines](../learnings/1797560713701-merge-resolutions-must-keep-every-filecheck-prefix.md) — #13363: kept the METALLIB directive, dropped its annotation → 4+ heads of deterministic macOS failures misread as a Metal miscompile; sweep quoted a PASSING test's lines; workflow_dispatch skips the macOS matrix, read `gh pr checks`
