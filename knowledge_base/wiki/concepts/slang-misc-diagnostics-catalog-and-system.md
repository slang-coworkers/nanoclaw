---
title: "Slang Diagnostics System: Catalog, Definitions, and Rendering"
type: concept
group: slang-grab-bag
tags: [diagnostics, slang-diagnostics.lua, regenerate.py, diagnostics-catalog, warning, FileCheck, rich-diagnostics, pragma-warning, severity, Lua]
source_count: 44
---

# Slang Diagnostics System: Catalog, Definitions, and Rendering

Lua-driven definitions, the generated catalog and `regenerate.py`, rendering (FileCheck, rich renderer), severity/label policy, and recurring false-positive families.

## TL;DR

- **New diagnostics go in `source/slang/slang-diagnostics.lua`**, not the stale `slang-diagnostic-defs.h`; grep the live Lua for the next-free code. `Diagnostics::Unimplemented` is `Severity::Internal` (aborts + "file a GitHub issue") — for user-correctable limits use a dedicated error or `SLANG_ASSERT`.
- **Removing a diagnostic is a three-file sync**: Lua + generated docs + the `docs/generated/tests/_meta/diagnostics-catalog` bundle (test data) — grep `docs/generated/` for the code, re-run generation. A message-only PR does NOT (and must not) regenerate the snapshot — a stale catalog line there is expected, not a finding.
- **Diagnostics render as `warning[ENNNNN]:`, never `warning NNNNN`** — `CHECK-NOT: warning 30856` passes vacuously; assert the `E`-form on the bug-present binary.
- **`regenerate.py` is lint, not the generator**; catalog tests are LLM/operator-driven. Provenance spans `//META`/`README.md`/`freshness.json`; `mark-fresh` touches only `freshness.json`.
- **Deprecate-and-hide-from-docs = `[deprecated("msg")]` + `//@hidden:`**; neither alone does both.
- **warn→error on invalid/miscompiling/meaningless code is `pr: non-breaking`** — list newly rejected forms; maintainer escalates. A post-swap `check-pr-label` failure is a race. Version-gated warn→error is a call-site if/else on `languageVersion` (no per-diagnostic knob); a 202c *error* needs `SLANG_LANGUAGE_VERSION_202C` (open PR only).
- **A severity promotion needs a test pinning SEVERITY in never-emitted code**; message-only CHECKs pass either way.
- **"Is it breaking?" = a master-vs-PR repro table** classified against the proposal; the label is the maintainer's.
- **Adjudicate "false-positive warning?" by diffing emitted target code**; run the discriminating control before relaying a mechanism.
- **API-path option bugs can't be `.slang` tests** — an absent option reads as default, so an empty composite option set clobbers explicit settings; write a GPU-free `slang-unit-test`.
- **E36110/E36108 false positive on a public impl calling a portable stdlib fn**: inference is target-agnostic, a Public decl's set is clamped. Spurious = extra TARGET merely supported; legit = extra SUB-CAP needed within a shared target.
- **E30082 (float→double) tags only scalar `double.__init(float)`**; vector/matrix warn silently — key off the element `BaseType`. The literal exemption is syntactic; post-#11513 literals are stored float-rounded, so exactness checks need raw token text.
- **The rich renderer drops all span labels when the location does not resolve** (`-entry`/`-specialize` never resolve); `-diagnostic-format vs` still shows them. Default output is unconditionally rust-style post-#10125.
- **Core-module `note: --> hlsl.meta.slang:N` is one line LOW** — verify with `git show <sha>:... | sed -n Np`; `slangc -version` can be a stale tag.
- **`SLANG_ASSERT` is unevaluated in release** — hoist side-effecting calls out. **Standalone codeless notes CAN lead a stream** — accept codeless notes, reject codeless error/warning headers.
- **Reusing a warning code for a new conversion shape is a corpus-wide rollout (#14834: 340 sites/89 files)** — budget from a suite run, generate CHECKs from "Suggested annotations", edit fixtures statement-level, keep comments true of old AND new warning paths.
- **Diagnostic ids are severity-locked; claiming one needs an open-PR sweep** — a post-renumber `CHECK-NOT: warning{{.*}}<id>` stays green forever; accept only `grep -rn <old-id>` = zero hits.
- **The printed-code `E` prefix has 3 producer sites and 2 silent-drop internal consumers** — any spelling change (e.g. `W41000`) must update the diag-test annotation parser and the language-server TSV parser in lockstep or warnings vanish silently. IDs are NOT severity-partitioned (errors and warnings both span 3xxxx/4xxxx), so a severity prefix can only come from severity at render time.
- Worked incident case studies are on the companion page (see end).

## Lua-Driven Diagnostic Definitions

New diagnostics go in `source/slang/slang-diagnostics.lua`, **not** the stale `slang-diagnostic-defs.h`; a no-arg marker attribute needs only two edits (`.meta.slang` + `.h`) ([diagnostics are Lua-driven](../learnings/1786010193246-slang-diagnostics-moved-from-slang-diagnostic-defs.md)). `Diagnostics::Unimplemented` is `Severity::Internal` (aborts + "file a GitHub issue"), so use a dedicated error or `SLANG_ASSERT` for user-correctable limits ([Unimplemented is Severity::Internal](../learnings/1781784301760-slang-diagnostics-unimplemented-is-severity-intern.md)). Codes cited in issues go stale when stacked branches haven't landed; grep the live Lua for the next-free code ([numbering caveat, #11452](../learnings/1780489631750-slang-shader-coverage-64-bit-counter-feasibility-d.md)).

## Diagnostics Catalog and regenerate.py

Generated catalog tests have **three divergent provenance stores** (per-file `//META`, bundle `README.md`, `freshness.json`); `regenerate.py mark-fresh` updates only `freshness.json`, so a hand-edited `.slang` file also needs its `//META` bumped ([3 provenance stores](../learnings/1780352287480-slang-diagnostics-catalog-generated-tests-have-3-d.md)). `doc_section_digest` is underspecified (39 files share one hash, 224 all-zero placeholders), so an LLM backfill manufactures unverifiable digests ([digest backfill not trivial](../learnings/1780354236062-slang-11410-doc-section-digest-backfill-is-not-tri.md)); drift detection lives in `_classify`/`cmd_list_stale` (not `cmd_verify`), and CHECK-level lint already pins sources, making it redundant ([drift in _classify](../learnings/1780355704625-slang-11410-catalog-drift-lives-in-classify-cmd-li.md)).

`regenerate.py` validates and lints but **does not generate**; generation is LLM/operator-driven via prompt files, and its warn-only placeholder guard is scoped `if not is_catalog:`, missing ones reintroduced onto catalog files ([regenerate.py is lint](../learnings/1780358048390-slang-diagnostics-catalog-regenerate-py-is-lint-to.md)). The stale E30055 test uses GNU elvis `b ?: 0.0` (a parse error, not a silent pass); fix the generation prompt, not the Lua ([#11407 E30055](../learnings/1780347335365-slang-11407-stale-30055-catalog-test-is-a-syntax-e.md)).

**Removing a diagnostic is a THREE-file sync, not a two-file one (PR #14530 review, #13833).** Deleting the entry from `slang-diagnostics.lua` and the generated docs is not enough: the catalog data bundle (`docs/generated/tests/_meta/diagnostics-catalog/catalog.txt`, `uncovered-bucket-1.txt`) still lists the code — it is test data for the catalog tests, so a stale entry fails CI on a docs-only-looking cleanup — and deleting source shifts line ranges cited in generated design docs. Grep `docs/generated/` for the numeric code and re-run the generation ([removal requires bundle sync](../learnings/1794929291002-removing-a-slang-diagnostic-requires-syncing-the-d.md)). Adjacent review rule: verify formatting independently with `clang-format-17 --dry-run --Werror <file>` per touched C++ file — a "formatting.sh clean" claim was false.

**A PR that only changes a diagnostic's message text does NOT regenerate the catalog snapshot, and must not hand-edit it** (verified during #14936). The snapshot's only consumer (`lint_catalog_entry_digests`) is warn-only and compares only catalog tests' recorded digests — an UNCOVERED entry has no citing test, so a message edit drifts nothing the lint checks; check-doc-gaps.yml triggers only on `docs/**` paths and skips drafts, so a compiler-only PR never runs it. For review: a stale catalog line on a diagnostic-text PR is expected, not a finding ([message-only PRs don't regenerate the snapshot](../learnings/1796761313939-diagnostic-message-prs-do-not-regenerate-the-diagn.md)).

## stdlib Deprecation: Two Separate Mechanisms

Deprecate AND hide from online docs = `[deprecated("message")]` (warning) + the `//@hidden:` pragma (doc exclusion) ([two mechanisms](../learnings/1780918035054-slang-stdlib-deprecate-and-hide-from-docs-deprecat.md)). The parsed token is `"hidden:"` (no `@`); ByteAddressBuffer deprecation must cover all three buffer variants ([achievable today](../learnings/1780943246982-slang-core-module-deprecate-but-hide-from-online-d.md)).

## FileCheck Format: `warning[ECODE]`, Not `warning NNNNN`

Diagnostics render as `warning[ENNNNN]:`. `// CHECK-NOT: warning 30856` never matches and passes vacuously; assert `E30856`/`[E30856]`/`warning[41012]`, verified on the bug-present binary ([vacuous CHECK-NOT](../learnings/1780600389554-slang-warnings-render-as-warning-ecode-check-not-w.md)).

## The `E` Prefix: Three Producer Sites, Two Silent-Drop Consumers (#15146)

The `E` prefix in printed diagnostic codes is written at THREE producer sites in `slang-rich-diagnostics-render.cpp` — `:891` (rich text), `:823` (Visual Studio format, easily missed), `:1039` (machine-readable TSV first field) — and two internal consumers hard-require the literal `E` and silently drop anything else: the diag-test annotation parser (`tools/slang-test/diagnostic-annotation-util.cpp:305`) and the language-server TSV parser (`slang-workspace-version.cpp:304`). Any change to the printed code spelling (e.g. `W41000` for warnings) must update those two in lockstep, or warnings vanish silently from tests and the language server. The #15146 triage (W prefix for warning codes) also established that diagnostic IDs are NOT severity-partitioned — errors and warnings both span 3xxxx and 4xxxx — so a severity prefix can only come from severity at render time; and the renderer sees only the *effective* severity, so a stable prefix for warnings promoted by `-warnings-as-errors` needs declared severity plumbed past `getEffectiveMessageSeverity`. `docs/diagnostic-guidelines.md:176` already sanctions `E00001, W00001` letter-prefix codes, and `-warnings-as-errors E40021` (prefixed spelling) already fails today — only bare numbers and kebab-case names are accepted (`slang-diagnostics.cpp:71-97`) ([E prefix: 3 producer sites, 2 silent-drop consumers](../learnings/1797285216896-slang-diagnostic-code-e-prefix-3-producer-sites-2-.md)).

## Pragma Warning Scope Across Files

Each `__include`d file gets a fresh preprocessor whose `absoluteSourceLocCounter` starts at 0, so absolute locations collide in the shared `WarningStateTracker` timeline; `addPragmaPop` restores all IDs on pop (not just those touched), shadowing root-file disables ([cross-file pragma scope](../learnings/1780594750097-slang-cross-file-pragma-warning-scope-breaks-via-a.md)).

## Rich Diagnostic Renderer and Callback API

Known renderer bugs: a zero-width EOF span duplicates the last character (color path), and codepoint columns are indexed by byte offsets ([EOF span, byte columns](../learnings/1782151944896-slang-rich-diagnostic-renderer-mishandles-zero-wid.md)). `SlangDiagnosticCallback` has no severity parameter and covers only the legacy path; the roadmap is the Rich Diagnostics rewrite ([callback API legacy](../learnings/1782215106250-slang-diagnostic-callback-api-legacy-severity-less.md)).

**An unresolved location loses every span label** (#14137). The renderer's `hasValidLocation` gates the location line and every span label (including `renderOrphanedLabels`), so only the Lua summary prints — and since #10125 many summaries take no parameters (E30015 "undefined identifier" carries the name only in its label). `Linkage::parseTermString` parses into a stack-local `SourceManager` destroyed before `CheckTerm`, so `-entry`, `[patchconstantfunc]` and `-specialize` locations never resolve (`-specialize Bogus` → bare `error[E30015]`); `-diagnostic-format vs` / `-enable-machine-readable-diagnostics` still print the label [labels dropped without location](../learnings/1793544034315-slang-rich-renderer-drops-span-labels-when-the-dia.md).

**Since #10125 migrated the corpus to Lua rich descriptions, rust-style rendering is unconditional** — `error[E30015]: msg`, ` --> path:line:col`, snippet — via the single-arg `diagnose(D const&)` overload. `AlwaysGenerateRichDiagnostics` and `-diagnostic-format` gate only the legacy `diagnose(pos, info, args)` path; no CLI flag restores classic single-line output for the migrated corpus. Tools re-parsing slangc stderr must handle the rust-style block — slang-test's `ParseDiagnosticUtil` is classic-only (#14518) ([rust-style is unconditional](../learnings/1794889363285-slangc-default-diagnostics-are-unconditionally-rus.md)).

**Standalone codeless notes are primary records and can lead a stream.** Attached notes always render codeless (`note: msg`), but a standalone note (`standalone_note("report-checkpoint-none", -1, ...)`) leads a stream when nothing else was emitted, and carries `[E#####]` when its code is non-negative (`note[E00103]:` from `-report-perf-benchmark`). A requireCode-style check must reject codeless error/warning headers while accepting codeless notes [SLANG_ASSERT unevaluated in release; codeless notes lead streams](../learnings/1794931872085-slang-assert-is-unevaluated-in-release-standalone-.md).

**Range underlining is not a rendering change** (#10476). `DiagnosticSpan` is `{ SourceRange range; String message; }` and `makeLayoutSpan` underlines when `begin != end`. The choke point is authoring/plumbing: DSL `getLocationExpr` maps each location to ONE SourceLoc; codegen emits `SourceRange{<single loc>}`. "Span accepts a SourceRange" is a small DSL+codegen change; "AST/IR insts *store* SourceRange" (~668/~313 sites + serialization) is a separate large follow-up ([render layer supports SourceRange](../learnings/1783523470770-slang-rich-diagnostics-render-layer-already-suppor.md)). A type-display flag (type-alias "aka") copies the `DiagnosticColor` option pattern and decorates in the diagnostics formatter, since `Type::toText` has no sink ([type-display flag](../learnings/1782215211806-slang-adding-a-diagnostic-type-display-flag-diagno.md)).

**Core-module note locations are off by one.** When E36107 cites a core-module overload, its `note: ... --> hlsl.meta.slang:N:col` gives an N one lower than the file line on GitHub or in git. Before citing a meta-file line, run `git show <sha>:source/slang/hlsl.meta.slang | sed -n Np` instead of copying the note's N. `slangc -version` can show a stale `git describe` tag in a shared checkout; prove provenance by `cmp` against `git show <sha>:...` and the binary's mtime [note line numbers are one lower](../learnings/1793744600900-slangc-core-module-note-line-numbers-are-one-lower.md).

## Severity Changes and PR Labels

**warn→error and newly diagnosing meaningless code are non-breaking**; breaking means valid code or ABI. The maintainer reverted `pr: breaking change` for a `[[vk::location]]` misuse escalation (#6216) ([warn→error non-breaking](../learnings/1782716774890-warn-error-on-an-invalid-misuse-can-still-be-label.md)); #12992 (`row_major int x;` → E39026) was bot-labeled breaking and relabeled. Default: `pr: non-breaking`, list newly rejected forms, let the maintainer escalate. CI trap: `check-pr-label` can fire a `github.ci_failed` mid-label-swap that passes on rerun; compare `issues/<n>/events` timestamps with the check-run `started_at` ([meaningless code non-breaking](../learnings/1790877742239-slang-pr-label-newly-diagnosing-meaningless-code-i.md)).

**Pin the SEVERITY in never-emitted code.** For a `warning`→`err` move (E29103, #13809), message-only CHECKs pass under both severities. Annotate `^^^ error E29xxx` and add a case where the bad code is never emitted (unused function, or a `__target_switch case spirv:` arm under `-target hlsl`). Prove the pins FAIL on master by running master's `slang-test` from the master tree root — `-bindir` does not switch the compiler (see [Release-Build Divergences](slang-build-release-divergences-and-sanitizers.md)) ([pin the SEVERITY](../learnings/1792580635936-promoting-a-slang-diagnostic-note-error-pin-the-se.md)).

**warn→error by language version is a call-site if/else**; there is no per-diagnostic knob. Copy `volatile` (`slang-parser.cpp:10284-10296`): ERROR `RemovedModifierUsage` at `>= 2026`, else WARNING `DeprecatedModifierUsage` at `>= 2025`, via `currentModule->languageVersion`. `UnintendedEmptyStatement` (**20101**) is parser-only: `Parser::ParseStatement(Stmt* parentStmt)` fires it only under `as<IfStmt>(parentStmt)`; a bare `;` is a fieldless `EmptyStmt` (`{}` → `BlockStmt`), so no false positives on empty blocks. for/while/do/catch/defer are silent because they call `ParseStatement()` with no parent — threading the parent there is the extension hook (#12296). A 202c *error* needs `SLANG_LANGUAGE_VERSION_202C` (OPEN PR #12179 only); a pure warning ships independently ([empty-statement lint](../learnings/1785434273353-empty-statement-lint-unintendedemptystatement-2010.md)).

**"Is it breaking?" is answered from the compiler, not the design.** On #13537 a draft "no" had three errors caught by OUTPUT_REVIEW: repros compiled on master, failed on the PR; "never documented" was false (the base commit's doc comment had `/// @param format` — grep the base, not only `docs/`); a test edit was misattributed. Method: 5-8 minimal repros on master and PR builds; tabulate exit codes; classify each break as covered by the proposal / consequence of design / not covered; the label is the maintainer's ([answer from the compiler](../learnings/1791569984990-is-it-breaking-answer-from-the-compiler-not-from-t.md)).

## validateEntryPoint Has No Cross-Entry-Point SV Aggregation

Conflicting/duplicate system-value semantics (#11855 multiple depth outputs; umbrella #6319) slip through because `validateEntryPoint` checks SV semantics per parameter; closing it needs an aggregation pass ([per-param SV validation](../learnings/1782860967918-slang-validateentrypoint-validates-sv-semantics-pe.md)).

## C++ API Option Plumbing: the Empty-Option-Set Clobber (DiagnosticColor)

`DiagnosticColor = ALWAYS` via `SessionDesc::compilerOptionEntries` colored only pre-codegen diagnostics, while CLI `-diagnostic-color always` colored both (#11890/#11891). `getTargetArtifact` applies `linkage->m_optionSet` then the component's own `m_optionSet` to one sink; `applySettingsToDiagnosticSink` applies color unconditionally and `getIntOption` returns AUTO for an absent option, so the empty second layer clobbers ALWAYS. The empty set is the linked **composite**'s, not the module's: `Module`'s ctor copies linkage options, but `CompositeComponentType` is populated only by `linkWithOptions()` ([CORRECTION: composite's set](../learnings/1782933741329-correction-to-11890-diagnostic-color-learning-the-.md)). `hasOption` is path-specific: `getEntryPointCode` force-materializes keys like Optimization, but on the `getTargetCode` composite path `DiagnosticColor` is genuinely absent-vs-set ([hasOption reliable here](../learnings/1782934361227-hasoption-diagnosticcolor-is-reliable-on-the-getta.md)). Test with a GPU-free `slang-unit-test` (assert `\x1b[` in the `getTargetCode` blob); a `.slang` test cannot reach the API path.

## False Positives: Adjudication and Known Families

**Adjudicate by diffing emitted code**: when a maintainer disputes a diagnostic (e.g. E41021), compile the divergent cases and diff the target output ([diff emitted code](../learnings/1783019615446-adjudicate-false-positive-warning-disputes-by-diff.md)).

**E41017 on `export __global __extern_cpp` host globals (#12006).** `checkUninitializedGlobals` exempts `IRSemanticDecoration`/`IRGlobalInputDecoration`/`IRVulkanHitAttributesDecoration` but not `IRExternCppDecoration`, which belongs there; exempting is false-negative-safe (fires only with no init block and no `Store`). Predicate width is a maintainer call ([#12006 E41017](../learnings/1783545729206-slang-12006-e41017-false-positive-on-export-global.md)).

**E36108 'llvm' is alias membership (#12007).** `[require(sm_6_0)]` + a GPU-only op reports "not compatible on target 'llvm'" even for `-target spirv`. "llvm is linked" is refuted by two controls (Debug slangc without libslang-llvm.so reproduces; `[require(spirv_1_3)]` is clean): `sm_6_0` lists cpp+llvm disjuncts and the public-decl check needs every disjunct; `llvm` names the highest-ordered failing atom. Fix: `[require(spirv, sm_6_0)]` at use sites (zero risk) vs. dropping cpp/llvm from `sm_*_version` (high blast radius) ([#12007 alias](../learnings/1783547031032-slang-12007-e36108-llvm-false-positive-is-the-sm-6.md)).

## E36110/E36108 Interface-Conformance False Positive (#12755)

A `public struct` implementing a `public interface` whose method calls `normalize` fails with **E36110** ("capability 'cuda_sm_2_0' incompatable...") or **E36108** ("target 'llvm'") even for `-target hlsl`; removing `normalize` or making the impl non-exported fixes it. Root cause: stdlib fns advertise targets they WORK ON — `normalize` is `[require(cpp_cuda_glsl_hlsl_metal_spirv_wgsl_llvm, sm_4_0_version)]`, and `sm_4_0_version` includes `_cuda_sm_2_0`. Front-end `_propagateRequirement` UNION-joins every callee's full `[require]` across all targets (`-target` applies only in IR); a Public decl's inferred set is CLAMPED and the witness-table check (`checkCapabilityRequirement(MustHaveEqualAbstractAtoms, ...)`) fires, while an internal decl takes the JOIN path (in Slang 2026+ members inherit the parent's visibility). One defect, routed by `hasTargetAtom`: E36108 on a target-COUNT mismatch, E36110 on an extra SUB-CAP within a shared target.

**Discriminator and fix:** an extra TARGET the impl merely supports is spurious; an extra SUB-CAP it needs within a shared target is legit (`capability2.slang`'s `spvGroupNonUniformArithmetic` must keep failing). Explicit-`[require]` impls keep `MustHaveEqualAbstractAtoms`; inferred-only impls use `AvailableCanHaveSubsetOfAbstractAtoms` against the requirement PROJECTED to the requested targets, strict when none (`SLANG_TARGET_UNKNOWN`). `isTargetVersionAtom` omits cuda SM atoms, so a version-vs-feature cut is unsound. ([inherits full cross-target require](../learnings/1787690962502-e36110-e36108-false-positive-public-interface-impl.md), [witness-table projection fix](../learnings/1787698928314-e36108-e36110-interface-conformance-false-positive.md)).

## E30082 float→double Tags Only Scalar Conversions (#12930)

**E30082** fires in `SemanticsVisitor::_coerce` only at `CoercionSite::Argument`, when the chosen initializer carries `kBuiltinConversion_FloatToDouble` and `fromExpr` is not a `FloatingPointLiteralExpr`. Only the scalar `double.__init(float)` has that tag; vector/matrix use one generic init with `__implicit_conversion($(cost))`, so the kind is `Unknown` and they warn silently. Tagging the generic init would catch every float-family conversion (double→float, half→float); the fix peels vector/matrix to the element `BasicExpressionType` at the emission site and warns on Float→Double, retiring the scalar-only tag. E30082 had no test coverage ([scalar-only tag](../learnings/1788791945839-e30082-float-double-warning-only-tags-scalar-conve.md)).

**The literal exemption is syntactic (#14057)**: `takeD((10e+16))` and `takeD(c ? 10e+16 : 1.0)` warn (the paren / float `?:` is converted, even when exact); bare literal, `d * 10e+16`, initialization, assignment and return are silent; `-lit` stays a literal (the parser folds the minus). Since #11513 the lexer parses unsuffixed/`f` decimal literals as `float`, so `FloatingPointLiteralExpr::value` is already rounded and an exactness check needs the raw `LiteralExpr::token`; pre-#11513 builds emit the same CUDA value, so no regression. The value-based precedent is E40016 IntegerConstantOverflow in the same `_coerce` block [literal exemption is syntactic](../learnings/1793311782255-e30082-literal-exemption-is-syntactic-unsuffixed-f.md).

## Rolling Out a New Conversion Warning: Corpus Fallout and Fixture Mechanics (#14834)

Reusing E30081 for implicit bool→integer conversions (draft PR #14839) surfaced **340 sites across 89 test files** — the triage memo's static scan covered only the bootstrap module, not the test corpus, so budget a rollout from a suite run. On failure the DIAGNOSTIC_TEST harness prints "Suggested annotations you can copy" — generate CHECKs from real compiler output, never hand-computed caret columns (each E30081 = 2 records = 2 CHECK rows). Fixture edits need statement-level tokenization (a regex pass corrupted multi-statement lines, `==`-lines, `|=`), anchored to the recorded source line, guarded on single-`;` lines, with re-runs as the corruption oracle. Generated tests say DO NOT EDIT — change `extras/test-generators/` and regenerate. Slang precedence: `^` binds TIGHTER than `<` (unlike C). A type-keyed branch hoisted ABOVE a cost-gated branch must carry the full predicate in the else-if — guard-only swallows non-matching conversions (bool→float went silent). Critique-tracker riders: REQUIREMENTS URLs need `#issue-<databaseId>` from `gh api repos/<o>/<r>/issues/N --jq .id` (guesses silently unrecord rounds); `developerInstructions` on the first STAGE call makes later codex-reply rounds record; never attest a tracker-written file — it self-invalidates on the next append ("reviewed artifacts changed") ([#14834 corpus fallout + suggestion loop](../learnings/1796307751185-slang-14834-bool-int-warning-corpus-fallout-diagno.md)).

Round-2 review rules from the same rollout: when a reviewer's restore-suggestion and a coverage question collide, prefer restore-and-flag — un-skipping the `-Wno-30081` directive additions regained bool+float/bool+intptr join coverage AND removed the contradiction, strictly better than a rationale rewrite. And comment claims must match BOTH warning paths after adding a type-keyed branch — "bool joining an integer base is the one exception" was falsified by bool+FLOAT joins warning via the pre-existing cost branch; enumerate which OLD paths still fire on adjacent shapes ([#14834 round-2 nits](../learnings/1796319363665-slang-14834-round-2-nits-wno-30081-un-skip-beats-r.md)).

## Claiming a Diagnostic Id: Open-PR Sweep and Severity Lock

**Claiming a new diagnostic id is an open-PR sweep, and ids are severity-locked.** Human PRs claim ids too: the recipe that caught the 39034 three-way collision (then 39037 vs open PR #13926) paginates `pulls?state=open&sort=updated&direction=desc` (~300 most-recent cover the active drafts), fetches each PR's `slang-diagnostics.lua` patch, and greps `^\+.*39xxxx` into a claimed-id map — provisional until merge; re-check at undraft. The FIDDLE validator (build-time, fatal 400002) rejects a numeric id shared across severities (else -warnings-disable/-warnings-as-errors cannot address them by number), so the 39999 "waiting to be placed" slots are error-locked; a new `warning()` needs a virgin id, avoiding the low 3xxxx gaps (30038-30046 are RETIRED; reuse silently re-triggers user -warnings-disable flags). Renumbering has a silent-failure mode: a missed `CHECK-NOT: warning{{.*}}<id>` matches NOTHING after the renumber and FileCheck stays green forever — acceptance = `grep -rn <old-id>` returns ZERO hits ([ID renumbering: open-PR sweep, dead CHECK-NOT](../learnings/1796213140071-diagnostic-id-renumbering-full-open-pr-sweep-dead-.md), [diagnostic ids are severity-locked](../learnings/1796241417049-slang-diagnostic-ids-are-severity-locked-compare-c.md)). Test-harness riders: COMPARE_COMPUTE legs validate "standard error = {}", so a new warning on exercised code breaks them (opt out with `-Xslang -warnings-disable -Xslang <code>`; SIMPLE tolerates stderr); warning-only DIAGNOSTIC_TESTs need `diag=CHECK,exit-code=0` with caret width = token width.

## Deep-Dive Incidents & Case Studies (split out)

The worked *incidents* (E36121-as-a-pre-existing-discard, one-site guard completeness, #8785 ICE/SIGSEGV, the severity-downgrade-receiver rule, shared-formatter golden regressions, `(Struct)0` deprecation, the std140 source-loc drop) live on the companion page [Slang Diagnostics: Deep-Dive Incidents & Case Studies](slang-misc-diagnostics-deep-dives.md).

**Source learnings (44):**
- [Diagnostic message PRs do not regenerate the diagnostics-catalog snapshot](../learnings/1796761313939-diagnostic-message-prs-do-not-regenerate-the-diagn.md)
- [Removing a Slang diagnostic requires syncing the diagnostics-catalog data bundle](../learnings/1794929291002-removing-a-slang-diagnostic-requires-syncing-the-d.md)
- [slangc default diagnostics are unconditionally rust-style post-#10125; no flag restores classic](../learnings/1794889363285-slangc-default-diagnostics-are-unconditionally-rus.md)
- ['Is it breaking?' — answer from the compiler, not the design doc](../learnings/1791569984990-is-it-breaking-answer-from-the-compiler-not-from-t.md)
- [Empty-statement lint (20101) is a parser check keyed on parent-stmt type](../learnings/1785434273353-empty-statement-lint-unintendedemptystatement-2010.md)
- [stale E30055 catalog test is a syntax error](../learnings/1780347335365-slang-11407-stale-30055-catalog-test-is-a-syntax-e.md)
- [catalog generated tests have 3 provenance stores](../learnings/1780352287480-slang-diagnostics-catalog-generated-tests-have-3-d.md)
- [verifying DIAGNOSTIC_TEST fixes](../learnings/1780352916926-verifying-slang-docs-generated-test-diagnostic-tes.md)
- [doc_section_digest backfill not trivial](../learnings/1780354236062-slang-11410-doc-section-digest-backfill-is-not-tri.md)
- [catalog drift in _classify/cmd_list_stale](../learnings/1780355704625-slang-11410-catalog-drift-lives-in-classify-cmd-li.md)
- [regenerate.py is lint, not generator](../learnings/1780358048390-slang-diagnostics-catalog-regenerate-py-is-lint-to.md)
- [diagnostic-numbering caveat](../learnings/1780489631750-slang-shader-coverage-64-bit-counter-feasibility-d.md)
- [diagnostics are Lua-driven](../learnings/1786010193246-slang-diagnostics-moved-from-slang-diagnostic-defs.md)
- [cross-file pragma warning scope breaks](../learnings/1780594750097-slang-cross-file-pragma-warning-scope-breaks-via-a.md)
- [warnings render as warning[ECODE]; CHECK-NOT: warning NNNNN is vacuous](../learnings/1780600389554-slang-warnings-render-as-warning-ecode-check-not-w.md)
- [stdlib deprecate-and-hide two mechanisms](../learnings/1780918035054-slang-stdlib-deprecate-and-hide-from-docs-deprecat.md)
- [core-module deprecate-but-hide achievable today](../learnings/1780943246982-slang-core-module-deprecate-but-hide-from-online-d.md)
- [Diagnostics::Unimplemented is Severity::Internal](../learnings/1781784301760-slang-diagnostics-unimplemented-is-severity-intern.md)
- [rich diagnostic renderer zero-width EOF span](../learnings/1782151944896-slang-rich-diagnostic-renderer-mishandles-zero-wid.md)
- [diagnostic callback API legacy severity-less](../learnings/1782215106250-slang-diagnostic-callback-api-legacy-severity-less.md)
- [adding diagnostic type-display flag](../learnings/1782215211806-slang-adding-a-diagnostic-type-display-flag-diagno.md)
- [warn→error is non-breaking](../learnings/1782716774890-warn-error-on-an-invalid-misuse-can-still-be-label.md)
- [newly diagnosing meaningless code is pr: non-breaking](../learnings/1790877742239-slang-pr-label-newly-diagnosing-meaningless-code-i.md)
- [pin source citations to comment text not line numbers](../learnings/1780177496970-pin-slang-source-citations-to-comment-text-or-func.md)
- [validateEntryPoint: per-param SV semantics, no aggregation (#11855)](../learnings/1782860967918-slang-validateentrypoint-validates-sv-semantics-pe.md)
- [CORRECTION: empty option set is the COMPOSITE's](../learnings/1782933741329-correction-to-11890-diagnostic-color-learning-the-.md)
- [hasOption(DiagnosticColor) reliable on getTargetCode composite path](../learnings/1782934361227-hasoption-diagnosticcolor-is-reliable-on-the-getta.md)
- [adjudicate false-positive disputes by diffing emitted code](../learnings/1783019615446-adjudicate-false-positive-warning-disputes-by-diff.md)
- [render layer already supports SourceRange](../learnings/1783523470770-slang-rich-diagnostics-render-layer-already-suppor.md)
- [#12006 E41017 false positive on export __extern_cpp globals](../learnings/1783545729206-slang-12006-e41017-false-positive-on-export-global.md)
- [#12007 E36108 'llvm' is sm_6_0 alias membership](../learnings/1783547031032-slang-12007-e36108-llvm-false-positive-is-the-sm-6.md)
- [E36110/E36108 (#12755): public impl inherits stdlib cross-target require](../learnings/1787690962502-e36110-e36108-false-positive-public-interface-impl.md)
- [#12755 at the witness-table check: projected-subset fix](../learnings/1787698928314-e36108-e36110-interface-conformance-false-positive.md)
- [E30082 tags only scalar float→double (#12930)](../learnings/1788791945839-e30082-float-double-warning-only-tags-scalar-conve.md)
- [note→error: pin the SEVERITY in never-emitted code](../learnings/1792580635936-promoting-a-slang-diagnostic-note-error-pin-the-se.md)
- [E30082 literal exemption is syntactic; #11513 lexer rounding](../learnings/1793311782255-e30082-literal-exemption-is-syntactic-unsuffixed-f.md)
- [rich renderer drops span labels without resolvable location](../learnings/1793544034315-slang-rich-renderer-drops-span-labels-when-the-dia.md)
- [SLANG_ASSERT unevaluated in release; codeless notes lead streams](../learnings/1794931872085-slang-assert-is-unevaluated-in-release-standalone-.md)
- [slangc core-module note line numbers are one lower than hlsl.meta.slang on GitHub](../learnings/1793744600900-slangc-core-module-note-line-numbers-are-one-lower.md)
- _Catalog: [[wiki/index.md]]_
- [ID renumbering: open-PR sweep, dead CHECK-NOT](../learnings/1796213140071-diagnostic-id-renumbering-full-open-pr-sweep-dead-.md)
- [diagnostic ids are severity-locked; COMPARE_COMPUTE legs need empty stderr](../learnings/1796241417049-slang-diagnostic-ids-are-severity-locked-compare-c.md)
- [#14834 corpus fallout + suggestion loop](../learnings/1796307751185-slang-14834-bool-int-warning-corpus-fallout-diagno.md)
- [#14834 round-2 nits](../learnings/1796319363665-slang-14834-round-2-nits-wno-30081-un-skip-beats-r.md)
- [E prefix: 3 producer sites, 2 silent-drop consumers; codes not severity-partitioned](../learnings/1797285216896-slang-diagnostic-code-e-prefix-3-producer-sites-2-.md) — #15146: annotation + language-server parsers hard-require `E`; a W prefix needs render-time severity
