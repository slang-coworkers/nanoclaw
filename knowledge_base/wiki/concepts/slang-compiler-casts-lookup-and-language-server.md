---
title: Slang Compiler Casts, Lookup & Language Server — Operator Resolution, Diagnostics Infra, and Module Versioning
type: concept
group: slang-grab-bag
tags: [slang, name-resolution, operators, lookup, optional, language-server, module-serialization, diagnostics]
source_count: 22
---

## TL;DR

Verified facts about Slang's front-end semantics, name resolution/lookup, the language server, and
module serialization — the kind of ground truth you must re-check against HEAD before asserting it,
because even maintainers get surprised.

- **A fallible `as` cast already yields `Optional<T>`, not a bare `T`** — so `if(let)`/`guard let`
  support `as`-operands for free (both are duck-typed on `.hasValue`/`.value`). The negative control
  (`B direct = obj as B;` failing E30019) is what proves the wrapper.
- **Slang infix operator resolution (`a OP b`) is pure lexical scope-chain lookup of the operator
  name — operand types play NO role.** No member-declared binary/unary operator is reachable; only
  free functions resolve. The only exceptions using member lookup are `operator()` and
  `__subscript`. This is documented + test-pinned as intentional. The maintainer-preferred fix for
  "an operator you declared is never honored" is a *declaration-site diagnostic* in
  `checkCallableDeclCommon`, not making member operators resolvable (a language-design change).
- **Constraint-suggestion diagnostics (#13225) have three classification traps**: an interface
  default method's hidden `This` is a `GenericTypeParamDecl` (exclude via
  `defaultImplDecl->thisTypeDecl`), `v::m` on a value has a non-`TypeType` base (read
  `StaticMemberExpr` from the expr), and `DIAGNOSTIC_TEST diag=` ignores note order (pin order
  with `filecheck=`).
- **`Decl::hiddenFromLookup` only affects LOCAL vars** — it's `&&`-gated on `isLocalVar`, so setting
  it on a container member (struct/type/func) has no effect. Read the *honoring* site, not just the
  field definition, before trusting "set this flag."
- **Function parameters are visible to sibling default arguments** (one `FuncDecl` scope; `_isUncheckedLocalVar` never filters a `ParamDecl`), and any call using such a default ICEs in lowering. DeepWiki says otherwise and is wrong. Defaults are lowered in the CALLER's context, so a default naming `m`/`this.m` silently reads the caller's `this` when the caller is a method (wrong code, #14380) and segfaults when it is a free function.
- **`-experimental-feature` gates `__func_extension` and `__apply` syntax as well as `[ExperimentalModule]` imports**, so enabling it in slangd changes the whole session's syntax handling.
- **`IGlobalSession::parseCommandLineArguments` discards its parse result on master (#14103)** — predict a fix's results through the deprecated `ICompileRequest::processCommandLineArguments` (same parse path), and run every in-tree `-Xslang` argv set through it before claiming "no change".
- **HLSL `for`-init scoping keys off the source language, not the extension alone** — a `-lang hlsl` before the file selects it; one after the file is ignored.
- **A `[__AttributeUsage]` struct produces a synthesized mirror `AttributeDecl`**, so completion
  returns it twice (Struct(22) + Keyword(14)); dedup by final label in `collectAttributes`.
- **Slang has NO clang-style fix-it / structured code-replacement infrastructure** anywhere — every
  "fix-it" ask resolves to either a better diagnostic/note or a new cross-cutting project.
- **A serialized `.slang-module` has TWO version axes** — the container FORMAT version and the
  semantic module version `m_version`. Both are checked on load: `m_version` has been range-checked
  against `k_min..k_maxSupportedModuleVersion` since #12905, so a `k_max` bump is not cosmetic.
- **slangd's formatter still inserts a space after `//` in test directives (#8050), but slang-test
  has accepted `// TEST:` since #8363** — verify an autoformatter-vs-test issue on BOTH halves.
- **The diagnostics path pipeline is heap-String end-to-end — no 256-char truncation exists
  in-tree (#14612)**; Windows `..`-heavy include paths fail existence checks past ~260 chars
  (checks run pre-simplify), they don't truncate.

## `as`-casts, operators, and lookup

A fallible downcast `expr as T` is typed `Optional<T>`: `visitAsTypeExpr` sets the result via
`getOptionalType(targetType)` and lowering emits `MakeOptionalValue`/`MakeOptionalNone`. The
consequence for the `guard`/`guard let` feature (slang#12612) is that any construct consuming a
"condition" supports fallible `as` for free — no special-casing. The proof is the negative control:
`Optional<B> m = obj as B;` alone could be a coercion artifact, but `B direct = obj as B;` failing
E30019 proves the static type is `Optional<B>`. Even a language-design authority (@tangent-vector)
voiced surprise that `as` wasn't returning an Optional — treat a maintainer's surprise about existing
behavior as a contested claim and re-verify against HEAD with a compile ([fallible `as` cast already
yields Optional<T>](../learnings/1787675835939-slang-fallible-as-cast-already-yields-optional-t-v.md)).

Two atoms (from parallel sessions on issue #12761, both verified at master @ 8fe3df827) establish
that Slang infix operator resolution finds candidates by pure lexical scope-chain lookup of the
operator name — operand types play no role in *finding* candidates (no `lookUpMember`, no ADL). The
path is `visitInvokeExpr`→`CheckTerm`→`visitVarExpr`→`lookUp(...expr->scope...)`→`_lookUpInScopes`,
which walks `scope->parent` only. So NO member-declared binary/unary operator is reachable via
`a OP b` — plain struct member, non-generic extension, and both unconstrained and constrained generic
extensions all fail identically; only free file-scope functions resolve, and even a found member
operator couldn't match because implicit `this` isn't counted as a call argument. The two exceptions
that DO use member lookup are `operator()` and `__subscript`/`operator[]`. This is documented +
test-pinned as intentional. The maintainer-preferred fix (established by jkwak-work, who CLOSED the
"make the user's operator win" alternative PR #11879) is a declaration-site diagnostic in
`checkCallableDeclCommon` keyed off `getParentAggTypeDeclBase(decl) != nullptr &&
!isEffectivelyStatic(decl)` + an operator name — with two traps: `isPrefixOperatorName` matches only
`-+~!` (too narrow), and you MUST exclude `operator()`/`__subscript` (34 legitimate member
definitions depend on them; there are ZERO member-style binary/unary operator definitions in-tree, so
the exclusion regresses nothing). Making member operators actually resolvable is a language-design
change (precedence/commutativity/ambiguity) above a fixer's authority ([member operators unreachable
by infix lookup — declaration-site diagnostic is the maintainer-preferred
fix](../learnings/1787705815951-slang-member-operators-unreachable-by-infix-lookup.md),
[infix operator lookup ignores member/extension-declared operators (only free functions
resolve)](../learnings/1787706116993-slang-infix-operator-lookup-ignores-member-extensi.md)).

`Decl::hiddenFromLookup` is a narrower lever than its name suggests: it's consulted only inside
`_isUncheckedLocalVar`, which returns `isUnchecked && isLocalVar(decl)`, so setting it on a non-local
decl has NO effect — `_lookUpDirectAndTransparentMembers` still returns the member. To suppress a
redundant type decl you must widen the lookup filter (`DeclPassesLookupMask`), use a modifier the
mask already excludes, or exclude structurally. Only 3 sites set the flag today (all block-scope
locals). The lesson: read the *honoring* site before trusting "set this flag," and note redeclaration
checking runs at `ReadyForReference`, phase-ordered before any use-site body lookup ([hiddenFromLookup
only affects local vars (member lookup ignores
it)](../learnings/1787706486418-slang-hiddenfromlookup-only-affects-local-vars-mem.md)).

An associated type (or typealias) declared by an interface is reachable **through a value**, not
only through the type parameter. Given `interface IHasAssoc { associatedtype assocThing; }` and
`void f<T>(T t) where T : IHasAssoc`, the statement `t.assocThing local;` compiles — `t.assocThing`
is a valid type expression — because when a member is looked up on a value base but its decl is
*effectively static*, the lookup-result constructor (`slang-check-expr.cpp:535-551`, the `else if
(isEffectivelyStatic(...))` branch) rewrites the value access to a static, type-level reference built
from the value's static type and gives it a `TypeType`, so it is accepted where a type is expected
(`ExpectAType`). `isEffectivelyStatic` (`slang-check-decl.cpp:1512`) treats `AggTypeDecl` and
`SimpleTypeDecl` as static, and `AssocTypeDecl : public AggTypeDecl`, so associated types qualify
(`tests/language-feature/dynamic-dispatch/assoc-type-dynamic-dispatch.slang`). Review-calibration
(PR #13225): a reviewer suggested a constraint-suggestion diagnostic should reject
type-only/associated-type requirements on the *value-access* branch because "`v.m` can't reach
`associatedtype m`" — that premise is FALSE (the suggestion `where T : IHasAssoc` is correct advice),
and the fix author caught it with a compiler probe + a second codex review. Before recommending a
filter/guard that suppresses output on a "member kind X isn't reachable in context Y" assumption,
verify it against a built compiler — that is exactly the class of claim Slang's type system often
falsifies ([associated types are reachable through a value in type
position](../learnings/1790106628469-slang-associated-types-are-reachable-through-a-val.md)).

Round 3 of the same #13225 review found three more traps for a "suggest a missing constraint" diagnostic. (1) **A "base is a generic type parameter" check also catches the hidden `This` of interface default methods.** The parser builds each default method as an `InterfaceDefaultImplDecl` whose synthesized `thisTypeDecl` is a `GenericTypeParamDecl` named `This` (`slang-parser.cpp:6224-6232`), and `visitThisExpr` types `this` as `DeclRefType(thisTypeDecl)` (`slang-check-expr.cpp:9315-9318`), so `as<GenericTypeParamDecl>` passes and the note can suggest `where This : IBar` — a clause no one can write, because `maybeParseGenericConstraints` returns early when `genericParent` is null (`slang-parser.cpp:1969`). Exclude it with `defaultImplDecl->thisTypeDecl == decl`. (2) **For `v::m` on a value, `baseType` is not a `TypeType`.** `x::m` is always a `StaticMemberExpr` routed through `_lookupStaticMember`; with a value base, `handleLeafExpr` takes the `DeclRefType` branch and hands the value's *type* to `lookupMemberResultFailure`, so "a `TypeType` base means static access" misclassifies `v::m` as a value access — take the access kind from the expression too (`as<StaticMemberExpr>(expr)`). (3) **`DIAGNOSTIC_TEST:SIMPLE(diag=...)` does not check order**: each annotation matches the first unmatched diagnostic on its line (`tools/slang-test/diagnostic-annotation-util.cpp`), so two sorted `//CHECK:` note lines pass in either emit order. To pin ordering use a `//TEST:SIMPLE(filecheck=...)` file and declare the interfaces in reverse order so walk order differs from sorted order ([generic-param base checks catch the hidden This; v::m has a non-TypeType base; DIAGNOSTIC_TEST ignores note order](../learnings/1790871269416-slang-diagnostics-generic-param-base-checks-also-c.md)).

A companion provenance pitfall in the same constraint-suggestion work (#13140): to exclude
"builtin"/"library" decls, `isFromCoreModule(decl)` (`slang-lower-to-ir.cpp`) checks only
`FromCoreModuleModifier`, which is applied **solely** to the embedded core module (core.meta.slang /
hlsl / glsl, set in `slang-compile-request.cpp` when `m_isCoreModuleCode`). It does **not** cover the
separately-compiled standard-library modules under `source/standard-modules/` (`slang.numerics`,
`slang.functional`, `slang.neural`, `workgraph`, `differentiable`), which load from the
standard-module search path as ordinary imported `.slang` modules carrying **no**
`FromCoreModuleModifier`, so `isFromCoreModule` returns false and they leak into any "exclude builtin
decls" logic (surfacing only with `-experimental-feature`, since they are `[ExperimentalModule]`-gated).
There is **no** dedicated "is standard-library module" bit on `Module`/`ModuleDecl`, and
`[ExperimentalModule]` is a fragile proxy (means "experimental", not "standard library" — a user can
mark their own module experimental). The robust zero-infrastructure alternative is a same-module
identity check `getModuleDecl(someScope) == getModuleDecl(candidateDecl)` (precedent
`slang-check-expr.cpp:~1156`), which excludes core, ALL standard-library, and every other imported
module at once — but also excludes the user's own *imported* modules, narrowing "user-declared" to
"same-module" ([isFromCoreModule excludes only the embedded core module, not standard-library
modules](../learnings/1790111599486-isfromcoremodule-excludes-only-the-embedded-core-m.md)).

Function parameters are visible to sibling default arguments, in either order. The parser pushes
ONE scope, owned by the `FuncDecl`, for both the parameter list and the body
(slang-parser.cpp:2466/2489), and the only declaration-order filter in lookup,
`_isUncheckedLocalVar` (slang-lookup.cpp:174), requires `isLocalVar` → `VarDecl`, so a `ParamDecl`
is never filtered. `void g(int x = y, int y = x)` and `static int y; void f(int x = y, int y = -1)`
both check with no diagnostic, and the inner `y` binds to the sibling parameter, shadowing the
global. Any call that relies on such a default ICEs with E99997 "unimplemented: decl catch-all"
(slang-lower-to-ir.cpp:10385), because default arguments are lowered in the CALLER's context
(lower-to-ir:4614), where a `ParamDecl` has no lowering; even `int g(int x, int y = x); g(3)` ICEs.
A default that uses `this.m` or `m` on a non-static member reads whatever `this` the CALLER has,
because lowering runs the default expression in a copy of the caller's `IRGenContext`
(slang-lower-to-ir.cpp:4626-4644), so `thisVal` is the caller's. Consider
`struct S { int m; int f(int x = m) {...} int callOnOther(S o) { return o.f(); } }`: `o.f()` lowers to
`S_f(o, this.m)`, a silent miscompile with no diagnostic (1 instead of 2 on cpu, cuda and vk;
shader-slang/slang#14380). When the caller is a free function there is no `this`, and the same
default segfaults in the prelinking peephole (slang-ir-peephole.cpp:853), even with `-no-codegen`.
So when probing a crash-only lowering bug, also try a caller that has a value of the same kind: it
can turn the crash into wrong code [Slang default arguments that use `this` silently read the CALLER's `this` when the caller is a method](../learnings/1793951024729-slang-default-arguments-that-use-this-silently-rea.md). DeepWiki says parameters are not visible to
later defaults; that is false, so do not trust it for scope-order questions. Debugging tip for a
container without gdb: `LD_PRELOAD` a small SIGSEGV handler (`sigaltstack` +
`backtrace_symbols_fd`), then run `addr2line -f -C -i -e build/Debug/lib/libslang-compiler.so.0.<ver>
<offsets>` for a symbolized stack (verified at master e49310561, #13674 survey)
([function params are visible to sibling defaults; using such a default crashes in
lowering](../learnings/1792134928808-slang-function-params-are-visible-to-sibling-defau.md)).

## Language server, diagnostics infra, and module versioning

Attribute-list completion returns a `[__AttributeUsage]` struct twice — once Struct(22), once
Keyword(14) — because `findOrSynthesizeAttributeDeclFromUserDefinedAttributeStruct` synthesizes a
mirror `AttributeDecl` (stripping the "Attribute" suffix), so the scope holds two decls for one
logical attribute; `lookUpAttributeDecl` widens the mask to accept both, and `collectAttributes`
emits both arms with no dedup. Recommended fix: dedup by final label with a deterministic kind
tie-break. Tests use `//TEST:LANG_SERVER(filecheck=CHECK):` + `//COMPLETE:line,col`, CPU-only and
committable ([user-defined attribute completion duplicates (struct + synthesized mirror
AttributeDecl)](../learnings/1787700311108-user-defined-attribute-completion-duplicates-struc.md)).

Slang has NO clang-style FixItHint / structured code-replacement infrastructure: core diagnostics
(FIDDLE-generated from `slang-diagnostics.lua`) support only textual notes, the language server has
no `textDocument/codeAction` handler (`TextEdit` exists only for formatting/completion), and
`MachineReadableDiagnostics` is a TSV logging format, not fix-its. So every "fix-it" ask resolves to
either (a) a better diagnostic/note — shippable now via a new `err`/`warning`/`note` — or (b) a
separate cross-cutting auto-edit project; don't promise auto-edits. (Adjacent fact: the
language-version selector is `-std`/`#language slang <year>`, distinct from `-lang` dialect
selection) ([Slang has no structured fix-it / auto-edit diagnostic
infrastructure](../learnings/1787705444892-slang-has-no-structured-fix-it-auto-edit-diagnosti.md)).
Legacy HLSL loop-variable scoping (`UnscopedForStmt`) keys off the translation unit's source
language (`getSourceLanguage() == SourceLanguage::HLSL` in `ParseForStatement`), which a `.hlsl`
extension OR a `-lang hlsl` placed BEFORE the file sets. A `-lang` after the file is silently
ignored for it, which is how the earlier "extension only, not `-lang`" reading arose
([-lang hlsl applies only to later files](../learnings/1793398431165-slang-tests-lang-hlsl-applies-only-to-later-files-.md));
scoping detail is on [Slang Declaration-Order Scoping](../concepts/slang-language-declaration-order-scoping.md).

`CompilerOptionName::ExperimentalFeature` (slangc `-experimental-feature`) gates syntax, not only
imports. At master 6597ec920 it has three consumers: the `[ExperimentalModule]` import gate
(slang-session.cpp:1636-1646, E00104), user `__func_extension` (slang-check-decl.cpp:17274-17280,
W30131, the decl is dropped) and `__apply` (slang-check-expr.cpp:6276-6286, W30132, replaced by a
placeholder). Nothing in IR or codegen reads it. A slangd/editor setting that enables it (#13678)
therefore changes syntax handling for the whole workspace session, and triage or PR text should say
so. Separately, `IGlobalSession::parseCommandLineArguments` ignores the `SlangResult` of
`processCommandLineArguments` (slang-global-session.cpp:1156; #14103, see below), so a generic
`compilerOptions: string[]` LSP setting built on it would silently swallow bad arguments and needs
its own error reporting. Two tooling notes from the same session: the critique-gate hook records a codex round
only when the developer-instructions are the `/codex-critique` block verbatim and the prompt carries
`STAGE: OUTPUT_REVIEW` (an ad-hoc codex review records "stages: none"), and `gh api .../comments
--jq '.[-1] | ...'` on an empty list yields `null\tnull` rather than empty output, so guard on
`.comments == 0` ([ExperimentalFeature gates syntax too, not just [ExperimentalModule]
imports](../learnings/1792094430929-experimentalfeature-gates-syntax-too-not-just-expe.md)).

**Fixing the discarded parse result (#14103, PR #14111, open as of 2026-10-31).** On master
d34a5eb54 the discard is at `slang-global-session.cpp:1163`, so the call always returns SLANG_OK and
the diagnostics are lost. You can predict what a propagating fix will return without editing code:
the deprecated `globalSession->createCompileRequest(&req); req->processCommandLineArguments(argv,
argc); req->getDiagnosticOutput()` runs the same `parseOptions` path and returns the real result and
text. These flip to FAIL: `-target` with no value, `-bogus-option`, `-target bogus`, `-profile` with
no value, `-stage X` without `-entry`, and a non-adjacent duplicate `-target`. These stay OK: no
arguments, a positional `foo.slang` (not opened at parse time), `-o out.spv`, `-Xnvrtc`,
`-allow-glsl`, and the #8963 multi-target argv. `slangc -version` in the shared build reports a stale
configure-time string, so check the binary mtime and `git rev-parse` instead [predict post-fix
parse results through the deprecated
ICompileRequest](../learnings/1793392947549-predict-post-fix-parse-results-for-iglobalsession-.md).
A hand-picked argv table is not enough to claim "no change": the full suite broke in three places.
`tests/compute/mutating-methods.slang` passed the removed `-Xslang -serial-ir` (E00017); CPU tests
passed `-Xslang -floating-point-mode precise` with no `-target`, which the post-parse validator
reports as E00044 `target-flags-ignored-because-no-targets` (`slang-options.cpp:4640-4672`; E00042 is
the `-profile` twin); and the render-test DeviceCache key omitted the global session, so
`-load-core-module` leaked into a shared session. Grep `-Xslang` across `tests/`, de-duplicate the
arg sets, feed each to a harness over `ICompileRequest::processCommandLineArguments`, and add one
case per post-parse validator code (E33, E42-E45, E50, E60/E61/E70) [run every in-tree -Xslang argv
through a parse-result fix](../learnings/1793400452611-before-claiming-no-change-for-a-fix-that-stops-dis.md).
Gating E00042/E00044 for API callers depends on whether each option actually reaches an API target,
which differs per option; see the option-level section on
[Slang Compiler: Generics Memoization & Build Options](../concepts/slang-compiler-generics-and-build-options.md).

A serialized `.slang-module` carries TWO easily-conflated version axes. The container FORMAT version
(`IRModuleInfo::serializationVersion`, currently 1) governs payload encoding and IS checked on load
(`readSerializedModuleIR_` returns SLANG_FAIL on mismatch). The semantic module version
(`IRModule::m_version`) governs IR instruction-set *semantics*. The 2026-08 triage of #12758 (a
too-new module crashing with 0xC0000005) found it was never range-checked on load, which left the
stable-name `kIROp_Unrecognized` check as the only guard, and that one fires only when the newer
module actually uses a new op. That stopped being true with shader-slang/slang#12905
(`d501b42052`, 2026-09-17): `IRModule::isModuleVersionSupported(v)` (`k_min <= v <= k_max`) now runs
at load in `slang-serialize-ir.cpp:848`, `slang-session.cpp:1259/1396` and
`slang-global-session.cpp:667`, and rejects an out-of-range module. On master 5cb03fa5f7
(2026-10-06) k_min == k_max == 33, so bumping `k_max` for a new instruction means older compilers
reject the new modules. Re-read `slang-ir.h` before calling a bump cosmetic ([CORRECTION:
k_maxSupportedModuleVersion IS range-checked at module load since
#12905](../learnings/1791314340428-correction-slang-k-maxsupportedmoduleversion-is-ra.md)).

**IntelliSense for `[ExperimentalModule]` std modules works today through a gate-stripped source shim.** The experimental-module gate (`Linkage::_getImportableModuleOrDiagnose`, `slang-session.cpp` ~1636) reads the ModuleDecl's `[ExperimentalModule]` attribute, and user search paths are tried before the std-module fallback dir (~1951). So until slangd gets an ExperimentalFeature setting, `import slang.numerics` resolves in the editor if you copy the module *sources* from the matching tag into `<shim>/slang/{numerics,interfaces,*-conformances,wrappers}.slang` and `<shim>/slang/numerics/{__builtin,__builtin_differentiable,differentiable*}.slang` (mirroring the CMake staging in `numerics/CMakeLists.txt`; `__builtin-differentiable` is renamed), delete the `[ExperimentalModule]` line, and add `<shim>` to `slang.additionalSearchPaths`; verified with the v2026.19 slangd over an LSP stdio driver (no diagnostics, hover resolves, real errors still reported). The slangd version must match the sources: VS Code extension v2.0.10 bundles slangd 2026.8, which reports ~170 diagnostics on them, so point `slang.slangdLocation` at a matching release. The shim bypasses the gate for slangc too if it lands on a build `-I` path, so keep it outside the project and out of compiler search paths (codex must-fix; slang-vscode-extension#78) [editor-only workaround for [ExperimentalModule] std modules in slangd](../learnings/1792083766359-editor-only-workaround-for-experimentalmodule-std-.md).

**slangd `textDocument/formatting` still inserts a space after `//` in test directives (#8050) — but slang-test no longer cares.** Don't just read the auto-format code; run the real server: `pip install --break-system-packages --user clang-format` gives the binary without apt, `findClangFormatTool()` finds it via PATH, and a ~50-line Python LSP client over slangd stdio (initialize → didOpen → textDocument/formatting) returns the actual TextEdits. On master (2026-11-18) this proved the mangling persists (`newText: " "` after `//`) in BOTH style paths — `style=file` (repo `.clang-format`) and the `{BasedOnStyle: Microsoft}` fallback — because `extractFormattingExclusionRanges` only excludes `spirv_asm` blocks, never directives. But slang-test has accepted `// TEST:` since #8363 (b45706b3f; the parser skips extra slashes/spaces, slang-test-main.cpp:673), so the #8050 harm is fixed even though the formatter still mangles — check BOTH halves (formatter behavior AND test-parser tolerance) before calling an autoformatter-vs-test-directive issue resolved [verifying slangd textDocument/formatting end-to-end (LSP over stdio + pip clang-format)](../learnings/1795040225846-verifying-slangd-textdocument-formatting-end-to-en.md).

**Synthesized conversion callees alias the operand's source loc and hijack goto-def (#15033).** When the checker coerces `(T)expr` through a `__init` constructor, `_coerceImpl` sets `overloadContext.funcLoc = fromExpr->loc` (slang-check-conversion.cpp:2776) and the materialized cast expr also gets `loc = fromExpr->loc` (:3107). In the language server's `findASTNodesAt`, a `TypeCastExpr` (subclass of `InvokeExpr`, no dedicated visitor) dispatches to `visitInvokeExpr`, which visits `functionExpr` BEFORE the arguments — so a cursor over the operand matches the synthesized ctor callee first (its match length comes from `getTokenLength` at the operand position) and the real operand expr is never visited. The generated matrix reshape ctor also lacks `__implicit_conversion`, so the LS's ImplicitConversionModifier filters don't catch it — watch for this aliasing family in any "go-to-def returns a builtin `__init`" report. Fix belongs at the producer: don't borrow the operand's loc for synthesized nodes; the codebase already clears breadcrumb locs in LS mode for exactly this reason (slang-check-expr.cpp:1163-1171). Probing slangd with a raw JSON-RPC client has three pitfalls: LSP positions are zero-based UTF-16 (a 1-based `cat -n` line minus 1; an off-by-one lands on `}` and every query returns null); slangd issues server→client requests (`workspace/configuration`, `client/registerCapability`) that the client MUST answer or compilation-dependent queries stall silently; and rebuild slangd from HEAD first — the base-clone binary goes stale silently. A no-cast control expression (same code minus the suspicious construct) is the fastest proof of the mechanism ([synthesized cast callee aliases operand loc — goto-def hijack](../learnings/1797034525565-slang-ls-synthesized-cast-callee-aliases-operand-l.md), [synth callee loc aliasing hijacks LSP lookup](../learnings/1797034621919-slang-synth-callee-loc-aliasing-hijacks-lsp-lookup.md)).

**The diagnostics path pipeline has NO fixed-size buffer — "256-char path truncation" reports are not in-tree (#14612).** `PathInfo::foundPath` → `DiagnosticSink` is heap-String/StringBuilder end-to-end (verified by repo-wide grep AND a 332-char include path printing in full on Linux); the "256" constant doesn't exist in-tree, and `_wfullpath(nullptr,w,0)` in Path::getCanonical (slang-io.cpp:684) allocates per MS docs and returns NULL rather than truncating. Real fixed MAX_PATH buffers live OFF the source-path chain: PlatformUtil::getInstancePath truncates silently at 259 (slang-platform.cpp:137), GetTempFileNameW (slang-io.cpp:108), VS-util env buffers, shared-library `wchar_t[1024]`. Two non-obvious path behaviors: `Path::simplify` (slang-io.cpp:517-543) collapses `x/..` but deliberately KEEPS leading `..` (condition `i > 0`), so all-`..`-prefixed include paths are already minimal — don't "fix" them; and included-file foundPath IS simplified, but only at slang-preprocessor.cpp:3681, AFTER existence/unique-identity checks run on the unsimplified combined path — on Windows (wide APIs, no `\\?\` support) those checks *fail* (not truncate) past ~260 effective chars. Before "fixing" a Windows-only display truncation, capture slangc.exe output redirect-to-file to rule out console/IDE-side truncation [no fixed-size path buffer in Slang diagnostics pipeline (#14612)](../learnings/1795040232539-no-fixed-size-path-buffer-in-slang-diagnostics-pip.md), [path pipeline: no 256 truncation in-tree; leading `..` never collapses; existence checks run pre-simplify](../learnings/1795040654540-slang-path-pipeline-no-256-truncation-in-tree-lead.md).

**Source learnings (22):**
- [Slang LS: synthesized cast callee aliases operand loc — goto-def hijack mechanism + slangd LSP probe harness pitfalls](../learnings/1797034525565-slang-ls-synthesized-cast-callee-aliases-operand-l.md) — funcLoc = operand loc; visitInvokeExpr visits callee before args; fix at producer (clear locs in LS mode)
- [slang-synth-callee-loc-aliasing-hijacks-LSP-lookup](../learnings/1797034621919-slang-synth-callee-loc-aliasing-hijacks-lsp-lookup.md) — matrix reshape ctor lacks __implicit_conversion so filters miss it; raw-LSP probe: zero-based UTF-16, answer server→client requests, rebuild slangd, no-cast control
- [Slang: function params are visible to sibling defaults; using such a default crashes in lowering (DeepWiki says otherwise — wrong)](../learnings/1792134928808-slang-function-params-are-visible-to-sibling-defau.md) — one FuncDecl scope; E99997 decl catch-all in caller-context lowering; LD_PRELOAD SIGSEGV + addr2line
- [ExperimentalFeature gates syntax too, not just [ExperimentalModule] imports — matters for slangd settings](../learnings/1792094430929-experimentalfeature-gates-syntax-too-not-just-expe.md) — three consumers; `parseCommandLineArguments` swallows errors; critique-gate recording rule
- [Slang: fallible `as` cast already yields Optional<T>](../learnings/1787675835939-slang-fallible-as-cast-already-yields-optional-t-v.md) — if(let)/guard let support as-operands for free; negative control proves the wrapper.
- [User-defined attribute completion duplicates (struct + synthesized mirror AttributeDecl)](../learnings/1787700311108-user-defined-attribute-completion-duplicates-struc.md) — dedup by final label in collectAttributes with a deterministic kind tie-break.
- [Slang has no structured fix-it / auto-edit diagnostic infrastructure](../learnings/1787705444892-slang-has-no-structured-fix-it-auto-edit-diagnosti.md) — every fix-it ask is either a better diagnostic/note or a new cross-cutting project.
- [Slang member operators unreachable by infix lookup — declaration-site diagnostic is the fix](../learnings/1787705815951-slang-member-operators-unreachable-by-infix-lookup.md) — a OP b is pure scope lookup; exclude operator()/__subscript; broaden isPrefixOperatorName.
- [Slang infix operator lookup ignores member/extension-declared operators](../learnings/1787706116993-slang-infix-operator-lookup-ignores-member-extensi.md) — only free functions resolve; PR #11879 (make user's operator win) was closed unmerged.
- [Slang hiddenFromLookup only affects local vars (member lookup ignores it)](../learnings/1787706486418-slang-hiddenfromlookup-only-affects-local-vars-mem.md) — &&-gated on isLocalVar; read the honoring site, not just the field.
- [CORRECTION: k_maxSupportedModuleVersion IS range-checked at module load since #12905](../learnings/1791314340428-correction-slang-k-maxsupportedmoduleversion-is-ra.md) — isModuleVersionSupported runs on every load path; supersedes the "semantic m_version is not range-checked" finding.
- [associated types are reachable through a value in type position (t.assocThing)](../learnings/1790106628469-slang-associated-types-are-reachable-through-a-val.md) — the isEffectivelyStatic lookup branch rewrites value access to a TypeType; verify "member kind X unreachable in context Y" claims against a built compiler.
- [isFromCoreModule excludes only the embedded core module, not the source/standard-modules/ std-lib modules](../learnings/1790111599486-isfromcoremodule-excludes-only-the-embedded-core-m.md) — no std-lib provenance bit; same-module getModuleDecl identity check is the robust alternative but narrows to same-module.
- [Slang diagnostics: generic-param base checks also catch the hidden This; v::m has a non-TypeType base; DIAGNOSTIC_TEST ignores note order](../learnings/1790871269416-slang-diagnostics-generic-param-base-checks-also-c.md) — #13225 round 3: exclude `thisTypeDecl`; classify static access from `StaticMemberExpr`; use `filecheck=` to pin note order.
- [Editor-only workaround for [ExperimentalModule] std modules in slangd: gate-stripped source shim on additionalSearchPaths](../learnings/1792083766359-editor-only-workaround-for-experimentalmodule-std-.md) — match slangd version; keep the shim off compiler `-I` paths (vscode-ext#78)
- [Predict post-fix parse results for IGlobalSession::parseCommandLineArguments without editing code](../learnings/1793392947549-predict-post-fix-parse-results-for-iglobalsession-.md) — #14103; deprecated ICompileRequest runs the same parseOptions; which argv flip to FAIL; stale `slangc -version`
- [Before claiming "no change" for a fix that stops discarding a parse result, run every in-tree -Xslang argv through it](../learnings/1793400452611-before-claiming-no-change-for-a-fix-that-stops-dis.md) — 3 suite breaks on PR #14111 (removed `-serial-ir`, E00044 with no target, render-test DeviceCache key); one case per validator code
- [Slang tests: -lang hlsl applies only to later files; tests/**/*.hlsl is gitignored](../learnings/1793398431165-slang-tests-lang-hlsl-applies-only-to-later-files-.md) — corrects the "`UnscopedForStmt` keys off the extension, not `-lang`" reading: a `-lang hlsl` before the file selects HLSL
- [a `this`-using default lowers in the caller's context: wrong code from a method caller (#14380), segfault from a free function](../learnings/1793951024729-slang-default-arguments-that-use-this-silently-rea.md)
- [Verifying slangd textDocument/formatting end-to-end: formatter still mangles `//TEST:`, slang-test tolerates it since #8363](../learnings/1795040225846-verifying-slangd-textdocument-formatting-end-to-en.md) — LSP-over-stdio client; exclusion ranges cover spirv_asm only; check both halves
- [No fixed-size path buffer in the diagnostics pipeline (#14612)](../learnings/1795040232539-no-fixed-size-path-buffer-in-slang-diagnostics-pip.md) — heap-String end-to-end; real MAX_PATH buffers live off the source-path chain; rule out console-side truncation first
- [Path pipeline: no 256 truncation in-tree; leading `..` never collapses; existence checks run pre-simplify](../learnings/1795040654540-slang-path-pipeline-no-256-truncation-in-tree-lead.md) — Windows wide-API checks fail (not truncate) past ~260 chars
