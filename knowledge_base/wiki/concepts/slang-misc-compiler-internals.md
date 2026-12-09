---
title: "Slang Compiler Internals: Parser, IR, Types, and Language Semantics"
type: concept
group: slang-grab-bag
tags: [parser, IRBuilder, type-interning, module-import, autodiff, SLANG_ASSERT, String, AST, DeclRefType, ThisType, source-location, lexer, constref, immutable-location, opaque-type, copy-elision, com-api, loadmodule, ownership, ffi]
source_count: 32
---

# Slang Compiler Internals: Parser, IR, Types, and Language Semantics

Internal compiler mechanics: lexer and parser gaps, IR builder source-location stamping, type interning and dual-representation bugs, module import/re-export and debug-info semantics, autodiff conventions, release-build assert behavior, platform macros, and runtime data-structure gotchas.

Rules this page once carried only in its TL;DR live on the sibling pages that cite them: COM ownership, `MakeVectorFromScalar` operand order, `ParseDeferStatement`, canonical predicates (`isPointerToImmutableLocation`) → [[wiki/concepts/slang-compiler-api-ownership-and-frontend-guards.md]]; `slang.h` pointer-size guard, `offsetof` on versioned structs, `buildHash` `intValue2`, `-g` codegen side effects → [[wiki/concepts/slang-compiler-generics-and-build-options.md]]; enum `CountOf` sentinels, `RECORD_OUTPUT`, `Slang::Exception` across dylibs → [[wiki/concepts/slang-compiler-serialization-and-enums.md]]; `findAttrs<T>`, `CastEnumToInt` pass gating, the empty-struct fix layer → [[wiki/concepts/slang-compiler-ir-type-legalization.md]]; `as<derived>` ordering, reverse modifier lists, escape validation, `-capability` scope → [[wiki/concepts/slang-compiler-frontend-and-checking.md]]; layout policy, `SV_Target`, `validateEntryPoint`, E38052 → [[wiki/concepts/slang-compiler-parameter-binding-and-layout.md]]; probe scope and the raw-capability-array readers → [[wiki/concepts/slang-compiler-probe-discipline-and-type-naming.md]].

## TL;DR

- **`SLANG_ASSERT` compiles to `SLANG_ASSUME` (a UB license) in release, not a runtime check.** Never pair `SLANG_ASSERT(x)` with a runtime `if (x)` on the same `x`: the optimizer may delete the guard. Use `SLANG_RELEASE_ASSERT` to fail loudly, or keep only the `if`. Retesting an assert ICE under `SLANG_ASSERT=release-assert-only` suppresses that assert — a false "fixed".
- **`getStringLiteralTokenValue` has its own hex decoder missing `+10` for a–f/A–F**; replace the inline ladder with the shared `CharUtil::getHexDigitValue`, do not add a third decoder.
- **Each statement parser owns its terminator.** `ParseThrowStatement` never reads `;`, so `if (c) throw 1; else return 2;` is REJECTED (the `else` is orphaned). Test the unbraced if/else shape; prove a parse by emitted code, not error text. Requiring `;` does not tighten greedy expression absorption.
- **`ParseDeclName` is shared by function and variable declarators** (`int operator+ = 10;` parses); fix at `CompleteVarDecl`. `parseTypeDef` lacks the trailing-array form; fix with the shared declarator machinery.
- **`IRBuilderSourceLocRAII` may already stamp new insts** — check explicit `sourceLoc =` assignments by deleting them, not by assumption.
- **`ASTBuilder::getOrCreate<T>` keys on syntax class AND operands**, so `ThisType` and `DeclRefType` for one base are distinct `Type*`. Fix the representation canonicalization, not the divergence site.
- **Module import:** `using namespace N;` is lookup-local and never re-exported; the `parentDecl == moduleDecl` re-export conjunct is load-bearing via plain transitive `import`; global `type_param` names are NOT merged across imports.
- **`#include`'d files get an `IRDebugSource` but NO `IRDebugCompilationUnit`** (imported modules do get one). Verify every X in scope HAS a Y before recommending an X→Y lookup.
- **For an old serialization bug with a precise line pointer, `git log -S` the symbol first** — #6557 was already removed by the RIFF rewrite (#7041); the deliverable is the missing cross-module regression test.
- **Post-link entry-point result layouts are not refreshed** for the associated type of an `export` struct (#9580) — fix producer-side, not with a null-guard.
- **Reverse-mode autodiff shapes a differentiable `out T y` as a bare `in T.Differential` with no primal writeback**; forward-mode `DifferentialPair` intuition does not transfer.
- **Scope NRVO for by-value opaque returns to genuinely-opaque handles, not all `[__NonCopyableType]`** — bit-copyable tagged structs regress `defer`, `x = f(x)` and throwing partial writes.
- **Scalar `?:` short-circuits by design; vector `?:` does not** and is deprecated in favor of `select`.
- **Default optimization level is `Default` (1), not `None`** — detect explicit `-O` with `hasOption(CompilerOptionName::Optimization)`.
- **Slang platform macros are value-style and always defined (0 when inactive)**, so `#ifdef SLANG_OSX` is always true; a presence→value conversion drops iOS — use `SLANG_APPLE_FAMILY`.
- **`Slang::String` is copy-on-write with a shallow copy ctor** — deep-copy with `String(x.getUnownedSlice())` under the producer's lock to share across threads.
- **`canCoerce` probes call with `outExpr == nullptr`**, so a `return true` nested in `if (outExpr)` makes init-lists fail as arguments.
- **`#language slang <ver>` overrides the default per file, but all primaries are preprocessed before parsing, so a later primary's directive governs the whole module** — never gate lexer diagnostics on the file-local value.
- **The `SLANG_ASSERT` env var is parsed on every platform**; only the `system` and `debugbreak` modes are Windows-gated.
- **No module-only dependency enumeration API on a plain `IModule`** (`getDependencyFilePath` mixes `import`s and includes). Workaround: snapshot `getLoadedModuleCount/getLoadedModule` around the load.
- **`IRBuilder::getSet` sorts on lazily-assigned `getUniqueID`, so set order is host-compiler dependent.** Pre-assigning IDs in iteration order gives byte-identical output; sequencing the comparator's calls does not.
- **Before re-reporting a silent chain as parked, search all-state PRs referencing the issue** and re-verify the defect at HEAD — the assignee may have shipped their own fix.

## Lexer: Hex-Digit Decoder Bug

Slang has two hex-digit decoders. The shared, correct one is `CharUtil::getHexDigitValue` (`source/core/slang-char-util.h`), used by char literals. String literals use an inline if/else ladder in `getStringLiteralTokenValue` (`slang-lexer.cpp`) that omits `+ 10` for a–f/A–F, so `"\xff"` silently becomes `0x55` ('U'). A sibling char-literal bug: `getCharLiteralValue` re-decodes a single `0xff` byte as UTF-8 and reads past the buffer. The fix replaces the inline ladder with `CharUtil::getHexDigitValue`; both decoders also lack overflow checks ([slang-lexer.cpp has a duplicate hex-digit decoder with an off-by-ten bug](../learnings/1779805764133-slang-lexer-cpp-has-a-duplicate-hex-digit-decoder-.md)).

## Parser: ParseDeclName Shared by Func and Var

`ParseDeclName` is shared by function and variable declarators, so `int operator+ = 10;` is silently accepted as a variable named `operator+`. Function-vs-variable disambiguation happens later, at the commit point, so the fix belongs in `CompleteVarDecl`, not in the shared name reader ([slang ParseDeclName shared by func and var declarators accepts operator names](../learnings/1781823315708-slang-parsedeclname-shared-by-func-and-var-declara.md)).

`parseTypeDef` handles only the leading-array form, so the C/HLSL trailing-array form `typedef int arr[2];` fails with an unexpected-integer-literal error. The principled fix routes typedef through the shared declarator machinery instead of patching the typedef-specific path ([Slang typedef trailing-array parse gap (parseTypeDef vs declarator machinery)](../learnings/1781218629168-slang-typedef-trailing-array-parse-gap-parsetypede.md)).

**A missing terminator in one statement parser also makes the compiler REJECT valid code (#12326).** The dispatch framework never consumes semicolons; each statement parser reads its own. `ParseThrowStatement` (`slang-parser.cpp:7580-7587`) returns right after `ParseExpression()` with no `ReadToken(TokenType::Semicolon)`, unlike `return`/`break`/`continue`/`discard` (`defer` omits it correctly, because its nested Stmt carries the terminator). With `if (n < 0) throw 1; else return 2;`, `parseIfStatement` gets the ThrowStmt back with `;` unconsumed, so the leftover `;` becomes an EmptyStmt that orphans the `else` — HEAD reports `E20001` + `E30015 undefined identifier 'else'`. When triaging any missing-terminator issue, test the unbraced `if/else` shape.

Keep two claims separate: requiring `;` does **not** tighten the expression bound. Greedy line absorption is generic to Slang's newline-insensitive grammar (`return x` ⏎ `- 5;` emits `x_0 - int(5)` even though `return` requires `;`); the requirement only turns a silent misparse into an honest diagnostic. Prove a parse by reading emitted code (HLSL `packAnyValue4_0(x_0 - int(5))` vs the control), not error text; after restoring a patched file, verify behaviorally, since a prebuilt binary keeps the patch until rebuilt. A language-version gate is wrong: `SLANG_LANGUAGE_VERSION_202C` does not exist at HEAD, and gating a fix that un-rejects valid code keeps the bug on the default version ([semicolon-less `throw` orphans a following `else` — a parser omission has an un-obvious rejection side](../learnings/1785766261707-slang-semicolon-less-throw-orphans-a-following-els.md)).

## IRBuilder Source Location RAII

`IRBuilderSourceLocRAII` in `lowerDecl` already stamps the source location of new instructions from the builder stack when `createStructKey()` runs, so an explicit `irFieldKey->sourceLoc = fieldDecl->loc` right after is likely redundant for in-source paths. Verify by deleting it, not by assuming it is necessary ([Slang: IRBuilder source-loc RAII may already stamp struct keys — explicit sourceLoc= can be redundant](../learnings/1780416359939-slang-irbuilder-source-loc-raii-may-already-stamp-.md)).

## Type Interning: DeclRefType vs ThisType Dual-Representation

`ASTBuilder::getOrCreate<T>` keys on both the syntax class and the operands, so `getOrCreate<ThisType>(base)` and `getOrCreate<DeclRefType>(base)` produce **distinct** `Type*` for the same base ([Slang getOrCreate interns on syntax class — DeclRefType vs ThisType dual-representation bugs](../learnings/1780529958264-slang-getorcreate-interns-on-syntax-class-declreft.md)). A narrow 2-file fix was superseded by the 44-file maintainer PR #11368 that canonicalized the underlying `associatedtype` constraint representation. When one logical type interns differently by access path, suspect a canonicalization gap instead of patching the divergence site ([postmortem: shader-slang/slang#11465 superseded by PR #11368](../learnings/1781114755243-postmortem-shader-slang-slang-11465-superseded-by-.md)).

## Module Import: Re-Export Semantics and Scope Chain

`using namespace N;` is lookup-local to the declaring module and is **never re-exported** through `import`. The primary-file leak that used to work was a bug, fixed as `pr: breaking` ([slang #11443 verdict: using namespace is lookup-local, primary-file leak is a breaking bug-fix](../learnings/1780477032580-slang-11443-verdict-using-namespace-is-lookup-loca.md)). The `parentDecl == moduleDecl` conjunct in the re-export filter is load-bearing via plain transitive `import`: imported module scopes are spliced onto the importer's scope chain, so weakening it to bare `as<FileDecl>` leaks transitive imports ([Slang import re-export: parentDecl==moduleDecl conjunct is load-bearing via transitive import, not using-namespace](../learnings/1780493659932-slang-import-re-export-parentdecl-moduledecl-conju.md)). Global `type_param` declarations merge within one module's global scope but **not** across imported modules ([Slang global type_param names are NOT merged across module imports](../learnings/1781372887205-slang-global-type-param-names-are-not-merged-acros.md)).

Importing a precompiled `.slang-module` produces location-less diagnostics, because IR-pass diagnostics lose file:line when the struct/field key is deserialized. See the regression verification note in [[wiki/concepts/slang-misc-pr-process-and-maintainer-workflow.md]].

**Before investigating an old serialization bug, `git log -S` the symbol to see whether a rewrite removed the cited code.** The `loadModuleFromIRBlob` "returns nullptr when A imports B" bug (#6557, a `containerData.modules.getCount() != 1` gate) is already fixed on ToT: PR #7041's RIFF rewrite removed the gate, and `ModuleChunk::find` resolves dep paths at load. Prove the disposition with an on-ToT repro (`slangc -dump-module A.slang-module`), not the vanished line numbers. The deliverable is the coverage gap: all 8 subtests of `unit-test-ir-blob.cpp` are self-contained, so the regression test registers B's blob and then loads A's blob in a fresh session ([slang#6557 loadModuleFromIRBlob-imports-module already fixed by RIFF rewrite (#7041)](../learnings/1783463091677-slang-6557-loadmodulefromirblob-imports-module-alr.md)). Serialized-module loading already works in slang-wasm (the embedded core module goes through `loadCoreModule`), so a wasm IR-blob feature needs only bindings. Dedup such reports with 2-3 phrasings — "loadModuleFromIRBlob" misses the older "IR binary modules" issue (#8744) ([wasm IR-blob loading needs only bindings](../learnings/1792084496275-batch-external-reporter-files-issue-pr-together-al.md)).

**An entry point returning the associated type of an `export`/`extern` struct crashes SPIR-V codegen (#9580, a PR #8603 regression).** The return type resolves to the concrete struct, but the result VarLayout keeps its pre-link opaque associated-type layout, so `as<IRStructTypeLayout>` returns null and `createGLSLGlobalVaryingsImpl` asserts or segfaults; the post-link refresh fires only when the result is directly the extern struct. The principled fix rebuilds entry-point result layouts post-link, not a null-guard; the reporter (@h3r2tic) already prototyped it, so help land that branch ([slang#9580 assoc-type-of-export-struct entry-point return crashes — stale post-link result layout (PR #8603 regression)](../learnings/1783557222885-slang-9580-assoc-type-of-export-struct-entry-point.md)).

**Debug info distinguishes `import` from `#include`.** `emitDebugSource` runs for every source file, but `emitDebugCompilationUnit` (`slang-lower-to-ir.cpp:15418`) requires `debugInfoLevel >= Standard && !source->isIncludedFile()`, and only the preprocessor `#include` path calls `setIncludedFile()`. So an `#include`'d file has an `IRDebugSource` but no `IRDebugCompilationUnit`, while an imported module's primary source has its own CU. For the #11983 DebugFunction-scope fix, a `DebugSource → CU` map keyed on `debugFunc->getFile()` would fix imported functions but miss include-defined ones; the correct fix (Approach B) stores the scope/CU on `IRDebugFunction` at IR generation. "Every source file has a CU" was false by design — verify every X in scope has a Y before recommending an X→Y lookup ([slang #include'd file gets a DebugSource but NO DebugCompilationUnit — defeats any DebugSource→CU map (#11983)](../learnings/1784282376505-slang-include-d-file-gets-a-debugsource-but-no-deb.md)).

## Autodiff: Backward Diff Out-Parameter Convention

In reverse-mode autodiff, a differentiable `out T y` becomes a **bare `in T.Differential`** in the synthesized backward function, and `bwd_diff` writes back no primal values. Forward mode shapes `out` as `out DifferentialPair<T>` with primal and tangent, so forward-mode intuitions do not transfer ([slang bwd_diff out-param convention — bare in-differential seed, no primal writeback](../learnings/1780332708129-slang-bwd-diff-out-param-convention-bare-in-differ.md)).

**Loop-start / induction-counter reconstruction (#12070, via slangpy#1051)** is still unfixed at master `53b76e6d3`: `counterOffset = loopInst->getArg(paramIndex)` feeds a raw `emitAdd(..., counterOffset)` with no remap or guard, while the sibling site is guarded. Of two candidate fixes, an unconditional `hoistInfo->storeSet.add(counterOffset)` forces a store past checkpoint policy; registering the offset as a **synthetic checkpoint dependency in `processFunc`** lets the policy decide, and also catches a second defect: the synthetic reverse count is always `int`, so an `int16_t`/`int64_t` induction variable yields a mixed-width add and invalid SPIR-V. That fix was the assignee's own PR (#12299), found only after 22 days of silence: before re-affirming a park, search all-state PRs referencing the issue and the assignee's recent PRs, re-verify at HEAD, and recommend (never perform) closing the superseded draft ([supervisor nudge on a silent escalation — check whether the assignee shipped their OWN PR before re-reporting "parked"](../learnings/1785761376469-supervisor-nudge-on-a-silent-escalation-check-whet.md)).

**NRVO for opaque non-copyable returns (#12197).** Returning `RayQuery<...>` by value miscompiles because the callee value-copies the opaque handle into the return destination (a no-op OpLoad+OpStore); the fix aliases the single named-return local to the return-destination parameter. Gating that on `isNonCopyableType` is too broad: `[__NonCopyableType]` also marks bit-copyable tagged structs whose by-value return already works, and aliasing them regresses `defer`, `x = f(x)` and throwing-path partial writes. A shared `isNonCopyableOpaqueType` (RayQuery/HitObject) makes those regressions impossible by construction. Adversarial codex CODE_REVIEW caught both regressions; a green 2113-test suite without that coverage did not ([NRVO for opaque non-copyable returns must be scoped to opaque HANDLES, not all [__NonCopyableType] (#12197)](../learnings/1784798335581-nrvo-for-opaque-non-copyable-returns-must-be-scope.md)).

## Scalar vs Vector Ternary Short-Circuit Semantics

A scalar-condition `?:` short-circuits by lowering to if-else control flow (design intent, target-independent). A vector-condition `?:` does **not** short-circuit and is deprecated in favor of `select`. The language-reference doc was stale and was corrected (#11403) ([Slang `?:` short-circuit semantics + #11403 disposition (scalar short-circuits by design; vector does not)](../learnings/1780345715837-slang-scalar-short-circuits-by-design-vector-does-.md)).

## SLANG_ASSERT and Release Build Behavior

`SLANG_ASSERT` compiles to `SLANG_ASSUME` (an undefined-behavior license) in release builds, so it is not a runtime check, and narrowing an existing predicate can introduce release-only UB right before a dereference. Use `SLANG_RELEASE_ASSERT` to fail loudly in release ([Slang: SLANG_ASSERT is a no-op (SLANG_ASSUME/UB-license) in release builds — use SLANG_RELEASE_ASSERT to actually fail loudly](../learnings/1781807946287-slang-slang-assert-is-a-no-op-slang-assume-ub-lice.md)). Unlike libc `assert()` under `NDEBUG`, it is not a no-op: **never pair `SLANG_ASSERT(x)` with a runtime `if (x)` on the same `x`**, because the optimizer may prove `x` true and delete the null-guard. To document an invariant but stay null-safe, drop the assert and keep the `if`. Codex CODE_REVIEW caught exactly this on PR #12206, where `SLANG_ASSERT(diagnosticFunc)` before `if (diagnosticFunc) emit;` undercut the claimed best-effort emit ([SLANG_ASSERT(x); if(x)... is a release-build UB trap](../learnings/1784847485639-slang-assert-x-if-x-is-a-release-build-ub-trap-ass.md)).

Retesting an assert-failure ICE with `SLANG_ASSERT=release-assert-only` **suppresses the exact assertion** under test and gives a false "fixed" result ([SLANG_ASSERT=release-assert-only gives FALSE 'fixed' when triaging assert-failure ICEs](../learnings/1781712984955-slang-assert-release-assert-only-gives-false-fixed.md)).

The env var is honored everywhere: `handleAssert` (`source/core/slang-signal.cpp:97`) reads `SLANG_ASSERT` on every OS; only the `system` and `debugbreak` modes remain `#if _WIN32`-gated. An older fleet-wiki claim that the variable is ignored on Linux is outdated ([SLANG_ASSERT env parsing is now cross-platform](../learnings/1796764777198-slang-assert-env-parsing-is-now-cross-platform-wik.md)).

## Optimization Level Default

The default optimization level is `OptimizationLevel::Default` (1), not `None` (0), so a `level != None` test over-warns on every ordinary compile. Detect an explicit `-O` with `CompilerOptionSet::hasOption(CompilerOptionName::Optimization)` ([Slang opt-level default is Default not None — use hasOption to detect explicit -O](../learnings/1781810067410-slang-opt-level-default-is-default-not-none-use-ha.md)).

## Platform Macros: Value-Style, Always Defined

Slang platform macros such as `SLANG_OSX`, `SLANG_LINUX` and `SLANG_VC` are **always defined** by `slang.h` (to 0 on inactive platforms), so `#ifdef SLANG_OSX` is always true wherever `slang.h` is included ([Slang platform macros are value-style (always defined) — defined()/#ifdef on them is an always-true bug](../learnings/1782281850149-slang-platform-macros-are-value-style-always-defin.md)). Converting `defined(SLANG_OSX)` to the value test `SLANG_OSX` silently drops iOS (`SLANG_OSX` is 0 there); use the `SLANG_APPLE_FAMILY` aggregate ([Presence→value SLANG_* macro conversions can silently narrow the active-platform side (iOS dropped from dlfcn)](../learnings/1782327804698-presence-value-slang-macro-conversions-can-silentl.md)).

## Slang::String Is Copy-On-Write

`Slang::String` is copy-on-write with a shallow copy constructor, so sharing one across threads needs a forced deep copy: `String(x.getUnownedSlice())` under the producer's lock yields a uniquely-owned buffer ([Slang::String is COW — deep-copy via String(x.getUnownedSlice()) to share across threads](../learnings/1782731516993-slang-string-is-cow-deep-copy-via-string-x-getunow.md)).

## Initializer List Coercion: canCoerce Probe Divergence

When brace initializers work in var-decl/return/assignment but fail as function arguments, check the `canCoerce` viability probe: it calls with `outExpr == nullptr`, so a `return true` nested inside `if (outExpr)` reports a false negative. Un-nest the `return true` so viability does not depend on whether an output AST was requested ([Slang init-list-as-argument bugs: check canCoerce viability-probe (outExpr==null) divergence](../learnings/1782736932170-slang-init-list-as-argument-bugs-check-cancoerce-v.md)). PR #11818 (issue #11730) fixed the success return, but the error return in `createInvokeExprForExplicitCtor` still calls `diagnoseRaw` on the real sink during probes, leaking hard diagnostics before overload ranking completes ([slang init-list arg coercion: #11730 fixed the success return but the ERROR return still leaks during canCoerce](../learnings/1782739042356-slang-init-list-arg-coercion-11730-fixed-the-succe.md)).

## IRBuilder::getSet Ordering: Pre-Assign IDs, Sweep Comparator Variants in One Build

For host-compiler-dependent output (#14350/#13474, `IRBuilder::getSet` sorting on lazily-assigned `getUniqueID`), do not rebuild once per candidate fix: a scratch `getenv`-switched mode inside the comparator lets ONE build cover every variant — reversed operand order, `std::stable_sort`, pre-assigned IDs — then diff the emitted HLSL by md5. Result on #14350: `stable_sort` alone reorders a 5-conformer set, so sequencing the comparator's calls is not a fix; pre-assigning IDs in iteration order gives byte-identical output under all variants. Build with GCC (Debian clang 14 cannot compile master). A `git worktree` on the shared clone needs `git -c protocol.file.allow=always submodule update --init --recursive` (the submodule URLs are local paths), and `SLANG_ENABLE_TESTS` requires `SLANG_ENABLE_SLANG_RHI=ON` ([set-order stand-in matrix; Clang 14 can't build master](../learnings/1794427105962-slang-set-order-stand-in-matrix-env-var-switched-c.md)).

## #language Directive Precedence

Each file starts at `optionSet.getLanguageVersion()` (`slang-compile-request.cpp:324`); `HandleLanguageDirective` (`slang-preprocessor.cpp:4568`) assigns the directive's version unconditionally, and the value is written back only if a directive was seen, so directive-less files keep the default. `slangc -std`/`-lang` already sets `CompilerOptionName::LanguageVersion`, so a per-file default feature (slangd) only needs to feed that option. Valid versions are `legacy`/2018, 2025 and 2026; `maybeUpgradeLanguageVersionFromLegacy` bumps LEGACY→2025 on a visibility modifier. A directive propagates only through textual `#include`, not across an `import` boundary ([Slang #language directive precedence: unconditional per-file override of the option-set default](../learnings/1782153228750-slang-language-directive-precedence-unconditional-.md)).

One scope correction (#14902): within a single compile request every primary file is preprocessed before parsing, so a `#language` in ANY later primary file selects the version for the whole module, earlier files included. A version-gated lexer diagnostic therefore defers until after module-wide version resolution rather than reading the file-local value mid-lex ([lexer diagnostics gated by #language need module-wide deferral](../learnings/1796685793819-lexer-diagnostics-gated-by-language-need-module-wi.md)); mechanics on [[wiki/concepts/slang-language-preprocessor-and-lexer.md]].

## Module dependency enumeration: the file list mixes imports and includes; module-only needs a session snapshot

`IModule::getDependencyFilePath()` returns one list in which `import`s and `__include`/`#include` files are indistinguishable, because `Module::addModuleDependency` and `addFileDependency` both feed the same file-dependency list. Verified against master and release v2026.23.1 ([module-only dependency enumeration vs file dependencies](../learnings/1796727044008-slang-module-only-dependency-enumeration-versus-fi.md)):

- `IModulePrecompileService_Experimental` CAN enumerate module-only dependencies, but only on a **composite component**; on a plain `IModule` its getters are stubs returning 0.
- The stable workaround is snapshotting `ISession::getLoadedModuleCount()`/`getLoadedModule()` around the load and excluding the root and previously loaded modules.
- `__include` itself remains supported; the gap is only a module-only path enumeration API (user feature request: slang#14917).

**Source learnings (32):**
- [set-order stand-in matrix; Clang 14 can't build master](../learnings/1794427105962-slang-set-order-stand-in-matrix-env-var-switched-c.md) — pre-assign getUniqueID
- [semicolon-less `throw` orphans a following `else` (#12326)](../learnings/1785766261707-slang-semicolon-less-throw-orphans-a-following-els.md)
- [supervisor nudge on a silent escalation (#12070)](../learnings/1785761376469-supervisor-nudge-on-a-silent-escalation-check-whet.md)
- [NRVO scoped to opaque HANDLES, not all [__NonCopyableType] (#12197)](../learnings/1784798335581-nrvo-for-opaque-non-copyable-returns-must-be-scope.md)
- [SLANG_ASSERT(x); if(x)... is a release-build UB trap](../learnings/1784847485639-slang-assert-x-if-x-is-a-release-build-ub-trap-ass.md)
- [lexer hex-digit decoder bug](../learnings/1779805764133-slang-lexer-cpp-has-a-duplicate-hex-digit-decoder-.md)
- [bwd_diff out-param convention](../learnings/1780332708129-slang-bwd-diff-out-param-convention-bare-in-differ.md)
- [scalar short-circuits, vector does not](../learnings/1780345715837-slang-scalar-short-circuits-by-design-vector-does-.md)
- [IRBuilder source-loc RAII may already stamp](../learnings/1780416359939-slang-irbuilder-source-loc-raii-may-already-stamp-.md)
- [using namespace is lookup-local](../learnings/1780477032580-slang-11443-verdict-using-namespace-is-lookup-loca.md)
- [import re-export parentDecl==moduleDecl conjunct](../learnings/1780493659932-slang-import-re-export-parentdecl-moduledecl-conju.md)
- [getOrCreate interns on syntax class](../learnings/1780529958264-slang-getorcreate-interns-on-syntax-class-declreft.md)
- [postmortem: ThisType/DeclRefType superseded by canonicalization](../learnings/1781114755243-postmortem-shader-slang-slang-11465-superseded-by-.md)
- [typedef trailing-array parse gap](../learnings/1781218629168-slang-typedef-trailing-array-parse-gap-parsetypede.md)
- [global type_param names not merged across imports](../learnings/1781372887205-slang-global-type-param-names-are-not-merged-acros.md)
- [SLANG_ASSERT release-assert-only false fixed](../learnings/1781712984955-slang-assert-release-assert-only-gives-false-fixed.md)
- [SLANG_ASSERT is a no-op in release](../learnings/1781807946287-slang-slang-assert-is-a-no-op-slang-assume-ub-lice.md)
- [opt-level default is Default not None](../learnings/1781810067410-slang-opt-level-default-is-default-not-none-use-ha.md)
- [ParseDeclName shared by func and var](../learnings/1781823315708-slang-parsedeclname-shared-by-func-and-var-declara.md)
- [#language directive precedence](../learnings/1782153228750-slang-language-directive-precedence-unconditional-.md)
- [Lexer diagnostics gated by #language need module-wide deferral](../learnings/1796685793819-lexer-diagnostics-gated-by-language-need-module-wi.md)
- [Slang module-only dependency enumeration versus file dependencies](../learnings/1796727044008-slang-module-only-dependency-enumeration-versus-fi.md) — slang#14917
- [SLANG_ASSERT env parsing is now cross-platform](../learnings/1796764777198-slang-assert-env-parsing-is-now-cross-platform-wik.md)
- [platform macros are value-style](../learnings/1782281850149-slang-platform-macros-are-value-style-always-defin.md)
- [presence→value macro conversions drop iOS](../learnings/1782327804698-presence-value-slang-macro-conversions-can-silentl.md)
- [Slang::String is COW](../learnings/1782731516993-slang-string-is-cow-deep-copy-via-string-x-getunow.md)
- [init-list arg bugs canCoerce divergence](../learnings/1782736932170-slang-init-list-as-argument-bugs-check-cancoerce-v.md)
- [init-list arg coercion #11730 fixed success but error path leaks](../learnings/1782739042356-slang-init-list-arg-coercion-11730-fixed-the-succe.md)
- [slang#6557 loadModuleFromIRBlob-imports-module already fixed by RIFF rewrite (#7041)](../learnings/1783463091677-slang-6557-loadmodulefromirblob-imports-module-alr.md)
- [slang#9580 stale post-link result layout (PR #8603 regression)](../learnings/1783557222885-slang-9580-assoc-type-of-export-struct-entry-point.md)
- [slang #include'd file gets a DebugSource but NO DebugCompilationUnit (#11983)](../learnings/1784282376505-slang-include-d-file-gets-a-debugsource-but-no-deb.md)
- [Batch external reporter files issue + PR together; slang-wasm IR-blob facts](../learnings/1792084496275-batch-external-reporter-files-issue-pr-together-al.md)
