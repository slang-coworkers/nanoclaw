---
title: "Slang Test — FileCheck Authoring and Opt-Levels"
type: concept
group: slang-grab-bag
tags: [slang-test, FileCheck, slang-llvm, libslang-llvm, CHECK-NOT, vacuous-assertion, ordered-match, spirv-asm, opt-level, goldens, OpSource, g2, gitattributes]
source_count: 43
---

# Slang Test — FileCheck Authoring and Opt-Levels

FileCheck execution, region/vacuity traps, goldens, harness defaults. Siblings: [Output Assertions and Truncated Runs](slang-test-output-assertions-and-truncated-runs.md), [directive authoring](slang-misc-test-harness.md), [False Greens](slang-test-false-greens-and-verification-traps.md), [#line and location checks](slang-test-line-directive-and-location-checks.md), [issue links in test comments](slang-test-issue-links-in-comments.md).

## TL;DR

- **FileCheck loads in-process from `build/Debug/lib/libslang-llvm.so`** (gated on `hasLlvm`), never from `PATH`; the standard build has it. Probe with `find build -iname '*slang-llvm*'`, not `ls bin/`/`which FileCheck`.
- **Only a failable control proves FileCheck ran:** broken CHECK → require RED (`FAILED test:` lines; exit code 0), restore, `diff` each edit.
- **Library missing: `SIMPLE(filecheck=)` is `Ignored`, but `COMPARE_COMPUTE(filecheck-buffer=)` is `passed`.** Copy a prebuilt `libslang-llvm.so` into `build/Debug/lib/`, or ORDERED-match `<test>.slang.actual.txt`, never count; emulators need both-ways validation, CI FileCheck is authoritative.
- **A `CHECK-NOT` scans only between adjacent positive matches, never between a `-DAG` group's matches.** The lone `-NOT` under its own prefix is the only whole-output negative — and it passes on a crash: bracket it `P-NOT` / `P: <emitted line>` / `P-NOT`.
- **A scoped `-NOT` is still vacuous if DCE removed its subject**: grep instruction-minus-decoration, fence negatives with positives, flip-to-present for RED.
- **Place a negative by EMISSION order** (SPIR-V emits `NonReadable` before `Binding`).
- **Mutation-drill every `-NOT` guard on the base build**; back up fixture edits first (`git checkout -- <file>` restores HEAD).
- **`-DAG` lines don't bind values to functions, and a bare `1` matches `10`/`AAAAAA01`**: prefix per helper with `-NEXT`, anchor `{{^}}1{{$}}`, mutant-drill new pins.
- **Float buffer rows print with `%f`, so a bare `CHECK: 0` after `CHECK: 1` is vacuous** (it matches the `.000000` tail of the previous line). Anchor full lines with the whole pattern inside ONE `{{...}}` block — text between blocks is literal, so `{{^}}0\.000000{{$}}` fails while `{{^0\.000000$}}` passes — ideally `CHECK-NEXT`, one slot per line; `slang-test -v <test>` dumps the actual rows.
- **An order-only failure with equal counts means an emitter fold/inline change**; `CHECK-DAG` accepts both forms; refresh stale CHECKs by pinning the claim (`if{{[(]+}}a_N > ...`).
- **`PREFIX:` anywhere in a line — prose, backticks — is a live directive**; verify a fix statically with a regex.
- **Diff emit/lowering changes against goldens unless you PROVED FileCheck ran.** Uniform failure across arches = regression; one platform = drift or flake.
- **slang-test front-inserts `-O0`** (fold CHECKs need `-O1`; suite-wide override via `context->options`). **`SLANG_RUN_SPIRV_VALIDATION=1` validates PRE-opt SPIR-V**; pin optimizer defects on `-target spirv-asm` with `{{$}}`.
- **render-test compiles COMPARE_COMPUTE rows with debug info ON unless `-g0`** (blocks IR opts); reproduce with `slangc -g2`.
- **SPIR-V debug tests:** without `[shader("compute")]`/`-entry`/`-stage` there is NO entry point; match `OpSource {{Slang|Unknown}} 1`; at `-g2` source is an `OpString`, so anchor `{{^}}`; byte-offset fixtures need `text eol=lf`.
- **Try a crafted minimal reproducer before calling a sanitizer witness un-addable**; if a test would stay green when "the compile fails," add a status assertion.
- **Textual-emitter miscompiles show at runtime only with `-vk -emit-spirv-via-glsl`**; pair with per-target text checks.
- **`//TEST:SIMPLE:` asserts EMPTY stdout AND stderr** — binary-target clean-compile pins want `//DIAGNOSTIC_TEST:SIMPLE(diag=CHECK,exit-code=0):`; an empty kernel body proves nothing (DCE strips parameter uses); `__intrinsic_asm` never reaches the LLVM module verifier (E99997 hard-assert first).

## Where FileCheck comes from, and proving it ran

`slang-test` never runs a `FileCheck` executable: `TestContext::locateLLVMFileCheck()` (`tools/slang-test/test-context.cpp:95-113`) loads `createLLVMFileCheck_V1` from the `slang-llvm` shared library (`slang-test-main.cpp:5917`, gated at `:5915` on `if (hasLlvm)`). Nothing on `PATH` (pip/apt FileCheck) influences it. The standard container build has `build/Debug/lib/libslang-llvm.so`, so FileCheck runs locally; an empty `ls build/Debug/bin/ | grep slang-llvm` and a DXC-tree FileCheck prove nothing either way. Skipped and passing look alike; the failable control is a broken CHECK (`FAILED test:`, `0% of tests passed (0/1)`). **The exit code is 0 even on FAILED**: parse lines, never `$?`. A false capability-negative is the worst claim to leave in shared prose: readers stop trying.

## When the library is genuinely missing

Causes: `-DSLANG_SLANG_LLVM_FLAVOR=DISABLE`, or a lib swap (under `LD_LIBRARY_PATH=…` the compiler seeks `libslang-llvm.so` in its own directory) (#14231 bisect: 26/26 → 13/26 after the master lib was copied in). Check `slang-test <test> -v | grep -E 'Supported backends|FileCheck'`. `_fileCheckTest` logs `FileCheck is not available` (only with `-v`) and returns `TestResult::Ignored` (`slang-test-main.cpp:843-848`): `SIMPLE(filecheck=…)` reports ignored, but **`COMPARE_COMPUTE(filecheck-buffer=…)` reports passed**, because `TestReporter::combine(compileResult, bufferResult)` in `runComputeComparisonImpl` (`:4687`) keeps the larger value (`Ignored = 0 < Pass = 1`) — a 16-wrong-outputs test passed; an expected 3→99 too. Input traps: `TEST_INPUT:ubuffer(data=[1 2 3])` stores int bits for float fields (write `1.0 2.0 3.0`), and `-output-using-type` lets `CHECK: 3` match `int32_t` ([FileCheck efficacy](slang-tooling-f0909b0-test-authoring-filecheck.md)).

Fix: copy a prebuilt `libslang-llvm.so` into the worktree's `build/Debug/lib/` (FileCheck V1 is target-independent, drift is fine); remove it or caveat `tests/llvm/*` failures before quoting full-suite numbers. A Python simulator is not a substitute (a #12170 test it passed, real FileCheck failed; backreference/scan semantics differ). Otherwise match the chain against `<test>.slang.actual.txt`, telling reviewers CI is the first real run. A `pip install filecheck` emulator is only a local harness: validate it both ways (satisfiable input exits 0; the reintroduced defect exits 1, `{{$}}` anchors included), take options from each `//TEST:` line, and report it as emulator-only (**LLVM FileCheck in CI is authoritative**).

Hand-verify with an **ordered matcher** (each CHECK at or after the previous match's end, `{{...}}` regex, literals `re.escape`d) — counting can't express ordered `CHECK` or windowed `CHECK-NOT`; it caught an only-1D-arm assertion over all texture shapes.

## Harness defaults: `-O0`, debug info, pre-opt validation

slang-test **front-inserts `-O0`** (`kTestOptimizationOption`, `slang-test-optimization-options.h`) into any directive without explicit `-OX` (manual `slangc` optimizes by default), so fold-dependent CHECKs need `-O1`. `SLANG_RUN_SPIRV_VALIDATION=1` validates **pre-optimization** SPIR-V, so optimizer defects pass; assert on `-target spirv-asm` with a `{{$}}` anchor. A suite-wide override adds `defaultOptimizationLevel` to `Options`, threaded through `addDefaultSlangOptimization`/`addDefaultRenderTestSlangOptimization` via public `context->options`; `-O0` is the sole spirv-opt early-out, so "max SpvOpt" = `-O3`.

**render-test compiles with debug info ON**: unless a row passes `-g0`, every target gets `DebugInformation = STANDARD` (`tools/render-test/options.h:89`, `slang-support.cpp:273-282`). `DebugLine`/`DebugScope` block passes such as store-to-load forwarding, so a COMPARE_COMPUTE_EX row can fail where `slangc` without `-g` is correct — on PR #13883 the `-wgpu` row failed Tint uniformity on Windows CI only (Linux reports wgpu rows `ignored`, `SLANG_EXCLUDE_DAWN=ON`; see [False Greens](slang-test-false-greens-and-verification-traps.md)). Reproduce with `slangc -g2`; fix the row with `-g0` (precedent: `tests/autodiff/reverse-checkpoint-4.slang`).

## Directive shape: SIMPLE asserts empty output; what a kernel body must contain

**Plain `//TEST:SIMPLE:` asserts EMPTY stdout AND stderr.** Binary-output targets (host-object-code) dump an ELF hexdump to stdout when no `-o` is given, and `-o out.o` writes untracked residue into the test's source dir (`.o` is not in `.gitignore`); a `main`-named entry point on the downstream C++ host-callable path also emits E40100 "renamed to main_0" on stderr — name it `computeMain` there. For clean-compile pins of binary targets use `//DIAGNOSTIC_TEST:SIMPLE(diag=CHECK,exit-code=0):` (compares diagnostics only, leaves no files; pattern: `tests/diagnostics/aliased-out-inout-parameter.slang`). `-o` on host-callable artifacts separately triggers pre-existing E00098, independent of module validity — don't conflate it with an LLVM module problem. An EMPTY kernel body lets DCE strip every parameter use, so a test declaring `SV_DispatchThreadID` + a cbuffer with only `if (tid.x == 0) {}` proves nothing: give the body a real store (`outputBuffer[dispatchThreadID.x] = g_scale;`) and pin a GEP through the context pointer (`getelementptr i8, ptr %globalParams` — with `-whole-program` GEPs are byte-wise `i8`). And `__intrinsic_asm` can never exercise the LLVM module verifier from a test: the inline-IR ingestion path hard-asserts (E99997, builder-side parse+verify) on any verifier-invalid IR, before `finalize()`'s `verifyModule` runs — a fail-on-verifier regression test needs a different injection vector.

**`//TEST:COMPILE(filecheck=...)` silently ignores the filecheck option** — runCompile checks only the exit code, so a leg "passes" on broken builds; use `//TEST:SIMPLE(filecheck=...)` (filechecks compiler stdout; omit `-o`, let the asm print) or prove the red/green A/B discriminates. The same #14739 round: the real precompiled-SPIR-V surface is the embedded library blob, not linked output ([False Greens](slang-test-false-greens-and-verification-traps.md)).

## SPIR-V debug-test authoring traps (PR #12202/#12204/#12206)

- **No entry point.** A `-target spirv` SIMPLE test with a bare `[numthreads(1,1,1)]` entry and no `[shader("compute")]`/`-entry`/`-stage` has NO entry point, so entry-point-keyed code (`m_defaultDebugSource`) runs only the module-scan fallback and a primary-path regression stays green. Add `[shader("compute")]` (template: `tests/spirv/debug-info-line-function.slang`), plus a `#include` multi-source test for any "pick the main source" branch.
- **`OpSource` token.** aarch64 `test-slang` CI exports `SLANG_USE_SPV_SOURCE_LANGUAGE_UNKNOWN=1` (swiftshader workaround), so hardcoded `OpSource Slang 1` fails there; match `OpSource {{Slang|Unknown}} 1`, testing with and without the var.
- **`-g2` self-match.** At `-g2` the whole source, comments included, is an `OpString`, so `-NOT`/mnemonic CHECKs match your own directive comments. Drop `-g2` if you don't need embedded source (`OpName` is emitted regardless), or anchor `{{^}}OpName %`.
- **CRLF byte shift.** A byte-offset fixture needs `text eol=lf` in `.gitattributes`, or Windows CRLF checkout shifts the offset (repro: `sed 's/$/\r/'`); content-anchored and threshold tests are CRLF-safe.

## `CHECK-NOT` regions, `-DAG` blind spots, and vacuous negatives

**A `CHECK-NOT` (any `X-NOT`) scans only between its preceding and following positives**, so a forbidden token emitted earlier (a SPIR-V type decl before `OpEntryPoint`) is missed; a top negative is bounded by the next positive. The only whole-output negative is a lone `-NOT` under its own `filecheck=` prefix (one extra `//TEST:` line, same entry/flags). On `desc-heap-nonuniform-spirv.slang` a trailing `SPVNONCONST-NOT` was scanning 6 lines; the fix:

```
//TEST:SIMPLE(filecheck=SPVNONCONST): -target spirv-asm -entry mainNonConstSibling
//TEST:SIMPLE(filecheck=SPVNONCONSTSIBLING): -target spirv-asm -entry mainNonConstSibling
// SPVNONCONST: %[[IDX:[0-9]+]] = OpCompositeExtract %uint %{{.*}} 0 {{.*}}; NonUniform
// SPVNONCONSTSIBLING-NOT: OpCompositeExtract %uint %{{.*}} 1 {{.*}}; NonUniform
```

Prove negatives live by flipping to a known-present pattern (require RED) and `diff`ing the edit: two controls on this file were vacuous (#10918: a bounded `CHECK-NOT` flipped to `OpEntryPoint` still passed).

**A `-DAG` group widens the blind spot**: surrounding `-NOT`s check only before the group's earliest match and after its latest. On PR #13471 a duplicate warning between two DAG matches passed 28/28. Use a `//TEST:SIMPLE_EX(filecheck=X-ONCE)` run whose only checks are `X-ONCE-NOT:` lines, and revert-drill any `-NOT` beside a `-DAG` group. A `-DAG` lane taking every branch catches combination bugs (#14194: an `if`→`else if` mutation failed only the all-three-types lane).

**Place a negative by emission order, not source order.** Direct SPIR-V writes `OpDecorate %v NonReadable` before `OpDecorate %v Binding N` (`maybeEmitWriteOnlyImageDecoration` runs before `emitVarLayout`, #13896), so `RW-NOT: NonReadable` after `RW: OpDecorate %v Binding` misses it (stray decorations show only in the disassembler's `; NonReadable, …` suffix). Use a `-NOT`-only prefix run, or `X-NOT: NonReadable` then `X: %v = OpVariable`, and mutation-drill it. Each `DescriptorHandle<T>` element type gets its own `__slang_resource_heap` `IRGlobalParam` (`lowerDynamicResourceHeap`), so a per-type decoration lands only on its `OpVariable`.

**A scoped negative is worthless if its subject is never emitted.** #12116: a lone-prefix `-NOT` targeted a `.y` lane DCE removed and passed with the decoration logic inverted. Grep instruction-minus-decoration (zero hits = vacuous), make the subject live, fence every negative with a positive (idiom: `tests/spirv/nonuniform-constant-index-no-leak.slang`).

**A `-NOT`-only prefix passes when the compile crashes** (#12014: the ORDER prefix passed on master, which crashes on that file). Use BUMP — `P-NOT: x`, `P: <surely emitted line>`, `P-NOT: x` — and check every prefix has a positive before trusting a revert drill. **A revert drill shows the test can fail; a mutation drill on base shows the guard cannot be bypassed.** When `-NOT`s rule out other sources of an effect (an `#extension` request), add a line triggering another source and run on base: on #14085 `{{int64_t [_a-zA-Z]|64vec|[0-9]U?L[^a-zA-Z0-9_]}}` missed `uint64_t(inputBuffer[7]) >> 40`; adding `int64_t\([^d]` failed the GLSL rows on base.

## Positive pins and refreshing stale CHECK lines

**`-DAG` pins prove each line exists, not which function it is in**: `WGSL-DAG:` lines `fn A`, `let bits = X`, `fn B`, `let bits = Y` pass with X and Y swapped; give each helper its own prefix (`HNAN: fn …`, `HNAN-NEXT:`). **Small integers match larger ones**: `1`, `2`, `3` pass on `10`, `12`, `13` (worst when 1..3 code NaN/Inf and 10+v finite); write `// CHECK: {{^}}1{{$}}` or use non-overlapping codes (header variant on [Output Assertions](slang-test-output-assertions-and-truncated-runs.md)). In a `filecheck-buffer` dump `// CHECK: 1` matches inside `AAAAAA01`, so a 1-byte write into a `0xAAAAAAAA` word passes (#14283): anchor it; for partial writes read the per-backend `tests/<t>.slang[.N].actual.txt`. Scratch probes need no shared-checkout edit (slang-test only wants `tests/` under the cwd): copy to `/tmp/x/tests/` and run `<checkout>/build/Release/bin/slang-test` from `/tmp/x`. Type-only `OpIMul`/`OpIAdd` DAG pins are weaker still: on PR #14452 `SPV_OPS-DAG: OpIAdd %ulong` matched the shader's own `uint64_t x = y + 1` setup and matrix row loops, so a one-u64-add mutant passed every SPIR-V text row. Capture the multiply and pin the consuming add — `%[[MUL_U64:[A-Za-z0-9_]+]] = OpIMul %ulong` then `OpIAdd %ulong %[[MUL_U64]]{{ }}` (stops `%46` matching `%465`) — after checking each type has exactly one `OpIMul` in direct and via-GLSL output; prove with a one-add-removal drill.

**Float buffer rows print with `%f`, so short expected values need full-line anchoring — and the anchor regex must live wholly inside ONE `{{...}}` block.** The harness prints float COMPARE_COMPUTE rows as `1.000000`-style `%f` values, and CHECK/CHECK-NEXT are substring matches, so a bare `// CHECK: 0` after `// CHECK: 1` is vacuous: it matches the `.000000` tail of the previous line and the row under test is never checked (#14833/PR #14836). Anchor short or zero expected values as full lines, keeping the whole pattern in one regex block: text between two `{{...}}` blocks is matched literally, so `{{^}}0\.000000{{$}}` never matches — the escaped `.` outside a block demands a literal backslash in the output; the `{{^}}1{{$}}` idiom above only survives because pure digits carry no metacharacters — while `{{^0\.000000$}}` passes (verified 2/2 cpu+vk). Write each slot as `CHECK-NEXT` so expected values map one-to-one to output lines, and when a failure misleads about which row diverged, run `slang-test -v <test>` with an explicit test path (a bare `-v` runs the whole suite) to dump the actual buffer rows instead of guessing from FileCheck error fragments ([slang-test -v dumps the actual buffer rows](../learnings/1796298548945-slang-test-v-dumps-the-actual-buffer-rows-filechec.md), [anchoring must live wholly inside one {{...}} block](../learnings/1796302745596-correction-filecheck-anchoring-must-live-wholly-in.md), [regex lives only inside one block](../learnings/1796302673622-slang-filecheck-regex-lives-only-inside-one-block-.md)). Probe a CHECK convention with a scratch test before adopting it.

**Pinning emitted argument order needs one contiguous escaped-ERE block and distinct literals per call.** Parens are regex metacharacters inside `{{...}}` blocks but literal outside them, so a mixed pattern like `textureClampARB(samplerCube{{[^;]*}}, (0.75), (0.125))` silently groups instead of matching them — write one contiguous ERE block, every metacharacter escaped (a bare `.` matches any char): `{{textureClampARB\(samplerCube[^;]*, \(0\.75\), \(0\.125\)\)}}`. POSIX leftmost-longest makes a greedy `[^;]*` span cross into a later call carrying the SAME tail literals, so every later CHECK anchored before that point fails with "expected string not found" while the text is present; give each pinned call DISTINCT literal values so each tail is unique. Diagnostic tell: a CHECK fails although grep finds the text — suspect an EARLIER mixed literal/regex CHECK's span consumed past it.

**Refresh a stale CHECK by pinning the claim, not the token that broke it.** When WGSL began parenthesizing comparisons (#13569), refresh to `if{{[(]+}}a_N > ...` (`_meta/prompts/_common.md` rule 8: "Pin only what the claim depends on"). Prove a refreshed block non-vacuous with a scratch copy that violates the claim (PR #13731's `WGSL-NOT: break;` missed case 0's tail).

**An emitter fold or inline change reorders text without changing counts.** The nightly `agentic-tests` job runs `docs/generated/tests` fixtures PR CI skips ([CI flake signatures](ci-flake-known-signatures-and-classification.md)): #13764 made `kIROp_ByteAddressBufferLoad` side-effect-free, so a single-use load is emitted inside its use and ordered `CHECK:` pairs fail with equal counts; #13911 mapped WGSL `WaveGetNumWaves` to `@builtin(num_subgroups)`, breaking a `WGSL-DAG: @builtin(subgroup_size)` fixture. Triage: diff `FAILED test:` names against the prior nightly, read "possible intended match here" notes, then `compare/<green>...<red>`. `CHECK-DAG` keeps both patterns required and accepts inlined and temporary forms (a throwaway two-use fixture proves it). Back up fixture edits before mutation drills — `git checkout -- <file>` restores the pre-edit HEAD (#13887: 3 of 6 drills ran on the old fixture).

**A `PREFIX-COUNT-N:` directive counts from the PREVIOUS directive's match point, not from the start of output** — placed after other matches under the same prefix it undercounts and fails (#14738 R2); put the COUNT directive first for "exactly N in the whole output".

## Goldens and directive collisions

**Diff emit/lowering changes against FileCheck goldens whenever you have not proved FileCheck ran**; with the library missing, "no compile error" is not a pass: compare slangc output to the ordered `//CHECK:` lines of every golden touching the changed modifier/inst. A decoration arm shared by several decl kinds (func/struct/field) is the classic over-broad trap (cost an approved PR a 7-platform RED on a `.cuh` golden).

**`PREFIX:` anywhere in a line is a live directive.** FileCheck scans every line for the active prefix (optionally `-SUFFIX`) then `:`, ignoring comments, backticks, markdown. A prose `CHECK:` expects English, fails and stops the run (tell: a CI error at a comment line). Custom prefixes too: ``// The `PTX:` lines check ...`` in `tests/cuda/texture1d-load.slang` (PR #13377) failed with "expected string not found"; write "the PTX checks below".

Confirm a collision fix statically: enumerate tokens per file with `re.compile(r'\b(HLSL|DXIL|SPIRV|GLSL|CUDA|CHECK)(-[A-Z]+(?:-\d+)?)?:')`; a hit is OK only if the line starts with `// <PREFIX>...:`. Fetch PR-head files: `gh api repos/<o>/<r>/contents/<path>?ref=<sha> --jq .content | base64 -d`. Authors dodge by hyphenating `SPIR-V` or moving the colon. This proves only the parse collision is gone; matching needs CI.

## Crafted repros and runtime-testing textual emitters

Before calling a sanitizer witness (ASan/LSan/UB) un-addable, attempt a **crafted minimal reproducer** forcing the exact failing condition (not "needs a GPU / >8GB") — #12058: a maintainer landed the test called impossible. For each new test, ask what would have to break for it to stay green; if "the compile fails," add a status assertion ([Output Assertions](slang-test-output-assertions-and-truncated-runs.md)). When probing a multiplicity/ordering claim ("it only prints one error"), vary the CFG shape, not the call count: two sequential calls (second unreachable → 1 error) missed the real shape — two live `if`/`else` branches, one error per surviving inlined copy. Never amend an already-pushed commit, even for a one-line comment fix: push rejects non-fast-forward; `git reset --hard <pushed-sha>` then a NEW commit.

**To see what a `filecheck=` leg matches, break the CHECK on purpose and read the `.actual` file** — slang-test writes `<test>.<leg-index>.actual` on failure with exactly the FileCheck input (result-code/stderr/stdout). On #12161 this revealed a `-target dxil` leg's input is the DXC DISASSEMBLY, so DXC's non-uniform flag on `dx.op.createHandleFromHeap(i32 218, i32 %N, i1 samplerHeap, i1 nonUniformIndex)` is directly pinnable (`i1 true`) — a DXC-acceptance smoke test becomes a propagation test (`-o -` shows only the binary DXBC container). Stage the entry point via the `[shader("compute")]` attribute, not a directive `-stage`: `-stage compute` on a `[numthreads]` entry warns E00030, and dropping it breaks GLSL legs (E38007 — `[numthreads]` infers the stage only for HLSL); the attribute declares the stage once in source.

For a GLSL/HLSL text-emitter bug, `//TEST:COMPARE_COMPUTE(filecheck-buffer=CHECK):-vk -compute -shaderobj -output-using-type -emit-spirv-via-glsl` reproduces the miscompile at runtime; plain `-vk` goes through direct SPIR-V and passes. Coworker containers have an L40S with Vulkan (`nvidia-smi -L`). `-cpu`/`-cuda` are no substitute: on slang#13273 they missed the `pop` shape that wrong `slangc -target cuda` text predicted (they caught `push`; cause unexplained — render-test's default debug info is a candidate). Pair with per-target `//TEST:SIMPLE(filecheck=...)` text checks using `CHECK-LABEL`s in call order.

## Superseded claims

- **"`slang-llvm` is absent locally, so `filecheck=` tests skip"** — retracted (came from listing only `bin/`); the no-library ⇒ `Ignored` conditional still holds.
- **"Whole-file negatives need a top anchor"** — superseded by the lone-prefix negative.
- **"Agent containers have no GPU"** (2026-09-28 passthrough outage) — historical; containers have an L40S again.

**`CHECK-COUNT-1:` does not enforce exactly-one** in slang-test's FileCheck (createLLVMFileCheck_V1, tools/slang-test/test-context.cpp) — a COUNT-1 row passed while the output contained two matching lines. For unique-declaration assertions use the repo's bracketing idiom (pattern: tests/glsl/byte-address-buffer-preserve-params-indexed-array.slang): positive `CHECK: } name_0;` wrapped in leading `CHECK-NOT: } name_{{[1-9][0-9]*}};` and trailing `CHECK-NOT: } name_{{[0-9]+}};` guards — order-independent because legalization's replacement param is inserted before the original so it always takes the `_0` suffix and any leftover gets a higher suffix ([COUNT-1 does not enforce exactly-one — use CHECK-NOT bracketing](../learnings/1796241901446-slang-test-count-1-does-not-enforce-exactly-one-us.md)).

**Source learnings (43):**
- [probe filecheck input via broken-check .actual; DXIL disassembly makes DXC's non-uniform flag pinnable; stage via [shader] attribute not -stage](../learnings/1795201830372-slang-test-probe-filecheck-input-via-broken-check-.md) — #12161
- [argument-order pinning: escaped ERE blocks, distinct literals per call, leftmost-longest spans](../learnings/1795240526184-filecheck-argument-order-pinning-escaped-ere-block.md) — #14671; parens are metachars in {{...}} only
- [SIMPLE asserts empty stdout/stderr; DIAGNOSTIC_TEST pins binary targets; E00098 is -o-only; DCE strips empty-body params](../learnings/1794997025565-slang-test-directives-simple-asserts-empty-stdout-.md) — `__intrinsic_asm` hard-asserts before the verifier; entry points named `main` emit E40100
- [type-only OpIMul/OpIAdd DAG pins match unrelated setup ops (#14452)](../learnings/1794382846418-filecheck-type-only-opimul-opiadd-dag-pins-can-be-.md) — capture the multiply, pin the consuming add, `{{ }}` fence
- [CHECK-NOT is bounded by surrounding positive CHECKs](../learnings/1785748572125-filecheck-check-not-is-bounded-by-surrounding-posi.md)
- [a `CHECK-NOT` can be vacuous because DCE removed its subject (#12116)](../learnings/1785754047907-a-filecheck-check-not-can-be-vacuous-because-dce-r.md)
- [Attempt a crafted minimal repro before concluding a sanitizer witness is un-addable](../learnings/1783977754690-attempt-a-crafted-minimal-repro-before-concluding-.md)
- [diff emit/header changes against FileCheck goldens](../learnings/1784421575539-emit-header-changes-diff-against-filecheck-goldens.md)
- [LLVM FileCheck parses a stray `CHECK:` token inside prose/backticks as a live directive](../learnings/1784435207146-llvm-filecheck-parses-a-stray-check-token-inside-p.md)
- [suite-wide opt-level override plumbs via `context->options`; `-O0` is the sole spirv-opt early-out](../learnings/1784440518963-slang-test-suite-wide-opt-level-override-plumb-via.md)
- [slang-test filecheck= tests need the slang-llvm library, not a FileCheck on PATH](../learnings/1785824518254-slang-test-filecheck-tests-need-the-slang-llvm-lib.md)
- [CORRECTION: `libslang-llvm.so` exists and FileCheck runs locally](../learnings/1785824734935-correction-slang-llvm-filecheck-my-library-absent-.md)
- [SPIR-V debug tests need [shader("compute")]/-entry or they silently test the fallback path](../learnings/1784822694362-slang-spir-v-debug-tests-need-shader-compute-entry.md)
- [OpSource language token is env-dependent (Slang vs Unknown); use {{Slang|Unknown}} — aarch64](../learnings/1784830837048-spir-v-opsource-language-token-is-env-dependent-sl.md)
- [-g2 embeds source as OpString so FileCheck matches your own comments; drop -g2 or anchor {{^}}](../learnings/1784838497425-slang-test-spirv-filecheck-g2-embeds-source-as-ops.md)
- [byte-exact .slang fixtures need `text eol=lf` in .gitattributes or fail on Windows CRLF](../learnings/1784845596400-byte-exact-slang-test-fixtures-need-text-eol-lf-in.md)
- [run filecheck tests through real slang-test (copy libslang-llvm.so), never a simulator](../learnings/1784743223082-run-filecheck-slang-tests-through-real-slang-test-.md)
- [verify CHECK directives by ordered-matching output when FileCheck is absent](../learnings/1784751927211-verify-filecheck-check-directives-by-ordered-match.md)
- [slang-test prepends -O0 (fold CHECKs need -O1); SPIRV validation is pre-opt, assert on spirv-asm](../learnings/1784762873836-slang-test-injects-o0-by-default-spirv-validation-.md)
- [verify a FileCheck directive-collision fix statically](../learnings/1790108085939-verify-a-filecheck-directive-collision-fix-statica.md)
- [textual-emitter miscompiles: -vk -emit-spirv-via-glsl; -cpu/-cuda masked #13273's pop shape](../learnings/1790504140710-runtime-testing-textual-emitter-miscompiles-use-vk.md)
- [filecheck-buffer tests PASS VACUOUSLY with slang-llvm disabled; 16 wrong outputs passed](../learnings/1790896856276-slang-test-filecheck-buffer-tests-pass-vacuously-w.md)
- [filecheck-buffer CHECKs unenforced without FileCheck; 3→99 still passed](../learnings/1790913402068-slang-test-passes-filecheck-buffer-tests-without-e.md)
- [FileCheck parses `PREFIX:` inside test comments — `PTX:` in backticks, texture1d-load (#13377)](../learnings/1790909785789-filecheck-parses-prefix-inside-ordinary-test-comme.md)
- [-NOT around a -DAG group misses text between DAG matches (#13471)](../learnings/1791336888864-filecheck-not-around-a-dag-group-does-not-guard-te.md)
- [refreshing a stale CHECK: don't re-pin the breaking token — `if{{[(]+}}` (#13569, PR #13731)](../learnings/1792230758914-refreshing-a-stale-filecheck-line-don-t-re-pin-the.md)
- [unanchored small integers match larger ones; -DAG pins don't bind values (#13669/#13680)](../learnings/1792149954051-filecheck-unanchored-small-integer-check-lines-mat.md)
- [COMPARE_COMPUTE rows compile with debug info ON; IR-opt tests need -g0 (#13883)](../learnings/1792768846741-slang-test-compare-compute-rows-compile-with-debug.md)
- [SPIR-V: a NOT check after a Binding anchor misses NonReadable, emitted earlier (#13896)](../learnings/1792783665896-spir-v-filecheck-a-not-check-after-a-binding-ancho.md)
- [FileCheck prefixes with only -NOT lines pass when the compile crashes](../learnings/1793280831784-filecheck-prefixes-with-only-not-lines-pass-when-t.md) — BUMP pattern (#12014)
- [Prove a FileCheck -NOT guard is not vacuous with a mutation run on base](../learnings/1793332792382-prove-a-filecheck-not-guard-is-not-vacuous-with-a-.md) — `int64_t [_a-zA-Z]` missed `uint64_t(x)` (#14085)
- [Nightly agentic-tests: IR side-effect-free changes reorder emitted text and stale CHECK fixtures](../learnings/1793260989645-nightly-agentic-tests-ir-side-effect-free-changes-.md) — #13764 inlined load, #13911; triage recipe
- [Undoing a mutation with `git checkout -- <file>` also reverts uncommitted fixture edits](../learnings/1793264358969-undoing-a-mutation-with-git-checkout-file-also-rev.md) — 3 of 6 drills redone (#13887)
- [The slang-coworkers GitHub App cannot push .github/workflows changes](../learnings/1793648853326-the-slang-coworkers-github-app-cannot-push-github-.md) — rider: all-types `-DAG` lane (#14194)
- [slang-test FileCheck tests pass vacuously when libslang-llvm is missing next to the swapped compiler lib](../learnings/1793683015448-slang-test-filecheck-tests-pass-vacuously-when-lib.md) — #14231 bisect 26/26 → 13/26
- [Agent containers have NO GPU since ~2026-09-28 (passthrough off)](../learnings/1792089571497-agent-containers-have-no-gpu-since-2026-09-28-host.md) — historical; superseded
- [slang-test runs out-of-tree tests; anchor filecheck-buffer CHECKs or partial writes pass](../learnings/1793752818996-slang-test-runs-out-of-tree-tests-anchor-filecheck.md) — #14283: `CHECK: 1` matches `AAAAAA01`; anchor `{{^}}1{{$}}`, read `.actual.txt`; scratch `tests/` dir in /tmp
- [CHECK-COUNT counts from the previous match; probe multiplicity with varied CFG shapes](../learnings/1795789955674-filecheck-count-counts-from-the-previous-match-pro.md) — put the COUNT directive first for whole-output counts; never amend a pushed commit.
- [COMPILE lanes ignore filecheck; library blobs are the real precompiled-SPIR-V surface](../learnings/1795797663513-slang-test-compile-lanes-ignore-filecheck-library-.md) — filecheck only runs on SIMPLE lanes; delete `.slang-module` before red/green A/B.
- [slang-test -v dumps the actual buffer rows; FileCheck expectations are substring matches](../learnings/1796298548945-slang-test-v-dumps-the-actual-buffer-rows-filechec.md) — `1` matches `510`, `0` matches `-128`; a bare `-v` runs the whole suite
- [Correction: FileCheck anchoring must live wholly inside one {{...}} block — text between blocks is literal](../learnings/1796302745596-correction-filecheck-anchoring-must-live-wholly-in.md) — `{{^}}0\.000000{{$}}` fails, `{{^0\.000000$}}` passes; the vacuous-CHECK diagnosis stands
- [Slang FileCheck: regex lives only inside one {{...}} block; bare `CHECK: 0` after `CHECK: 1` is vacuous against %f output](../learnings/1796302673622-slang-filecheck-regex-lives-only-inside-one-block-.md) — `{{^}}value{{$}}` works only for pure-digit values; probe conventions with a scratch test

_Catalog: [[wiki/index.md]]_
- [COUNT-1 does not enforce exactly-one — use CHECK-NOT bracketing](../learnings/1796241901446-slang-test-count-1-does-not-enforce-exactly-one-us.md) — #14816: bracketing idiom is order-independent via the _0 suffix rule
