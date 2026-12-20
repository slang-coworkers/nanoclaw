---
title: "Slang compiler internals: parser/checker, IR/serialization, emit, and diagnostics infrastructure"
type: concept
group: misc
tags: [slang, parser, checker, ir, serialization, emit, diagnostics, lowering, bindless, core-module, version-bump]
source_count: 23
---

## TL;DR

Grounded facts and fix patterns across the Slang compiler pipeline, from
triage/review sessions on real issues:

- **Parser/checker.** `static property` is ~3 frontend edits (backend near-free);
  `foo->Bar<T>()` E30101 is a non-idempotent member-expr double-check, not a parse
  bug; operator-named decls (`operator+`) are already referenceable as expressions
  except the `::`-qualified spelling. When synthesizing a closure/struct field,
  never borrow a type's name — `"This"` collides with reserved-name member lookup.
- **IR / legalization.** `-validate-ir-detailed` SIGABRT is the *post-pass module*
  validator (`E40007`), which `disableIRValidationScope()` cannot suppress —
  fix the producer's insert ordering. AnyValue bulk-copy empty-member eligibility
  must mirror empty-type-legalization preservation (ABI-significant decorations).
  An IR-link conflict skip that depends on which candidate was selected is
  order-dependent; make it two-sided. When a deliberate pass reordering breaks a
  repair pass, re-run the repair pass late rather than reorder back; and a plain
  global `ConstantBuffer<Params>` forwards and eliminates the parameter, so a
  by-value-copy regression test needs a non-forwardable shape (#14872).
- **Serialization / versioning.** Two independent version constants:
  `kSupportedSerializationVersion` (container/AST format, enforced with `!=`) vs
  `IRModule::k_min/maxSupportedModuleVersion` (IR instruction-set, range-checked at
  load since #12905 — a `k_max` bump makes older compilers reject the new modules).
  Inserting an AST node type is backward-incompatible (positional tags) and needs a
  `kSupportedSerializationVersion` bump.
  Linked IR is serialized too (host-VM `emitHostVMCode`), so a decoration that "only
  exists in linked IR" still needs the `k_max` bump.
- **Emit / bindless.** `DescriptorHandle<T>` lowers to `uint2` (two independent
  heap indices, not a 64-bit split); `.Handle` is a member type alias. CUDA `inout`
  subobject passes a field pointer directly with no copy temp; a copy-out workaround
  must get abort-safety from design, not a post-call write-back.
- **Diagnostics infra.** Severity is bound per-definition (can't downgrade a rich
  diagnostic to a note per-call — add a `standalone_note`); a loc-less diagnostic
  usually means a producer built an Expr without propagating `->loc`; diagnostics are
  now Lua-driven (`slang-diagnostics.lua`), pick a FREE code.
- **C++ review lens.** A `T{}` (value-init) test does NOT regress a new default
  member initializer — value-init zero-inits regardless. In an rvalue constructor, an
  initializer after `_Move(x)` must read the moved-to member, not `x`
  (`ImmutableHashedString(String&&)` hashed the empty string until PR #14092).
- **Core-module edits.** A `*.meta.slang` edit made during a build, or without a
  touch, can leave the OLD source embedded with fresh-looking mtimes; touch, rebuild,
  and grep the generated `.meta.slang.h` for the new text.
- **Stale cites after the tree reorg.** Pre-2026-12 file:line cites may name a path
  prefix that no longer exists (`slang-check-overload.cpp` → `semantic-checking/`,
  `slang-ir-metadata.cpp` → `ir-passes/`, emit files → `emission/`); glob for the
  current path and re-open the lines before re-citing in a maintainer-facing comment.

## Parser / checker

**Refresh pre-reorg file:line cites before re-citing them.** The source-tree reorg moved check/emit/metadata sources out of the flat `source/slang/` layout: old triage memos cite pre-reorg paths like `source/slang/slang-check-overload.cpp` and `source/slang/slang-ir-metadata.cpp`, but the files now live under `source/slang/semantic-checking/`, `source/slang/ir-passes/`, and `source/slang/emission/`. A stale cite isn't just line drift — the path prefix itself no longer exists. Before re-citing any pre-2026-12 file:line in a maintainer-facing comment, glob for the current path (e.g. `source/**/slang-ir-metadata.cpp`) and re-open the lines; also verify with `grep -n` on the exact file, because the Grep tool silently searches the parent directory when given a moved file path (hit while replying on #14348, 2026-12-17) ([Slang source tree reorg moved check/emit/metadata files — refresh old file:line cites](../learnings/1797532840693-slang-source-tree-reorg-moved-check-emit-metadata-.md)).

**Static property is a small frontend feature.** `static property` already parses
(modifiers attach generically); the sole hard blocker is one line in
`isModifierAllowedOnDecl` (add `as<PropertyDecl>(decl)`), plus a this-elision gap
(`isEffectivelyStatic` has no PropertyDecl case) and a requirement-matching gap
(`doesPropertyMatchRequirement` doesn't compare static-ness). Backend is verified
near-free: PropertyDecl lowers to nothing and accessors lower as ordinary funcs. The
reusable pattern for any "allow modifier X on decl-kind Y" feature: check
`isModifierAllowedOnDecl` for the allow-list first, then trace whether X's semantics
are decided per the right decl
([static property feasibility — 3 frontend edits, backend is free](../learnings/1788393506410-slang-static-property-feasibility-the-work-is-3-fr.md)).

**`foo->Bar<T>()` E30101 is a double-check corruption.** `->` builds a
`DerefMemberExpr`; `visitMemberExpr` MUTATES the node in place (rewrites the pointer
base to its dereferenced form) and returns a *fresh* node, but `CheckTerm`'s
`checked` guard marks the returned node, never the input — so the member node stays
`checked==false` with its base already dereferenced. The generic branch wraps that
raw mutated node and re-checks it → a second `visitMemberExpr` on a now-non-pointer
base fires spurious E30101. The community fix wraps the already-checked base
(short-circuits the re-check) but sidesteps the latent hazard; true root-cause is to
make member-expr checking idempotent. Triage lesson: when a construct fails only in
ONE combination (arrow+generic) while neighbors pass, suspect a
re-entrancy/double-check interaction, not surface syntax
([foo->Bar<T>() 30101 is a non-idempotent member-expr double-check](../learnings/1788394233351-slang-foo-gt-bar-lt-t-gt-30101-is-a-non-idempotent.md)).

**Operator-named decls are ~90% already referenceable.** `ParseDeclName` is already
reused at both expression name-read sites, `operator` is a contextual keyword, and
operator decls carry the operator-symbol Name itself (`"+"`, not `"operator+"`), so
a synthesized VarExpr/MemberExpr resolves through ordinary lookup with no new
machinery. The one genuine gap is the `::`-qualified spelling
(`Type::operator+`), which reads names via `ParseStaticMemberName` and doesn't route
through `ParseDeclName`. General lesson: for "let X be spelled as an expression,"
check whether the expression-position name reader already shares the
declaration-position reader — the feature may fall out for free
([operator-named decls are already referenceable via ParseDeclName reuse](../learnings/1788910043597-operator-named-decls-are-already-referenceable-as-.md)).

**Pushing a fresh parser scope around every `if`/`while`/`do`-`while` condition (statement-owned
unconditional scopes) BREAKS the core module build.** Deferred-body parsing
(`UnparsedStmt::currentScope` capture + `parseUnparsedStmt` re-parse) ends up with contaminated
scope chains: lookups in `hlsl.meta.slang` bodies (e.g. `VECTOR_MAP_UNARY` at :8088) resolve
against a *sibling function's* scope objects and names become undefined identifiers. Repro:
`slang-bootstrap -compile-core-module`; disabling only the if-condition push made the build green
(while/do-while pushes alone did not reproduce it). The debug technique that nailed it in three
probes: toggle one push site off and rebuild slang-bootstrap (~4 min), minimize by editing
`hlsl.meta.slang` locally + `cmake -E touch` + relink, and a temporary `fprintf` in the
undefined-identifier diagnose path dumping the expr's scope chain (names + astNodeType of each
containerDecl) — a chain rooting at a different function was the smoking gun (remove the probe
afterward) ([operation doc comments are one line of responsibility; extra parser scopes break
deferred-body capture](../learnings/1795123743418-operation-doc-comments-are-one-line-of-responsibil.md)).

**Never copy a type's name onto a synthesized field.** A lambda capturing `this`
inside an interface default method failed with E30019/E30011/E30022 because
`LambdaCaptureVisitor::maybeCaptureDecl` named the closure field after the capture's
source decl — for a `this`-capture that is the `This` `GenericTypeParamDecl`
*literally named "This"* — and member-wise `$init` re-resolves `this.This` by name,
where the reserved-name special case hijacks it to the closure struct type. Fix:
give a captured `this` a `$this` synthesized field name (local-var captures keep
their name). General lesson: member-wise `$init` synthesis re-resolves `this.<field>`
by name, so give synthesized receiver/capture slots a `$`-prefixed name
([synthesized closure/struct fields must not borrow a type's name](../learnings/1788793839980-synthesized-closure-struct-fields-must-not-borrow-.md)).
Local-variable capture fields also keep the captured decl's location, and only the
`LambdaDecl` carries `SynthesizedModifier`, so a new per-member check sees them as user
members; see [[wiki/concepts/slang-language-synthesized-declarations-and-double-visits.md]].

## IR, legalization, and validation

**`-validate-ir-detailed` SIGABRT is the post-pass module validator.** Slang has two
independent IR-validation mechanisms: at-insert (`validateIRInstOperands`, gated by
the thread-local `_enableIRValidationAtInsert`, just asserts) and post-pass module
(`validateIRModule(module, sink)`, emits the `E40007` diagnostic). The `E40007` code
is the tell — only the module path emits a code. `disableIRValidationScope()` flips
only the at-insert flag and has ZERO effect on an `E40007`; fix the producer's insert
ordering instead. Concrete case: a `DiffPair_*` struct inserted *before* a
block-local field-type operand (def-after-use in the same block) — emit-benign but
caught by detailed validation; anchor the struct after the later-defined type
([-validate-ir-detailed SIGABRT is the post-pass module validator](../learnings/1788584458760-slang-validate-ir-detailed-sigabrt-is-the-post-pas.md)).

**AnyValue bulk-copy empty-member eligibility must mirror legalization
preservation.** A zero-word-scalar-leaf member is only "free" (safe to skip in the
whole-object bulk-copy fast path) if empty-type legalization actually drops it.
Legalization *preserves* an empty type carrying an ABI/layout-significant decoration
(`Public`/`ExternCpp`/`DllImport`/`Layout`/`BinaryInterfaceType`/…) or a
target-intrinsic/work-graph-record type — a preserved empty gets a ≥1-byte footprint
and shifts subsequent fields, so a whole-object `bit_cast` moves the wrong bytes.
Thread an `enclosingPreserved` flag down (a preserved struct keeps its undecorated
empties), and extract the decoration set into a shared predicate consumed by both
`isSimpleType` and marshalling eligibility so the two can't drift
([AnyValue bulk-copy: empty-member eligibility must mirror empty-type-legalization preservation](../learnings/1788423298396-anyvalue-bulk-copy-empty-member-eligibility-must-m.md)).

**IR-link E45002 conflict skip must be two-sided; a generic witness's concrete type
is an `IRSpecialize`.** PR #13471 (the #13319 conflicting-exports diagnostic; the
silent order-dependent selection it reports is on
[[wiki/concepts/slang-compiler-serialization-and-enums.md]]) skips a witness-table
conflict when the *selected* witness's concrete type is an exported definition, on
the grounds that it is already "reported through its type". A one-sided skip is
order-dependent: if `tdef` exports `struct T` plus `extension T : IValue` and `tb`
also exports `extension T : IValue`, then `tdef tb` links silently, `tb tdef` warns,
and the two orders emit different code. The skip is valid only when the best AND the
candidate are both reported through their type. Second, a generic
`export struct Box<T> : I` is reported twice (`Box` and `Box : I`) because
`getConcreteType()` is an `IRSpecialize` and `[export]`/`[hlslExport]` sit on the
outer `IRGeneric`, while `getResolvedInstForDecorations` reaches the undecorated
inner struct; unwrap `IRSpecialize` → `getBase()`. With both fixes a prototype passed
the PR test 28/28 and 595/595 across modules, serialization, bugs and library. The
`reportedExportConflicts` dedupe set exists for repeated generic-witness
specializations (the BUILTIN sub-test fails without it), not multiple entry points,
which the clone cache already handles; a multi-target link prints once per target
([IR-link E45002 witness-skip must be two-sided; generic witness concrete type is IRSpecialize](../learnings/1791336896506-ir-link-e45002-witness-skip-must-be-two-sided-gene.md)).

**Pass-order regression fix shape: re-run the repair pass late, don't reorder (#14872).** When pass A exists to repair shapes pass B creates (`undoParameterCopy` eliminates the `[TempCallArgImmutableVar]` temps that `lowerBufferElementTypeToStorageType` materializes) and a deliberate reordering (#13715) moved B after A's run point, the cheapest correct fix is re-running A after the new creation point — NOT moving the passes back against an ordering that is deliberate for other reasons (the `slang-emit.cpp:2760-2766` comment documents why). Check for an existing "repair" pass before extending pattern recognition in the consumer. Repro-shape trap from the same issue: a plain global `ConstantBuffer<Params> gParams;` does NOT reproduce by-value copy regressions — the compiler forwards the global into the callee and eliminates the parameter entirely — so a regression test needs a non-forwardable shape (reinterpret-cast/bufferAt runtime-address pattern, member-method `this`, or similar); verified empirically, the control compiled with the param gone and the repro with the copy ([pass-order fix shape + ConstantBuffer repro trap](../learnings/1796433030933-pass-order-regression-fix-shape-constantbuffer-rep.md); the same learning also notes a fresh `[Triage handoff]` delegation needs `in_reply_to`, covered on the probe-discipline page).

## Serialization and version bumping (two distinct constants)

There are **two** version numbers, and they are easy to conflate:

1. **`IRModule::k_min/maxSupportedModuleVersion`** (slang-ir.h) is the IR
   instruction-set version, and it **is range-checked at load** since
   shader-slang/slang#12905 (`d501b42052`, 2026-09-17, "Enforce serialized module
   version compatibility"). `IRModule::isModuleVersionSupported(v)`
   (`k_min <= v <= k_max`) runs in `slang-serialize-ir.cpp:848`,
   `slang-session.cpp:1259/1396` and `slang-global-session.cpp:667`, and an
   out-of-range module is rejected. On master 5cb03fa5f7 (2026-10-06) k_min == k_max
   == 33. So a `k_max` bump is no longer cosmetic: older compilers reject modules
   written by the newer one. Increment it when you add an instruction, as
   `docs/design/backwards-compat-for-ir-modules.md` says, and touch `k_min` only when
   removing an op or breaking semantics. The earlier "never numerically compared,
   bump is optional for emit-only ops" finding described pre-#12905 code and is
   superseded; re-read `slang-ir.h` before arguing a bump is cosmetic
   ([CORRECTION: k_maxSupportedModuleVersion IS range-checked at load since #12905](../learnings/1791314340428-correction-slang-k-maxsupportedmoduleversion-is-ra.md)).

   "This decoration only exists in linked IR, which is never serialized" is not a
   reason to skip the bump. `emitHostVMCode` (slang-emit.cpp ~3801) calls
   `newModule->setIRModule(linkedIR.module)` and then `newModule->serialize(...)`, so
   linked IR reaches serialized bytecode on the host-VM (slang-vm) path. Precedent:
   stable id 908 (#13116, c538debef) bumped the version 34→35. A related #13564 trap:
   a `DIAGNOSTIC_TEST` lane with `-target ptx` that expects a backend diagnostic
   (anything from `linkAndOptimizeIR`) silently needs NVRTC, because code-gen loads
   the downstream compiler (slang-code-gen.cpp:405) before emitting source and
   slang-test records no backend requirement for `DIAGNOSTIC_TEST`
   (slang-test-main.cpp:6016), so it fails with E52002 on a runner without NVRTC. Use
   an NVRTC-gated `//TEST:SIMPLE` filecheck lane for ptx instead. Ops note: the skills
   dir is read-only, so set `REVIEW_RUN_DIR` / `CLARITY_RUN_DIR` to a path under
   `/workspace/agent/runs` (which also survives restarts)
   ([linked IR IS serialized (slang-vm), so new IR decorations still need a module-version bump](../learnings/1792068239009-slang-linked-ir-is-serialized-slang-vm-so-new-ir-d.md)).

2. **`IRModuleInfo::kSupportedSerializationVersion`** (slang-serialize-ir.cpp) stamps
   the container and IS enforced with `!=` (rejects older AND newer). Inserting a new
   **AST node type** mid-hierarchy is backward-incompatible because AST nodes
   serialize by their *positional* `ASTNodeType` tag (no stable-name indirection), so
   a new node shifts every later tag. Bump `kSupportedSerializationVersion` (NOT the
   IR-inst version). CRITICAL placement: both load paths call `readSerializedModuleAST`
   BEFORE `readSerializedModuleIR`, and AST decode is eager — so the pre-existing
   IR-side `!=` gate fires too late (AST already mis-decoded/crashed). Add an EARLY
   version gate reading only the version field before `readSerializedModuleAST`, on
   both paths
   ([serialized-module version bump: AST tags are positional and decode BEFORE IR](../learnings/1788677665628-slang-serialized-module-version-bump-ast-tags-are-.md)).

## Emit, bindless, and downstream shape

**`DescriptorHandle<T>` uint2 semantics.** `.Handle` is a member *type alias*
(`typealias Handle = DescriptorHandle<This>`), not a function, defined only on
`IOpaqueDescriptor` types. The `uint2` is TWO independent heap indices (common
misread: it is NOT a 64-bit low/high split) — for a plain resource `.x` = resource
heap index, `.y` = unused; for a combined texture-sampler `.x`/`.y` index the
resource/sampler heaps separately. `DescriptorHandle<T>` implicitly converts to `T`;
lowers to `uint2` at emit in `slang-emit-c-like.cpp:443-459`
([DescriptorHandle<T> uint2 semantics + .Handle typealias](../learnings/1788846740887-descriptorhandle-t-uint2-semantics-handle-typealia.md)).

**CUDA inout subobject.** `inout SG` lowers to `SG *`, and a field of an l-value
struct is passed DIRECTLY as `&(&path)->sg` with no copy temp; the dispatcher switch
forwards the pointer verbatim (standard valid C++/CUDA). When a "wrong-code" issue
root-causes to a downstream compiler (NVRTC/NVCC optimizer), the fixer deliverable is
a *characterization FileCheck test* pinning the valid emit shape, not a code fix.
Critical: a plain post-call write-back is NOT abort-safe (`undoParameterCopy` removes
such copies because an OptiX abort intrinsic can skip the copy-back) — a copy-out
workaround must get abort-safety from the DESIGN, and `SIMPLE -target cuda` verifies
emitted SOURCE shape only, not NVRTC acceptance
([CUDA inout-subobject verify: characterization test + abort-safety inversion](../learnings/1788638566109-cuda-inout-subobject-verify-characterization-test-.md)).

## Diagnostics infrastructure

**Severity is bound per-definition.** Rich (Lua-defined) diagnostics take severity
from the baked `getInfo()->severity`; the positional `diagnose(pos, DiagnosticInfo
copy, …)` overload routes through the non-rich formatter that doesn't understand
`~name:Type` placeholders, so per-call severity override does not work for rich
diagnostics. To show an error-severity reason as a *note*, add a `standalone_note(…)`
companion (an accepted pattern; `err(…)`=error, `note`/`standalone_note`=note). Also:
overload-candidate dedup identity must use full `DeclRef` (not `Decl*` or the
rendered signature, which collapse distinct specializations/constraints)
([diagnostic severity is per-definition; diag=CHECK is exhaustive substring matching](../learnings/1788902941686-slang-diagnostic-severity-is-per-definition-diag-c.md)).

**A loc-less diagnostic ⇒ a producer omitted `->loc`.** E30019 was emitted with NO
source location for a `ConstantBuffer<A>`/`<B>` mismatch (but not plain-struct or
StructuredBuffer) because `_coerce`'s ParameterGroupType branch synthesizes a
`DerefExpr` that sets base/type/checked but never `->loc`; the span loc comes from
`expr->loc`, so an invalid loc suppresses the whole caret block + the expected/got
label. Fix (1 line, producer-side): `derefExpr->loc = fromExpr->loc;`. General rule:
fix the producer that built the Expr without the loc, not the renderer
([E30019 loc-less: synthesized DerefExpr omits ->loc](../learnings/1788560155779-e30019-loc-less-synthesized-derefexpr-in-coerce-pa.md)).

**CLI once-per-invocation diagnostic hook.** To warn exactly once when `slangc`
produces a `.slang-module`/`.slang-lib` (and not on other targets or the core-module
bootstrap), hook `EndToEndCompileRequest::maybeCreateContainer()` (guarded on
`m_emitIr && m_containerFormat == SlangModule`); it already emits a locationless
diagnostic there. Do NOT hook the deeper `SerialContainerUtil::write(Module*)` — it
also fires on the host API and bootstrap, hitting the wrong audience. Diagnostics are
Lua-driven; pick a FREE code, not max+1
([Slang CLI: once-per-invocation hook to diagnose slang-module production](../learnings/1788897649053-slang-cli-once-per-invocation-hook-to-diagnose-sla.md)).

## Build and C++ review lenses

**Core-module stale cache: delete embed headers, not just touch.** After editing
`*.meta.slang`, the documented `cmake -E touch` + `generate_core_module_headers`
dance is NOT always sufficient — a build can reuse a STALE core-module cache and
report "261/261 pass" while masking a build-breaking `E30853`. To guarantee a clean
regen, `rm -f` the embed headers
(`build/source/slang-core-module/core-module-meta/{hlsl,core}.meta.slang.h`), the
generated blob, AND `slang-bootstrap`, then touch and rebuild; confirm the
`*.slang.h` mtime is newer than your edit. (A witness redefining a *defaulted*
interface requirement needs `override` or E30853 fires, surfaced only on a clean
regen)
([core-module stale-cache: delete embed headers, not just touch](../learnings/1788386919811-slang-core-module-stale-cache-delete-embed-headers.md)).

**An edit made while a build runs is missed the same silent way.** The meta source
is copied into `core-module-meta/<name>.meta.slang.h` early in the build, and the
bootstrap compile that writes `slang-core-module-generated.h` minutes later reads
that header, not the live file. On slang#13983 the header was generated 11 s before
the edit and `slang-core-module-generated.h` 90 s after it, so "core module newer
than my edit" held while `slangc` still emitted the old `SAbs`. If you edit
`source/slang/*.meta.slang` during any build, assume the old source was embedded:
`cmake -E touch` it, rebuild, and grep
`build/source/slang-core-module/core-module-meta/hlsl.meta.slang.h` for the new text
(an unchanged `grep -c` count is the tell). The accident also gives a free
same-commit pre-fix build; a deliberate revert drill for a meta-only fix is
`git show HEAD~1:<file> > <file>; cmake -E touch <file>; cmake --build --preset debug`
(~3 min incremental), capture, then `git checkout HEAD -- <file>`, touch, rebuild
([editing a .meta.slang during a build embeds the OLD core module](../learnings/1793215460858-editing-a-meta-slang-file-while-a-slang-build-runs.md)).

**Value-init vs default-init review lens.** When a C++ change adds a default member
initializer (`T* m_x{nullptr};`) to fix an uninitialized-member UB, check how the
regression test constructs the object: `Foo obj{};` is value-init and zero-inits a
defaulted ctor's members *regardless of* the new initializer, so it passes with or
without the fix — it does NOT regress the member-initializer change. `Foo obj;` is
default-init, the path the initializer actually fixes (but hard to test
deterministically since reading uninitialized memory is UB). Flag the mismatch as a
documentation nit
([value-init vs default-init: a T{} test does not regress a new default-member-initializer](../learnings/1788491306659-value-init-vs-default-init-a-t-test-does-not-regre.md)).

**Use-after-move in a member-initializer list.** On master 1f0b33b86,
`ImmutableHashedString(String&& str) : slice(_Move(str)), hashCode(str.getHashCode())`
(`source/core/slang-string.h:864-866`) hashes `str` after it was moved into `slice`, so
every key built from a temporary `String` gets the empty string's hash and never matches
a key built from the same characters another way. The symptom is silent:
`irModule->findSymbolByMangledName(someFuncReturningString())` returns an empty list,
while the same call with a named `String` local succeeds. All earlier callers passed
lvalues or slices, so nothing was visibly broken. PR #14092 hashes `slice` instead and
adds `slang-unit-test-tool/immutableHashedStringFromTemporary`; on an older build, bind
the name to a named `String` before the lookup. Review lens: in an rvalue constructor,
every initializer after a `_Move(x)` must read the moved-to member, not `x`
([ImmutableHashedString(String&&) hashed the moved-from string](../learnings/1793366191596-slang-immutablehashedstring-string-hashed-the-move.md)).

**An OPERATION doc comment states its responsibility in one line, full stop** (tangent-vector,
PR #14627): "Parse a condition clause." — never the per-case walkthrough of how subclasses are
handled, never implementation mechanics, never a rationale essay (the test: the comment on
`Val* evalExpr(Expr*)` would be "evaluate an expression and return the resulting value", NOT "if
the expression is a variable reference then…"). Rationale prose in a doc comment is a signal the
abstraction is wrong; invariants and non-obvious *why* still belong as SHORT inline notes at the
load-bearing line, and type-level doc comments may still describe the type + client usage — but
operation docs = one line of responsibility
([operation doc comments are one line of responsibility; extra parser scopes break
deferred-body capture](../learnings/1795123743418-operation-doc-comments-are-one-line-of-responsibil.md)).

**FIDDLE visitor catch-alls are removable dead code — lazy instantiation makes an unhandled new
case a compile error.** The per-hierarchy visitor templates emit
`visit$T($T*) { ((Derived*)this)->visit$(directSuperClass)(obj); }` for each subclass as ordinary
template member functions, instantiated ONLY when a subclass case is actually left unhandled by
the CRTP Derived — so when every walker overrides the concrete cases, a root `visitX` catch-all
exists for no reason and can simply be deleted; and with no catch-all, a future subclass (a
`LetConditionClause`, a `guard` clause) fails to COMPILE every walker that doesn't handle it — a
build failure is the loud, maintenance-enforcing outcome an `SLANG_UNEXPECTED` only approximates
at runtime. Corollary: a plain (non-visitor) function like `getPredicateExpr(ConditionClause*)`
has no generated dispatch, so IT keeps the `SLANG_UNEXPECTED` fallthrough. Same-round design
lesson: a helper's cross-call state that callers had to restore (a debug-lexical-scope
previousScope/conditionScope pair) was a smell — once the scope's source moved to the declaration's
parentDecl, enter/exit could live entirely inside the helper and the signature collapsed to
`IRInst* lowerConditionClause(ConditionClause*)`; prefer reshaping the helper's contract over
threading state structs through callers
([FIDDLE visitor catch-alls are removable: lazy instantiation makes an unhandled new case a
compile error](../learnings/1795128053228-fiddle-visitor-catch-alls-are-removable-lazy-insta.md)).

**Source learnings (23):**
- [Slang linked IR IS serialized (slang-vm), so new IR decorations still need a module-version bump](../learnings/1792068239009-slang-linked-ir-is-serialized-slang-vm-so-new-ir-d.md) — `emitHostVMCode` serializes linked IR; ptx DIAGNOSTIC_TEST lanes silently need NVRTC

- [Slang core-module stale-cache: delete embed headers, not just touch](../learnings/1788386919811-slang-core-module-stale-cache-delete-embed-headers.md) — a stale core-module cache reports "pass" while masking E30853; rm the embed headers + blob + slang-bootstrap before rebuilding.
- [Slang static property feasibility — the work is 3 frontend edits, backend is free](../learnings/1788393506410-slang-static-property-feasibility-the-work-is-3-fr.md) — `isModifierAllowedOnDecl` + this-elision + requirement-matching are the only gaps; check the allow-list first for any modifier-on-decl feature.
- [foo->Bar<T>() 30101 is a non-idempotent member-expr double-check (issue #9810)](../learnings/1788394233351-slang-foo-gt-bar-lt-t-gt-30101-is-a-non-idempotent.md) — visitMemberExpr mutates in place and CheckTerm's checked-guard misses it; fails-in-one-combination ⇒ suspect re-entrancy.
- [AnyValue bulk-copy: empty-member eligibility must mirror empty-type-legalization preservation](../learnings/1788423298396-anyvalue-bulk-copy-empty-member-eligibility-must-m.md) — a preserved (ABI-decorated) empty gets a nonzero footprint; thread enclosingPreserved and share one decoration predicate.
- [IR-link E45002 witness-skip must be two-sided; generic witness concrete type is IRSpecialize](../learnings/1791336896506-ir-link-e45002-witness-skip-must-be-two-sided-gene.md) — PR #13471: one-sided skip is an order-dependent false negative; unwrap IRSpecialize→getBase() for export decorations.
- [CORRECTION: k_maxSupportedModuleVersion IS range-checked at module load since #12905](../learnings/1791314340428-correction-slang-k-maxsupportedmoduleversion-is-ra.md) — isModuleVersionSupported (k_min<=v<=k_max) rejects out-of-range modules; a k_max bump really affects compatibility.
- [E30019 loc-less: synthesized DerefExpr in _coerce ParameterGroupType branch omits ->loc](../learnings/1788560155779-e30019-loc-less-synthesized-derefexpr-in-coerce-pa.md) — an invalid expr->loc suppresses the caret + expected/got; fix the producer with `derefExpr->loc = fromExpr->loc`.
- [Slang -validate-ir-detailed SIGABRT is the post-pass module validator, NOT the at-insert scope](../learnings/1788584458760-slang-validate-ir-detailed-sigabrt-is-the-post-pas.md) — the E40007 code is the tell; disableIRValidationScope can't fix it — fix the producer's insert ordering.
- [CUDA inout-subobject verify: characterization test + abort-safety inversion (slang#12916)](../learnings/1788638566109-cuda-inout-subobject-verify-characterization-test-.md) — pin the direct-pointer emit shape; a copy-out workaround must get abort-safety from design, not a post-call write-back.
- [Slang serialized-module version bump: AST tags are positional and decode BEFORE IR](../learnings/1788677665628-slang-serialized-module-version-bump-ast-tags-are-.md) — inserting an AST node needs a kSupportedSerializationVersion bump + an EARLY gate before readSerializedModuleAST on both load paths.
- [Synthesized closure/struct fields must not borrow a type's name (reserved-This collision)](../learnings/1788793839980-synthesized-closure-struct-fields-must-not-borrow-.md) — a field named "This" is hijacked by reserved-name member lookup in $init re-resolution; use a `$`-prefixed name.
- [DescriptorHandle<T> uint2 semantics + .Handle typealias (bindless)](../learnings/1788846740887-descriptorhandle-t-uint2-semantics-handle-typealia.md) — uint2 is two independent heap indices, not a 64-bit split; .Handle is a member type alias on IOpaqueDescriptor types.
- [Operator-named decls are already referenceable as expressions via ParseDeclName reuse](../learnings/1788910043597-operator-named-decls-are-already-referenceable-as-.md) — bare + member `.` forms already resolve; only the `::`-qualified spelling needs routing through ParseDeclName.
- [Slang CLI: once-per-invocation hook to diagnose slang-module production](../learnings/1788897649053-slang-cli-once-per-invocation-hook-to-diagnose-sla.md) — hook maybeCreateContainer (guarded on SlangModule), not the deeper SerialContainerUtil::write which hits the host API + bootstrap.
- [Slang diagnostic severity is per-definition; diag=CHECK is exhaustive substring matching](../learnings/1788902941686-slang-diagnostic-severity-is-per-definition-diag-c.md) — add a standalone_note companion to show an error reason as a note; dedup overload candidates by full DeclRef.
- [Value-init vs default-init: a T{} test does not regress a new default-member-initializer](../learnings/1788491306659-value-init-vs-default-init-a-t-test-does-not-regre.md) — `Foo obj{}` zero-inits regardless of the new initializer; only `Foo obj;` exercises the fixed path.
- [Editing a .meta.slang file while a Slang build runs can silently embed the OLD core module](../learnings/1793215460858-editing-a-meta-slang-file-while-a-slang-build-runs.md) — the bootstrap reads the early-copied `.meta.slang.h`; touch, rebuild, grep the header
- [ImmutableHashedString(String&&) hashed the moved-from string (PR #14092)](../learnings/1793366191596-slang-immutablehashedstring-string-hashed-the-move.md) — keys built from a temporary `String` got the empty-string hash; `findSymbolByMangledName(tempString())` silently returned nothing.
- [Operation doc comments are one line of responsibility; extra parser scopes break deferred-body capture](../learnings/1795123743418-operation-doc-comments-are-one-line-of-responsibil.md) — operation docs state the responsibility, never mechanics/rationale (PR #14627); statement-owned unconditional condition scopes contaminate UnparsedStmt re-parse scope chains — core module build breaks.
- [FIDDLE visitor catch-alls are removable: lazy instantiation makes an unhandled new case a compile error](../learnings/1795128053228-fiddle-visitor-catch-alls-are-removable-lazy-insta.md) — fallback visit methods only instantiate when a case is unhandled; deleting catch-alls turns a future unhandled subclass into a build failure; non-visitor functions keep SLANG_UNEXPECTED; reshape helper contracts over threading state.
- [Pass-order regression fix shape + ConstantBuffer repro test trap (#14872)](../learnings/1796433030933-pass-order-regression-fix-shape-constantbuffer-rep.md) — re-run the repair pass (`undoParameterCopy`) after the new creation point instead of undoing the deliberate #13715 ordering; a plain global ConstantBuffer forwards the param away, so use a non-forwardable repro shape.
- [Slang source tree reorg moved check/emit/metadata files — refresh old file:line cites](../learnings/1797532840693-slang-source-tree-reorg-moved-check-emit-metadata-.md) — pre-2026-12 cites name path prefixes that no longer exist (semantic-checking/, ir-passes/, emission/); glob the current path and re-open the lines; the Grep tool silently searches the parent dir on moved paths
