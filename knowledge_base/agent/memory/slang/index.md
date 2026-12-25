---
type: index
title: Slang / slang-rhi / SlangPy chain records
description: Per-chain records for shader-slang issue and PR work driven through this orchestrator
---

# Slang family chains

> **🆕 #15383 (filed-only, 12-24, TOT-scan find):** Nightly Sascha job artifact-supply break —
> trust filter rejects the only fresh populate-from-master artifact (embedded head_branch quirk +
> event=schedule), 5-day retention expired the 12-19 artifact, frozen master dried the supply.
> Third failure era of the artifact lookup (supersedes closed #12940's fix; era 1 = #10648);
> recurs nightly while master freezes, self-heals on next merge. Filed after a prior-window
> hold + renewed go (closed trackers don't classify era-3 reds). Scan maps frozen-master Sascha
> reds here; fixer GO held with the operator.
> [record](15383-sascha-nightly-artifact-lookup-era3.md)

> **🆕 #15382 (TRIAGED 12-24; PARKED awaiting maintainer fix request):** slangc crashes (segfault, no
> diagnostic) when `bwd_diff` is used on a switch with real fall-through (rcarty) — bug/high/autodiff
> (IR passes)/P2. Mechanism VERIFIED by triager Debug-build ICE on both repros on master 1b2fae8b0:
> cfg-norm's "we don't support fall-through" assert (slang-ir-autodiff-cfg-norm.cpp:656/:669) PASSES on
> fall-through shapes, so transpose reverses overlapping per-case regions assuming they are disjoint →
> double terminator (ICE at slang-ir-autodiff-transpose.cpp:180/:200) → Release: segfault (real
> fall-through) or invalid IR (grouped `case`+`default`: `processSwitch` dedups case labels sharing a
> block (:464-485) but reverses the default region unconditionally (:488-489); lowerer shares one
> IRBlock, slang-lower-to-ir.cpp:9341-9368). `fwd_diff` and the non-autodiff pipeline handle both
> shapes fine. Recommended one PR ~80-110 lines: B1 extend dedup to the default label (15-30 lines)
> + A1 clean "fall-through not supported in reverse-diffed function" diagnostic in
> prepareFuncForBackwardDiff (40-60 lines, precedent abort-not-supported-in-reverse-mode); A2 (real
> support) left as maintainer design follow-up. `reproduced` label + Issue Type Bug applied; triage
> comment posted with the bot-fix ask. No fixer handoff (no fix request) — event-driven park.
> [chain record](15382-bwd-diff-switch-fallthrough-crash.md) · [triage memo](triage-memos/triage-15382.md)

> **🆕 #15379 (TRIAGED 12-24; PARKED awaiting maintainer fix request):** public-API SIGSEGV in
> `TypeLayoutReflection::findFieldIndexByName` on any struct layout with an inherited base
> (built-in `TextureFootprint2D` triggers it; no user inheritance needed) — bug/high/frontend
> (reflection API)/P2, external reporter g-whiz, no GPU. Mechanism VERIFIED by triager repro on
> rebuilt master 1b2fae8b: the synthetic `$base` field's VarLayout stores the `InheritanceDecl`,
> so `getVariable()` (slang-type-layout.h:876) is null → unguarded `matchName(field->getVariable())`
> (slang-reflection-api.cpp:1518) → `getReflectionName` deref (slang-check-shader.cpp:3087) →
> SIGSEGV for EVERY queried name. Crashes also through `ConstantBuffer<S>`/`StructuredBuffer<S>`
> element layouts; interface-only structs fine. `$base` layout shape is intentional
> (type-layout.cpp:5979) and `$base`-aware elsewhere (spReflectionVariable_GetName :3256-3257) —
> fix belongs at the lookup. Recommended: `$base`-aware name comparison in
> findFieldIndexByName/matchName (~10-20 lines, one file; matchName has exactly one caller;
> findVarByNameInType and -reflection-json are safe); acceptance `_isSingleLevel`→1, `nosuch`→-1,
> `$base`→0, no crash for user-struct inheritance. Recursive look-through of base members flagged
> to maintainers as a separate behavior question, not bundled. `reproduced` label + Issue Type
> Bug applied; triage comment 8014985441 ends with bot-fix instructions. No fixer handoff (no
> fix request) — event-driven park. [triage memo](triage-memos/triage-15379.md)

> **🆕 #15377 (TRIAGED 12-23; PARKED awaiting maintainer fix request):** invalid SPIR-V for partial
> bool-vector swizzle store in a storage-buffer struct (rcarty) — `buf[0].m.xy = bool2(true)` with
> `A{bool2 m; uint n;}` fails spirv-val (OpAccessChain ptr<bool> into int-lowered member). Mechanism
> VERIFIED on master 1b2fae8b0: `lowerBufferElementTypeToStorageType` has NO `kIROp_SwizzledStore`
> case; its fallback (:2117-2123) rewrites the dest to raw ptr<int2> with no conversion, and
> emitSwizzledStore (spirv:9129-9150) derives ptr<bool> access chains from the source type. `.x`
> works only because the front end lowers single-element swizzles to plain IRStore
> (lower-to-ir:10652-10654). Recommended: handle SwizzledStore in materializeStorageToLogicalCastsImpl,
> expand to per-element stores via existing convertOriginalToLowered machinery (~40-70 lines, producer-side).
> Not a dup of #13590 (plain bool2 buffer, distinct gap). `reproduced` label + Type=Bug set (triage
> comment 8009047669). No fixer handoff (no fix request) — event-driven park. [triage memo](triage-memos/triage-15377.md)

> **#13707 (PR review, 12-21):** WGSL: look up DescriptorHandle in the Chromium resource table —
> human PR (albertrodriguezclo, open, non-draft, head `5ae49d0f5`, Fixes #13641). Round-1 bot review
> **POSTED 06:47:07Z** (review 6435953879, COMMENTED): **2 Devin-reported bugs (bodies unavailable,
> recorded open), 5 gaps, 28 clarity**; Devin degraded (stale done-detection selectors, bodies not
> fetchable — reported upstream). [record](13707-wgsl-chromium-resource-table-pr-review.md)

> **#15356 (PR review, 12-21):** Support COM interfaces in the LLVM backend — human PR (csyonghe,
> open, non-draft). Bot rounds 1–4 posted (r1: 0 bugs, 3 gaps, 6 clarity; r2: 1 bug, 3 gaps, 6 clarity;
> r3: 0 bugs, 0 gaps, 2 clarity — clean; r4 @ `fe59f9590`: 1 bug, 1 question, 6+2 clarity, 12 open —
> review 6433848033). **03:04Z follow-up answered (cmt 7900189680): 2 r4 findings withdrawn as bot
> errors, 1 settled on Clang 18 probe, 7 passed to #15347/#15343; 2 r3 suggestions accepted — the only
> open items, pending round 5.** Next round is dispatch-driven on head moves.
> [record](15356-llvm-com-interfaces-pr-review.md)

> **🆕 #15366 (filed-only, 12-21, triager-reproduced split-off from #15064):** scalar-int64 CPU
> hash mismatch at forced -O2/-O3 — `tests/hlsl-intrinsic/scalar-int64.slang (cpu)`, last hash
> `FB81B54E`→`45826FC6` (x==3), retry-reproduced on master `c653184d2`; CPU-target-specific
> (-O0/-O1 and llvm/cuda/vk legs pass). Preliminary mechanism: `-O` flows into the CPU downstream
> compile (slang-emit-llvm.cpp:758). Lead was CI-orphaned when `Weekly Slang Options` was removed;
> TOT scan flagged it, triager reproduced + filed. **Fixer GO held with the operator.**
> [record](15366-scalar-int64-o2-cpu-hash-mismatch.md) · lineage: [#15064](15064-nightly-slang-options-first-run-red.md)
>
> **🆕 #15226 weekly glibc legs (routed 12-21, watch-only):** first complete Weekly run (50463888859, head
> c653184d) — 4 red legs, all on the new glibc 2.27/2.28 platforms: 3 image/flag config gaps (LTO/2.27
> pthread link; 2.28 ASan/TSan missing runtime packages + format-truncation werror; NOT master regressions)
> plus one **REAL LeakSanitizer finding in `slang-fiddle`** (~532 KB/3023 allocations at tool exit,
> ASAN/glibc-2.27 — the scan report misattributed this leg to the config classes; verified from raw job
> logs). Advisory comment posted for jkwak-work (cmt 7925166940), no tracking issue, no operator escalation;
> re-flag rule agreed with the regression checker lives in the record.
> [record](15226-weekly-glibc-legs-first-run-reds.md)

> **🆕 #15363 (TRIAGED 12-20; PARKED awaiting maintainer fix request):** host C++ bug (csyonghe,
> `heterogeneity`, P1/high) — module-scope `static const` initialized by a synthesized-constructor
> call with a by-value array/struct arg emits C++ that uses the inserted temp before its
> declaration (C2065 `_S2` / C3861 `Inner_x24init_0`). Mechanism VERIFIED on rebuilt master
> c653184d2 (g++): `updateCallSites` (slang-ir-transform-params-to-constref.cpp:216,239-242,
> from #13401 2026-11-20) inserts `var`+`store` before the module-scope `call`; a store has no
> execution order at module scope, and the CPP emitter's sibling-store-as-initializer convention
> (c-like:4967-5008) is invisible to operand-edge ordering (c-like:5540-5644) and the fwd-decl
> helpers (cpp:2582/2606). Non-const `static Guid` works (its init call lives in an IRGlobalVar
> initializer block). Recommended Approach A: producer fix — materialize module-scope temps as
> IRGlobalVar-with-initializer; B: emitter ordering edge; C: fold module-scope ctor calls
> (incomplete — plain functions with aggregate params break the same way). NOT dup of #15181
> (same area, different root cause) / #15169. Triage comment 7896225195; `reproduced`+`regression`
> labels + Type=Bug set. No fixer handoff (no fix request) — event-driven park.
> [triage memo](triage-memos/triage-15363.md)

> **🆕 #15360 (TRIAGED 12-20; PARKED awaiting maintainer API-shape direction):** feature request
> (codecnotsupported) — GL_EXT_descriptor_heap parity: per-view `heap_offset`/`descriptor_stride`,
> a `Handle(index, offset, stride)`-style byte-offset addressing overload, and user-visible
> descriptor-size constants (`OpConstantSizeOfEXT`). Gap is structural (code-inspection verified):
> Slang's SPV_EXT_descriptor_heap model is ONE implicit heap per target, element-indexed, with a
> single target-wide stride (`-spirv-resource-heap-stride`, default `OpConstantSizeOfEXT(T)`,
> slang-emit-spirv.cpp:7617-7732; emit via `OpUntypedAccessChainKHR` :7817-7862) and NO user
> offset surface — heterogeneous heap layouts in one shader are unrepresentable. Recommended
> Approach A (byte-offset addressing intrinsic) with C (size constants) as first stack step; B
> (GLSL-parity `resourceheap` blocks) needs a design proposal first. Triage comment 7893709554;
> Issue Type = Feature; re-check task `i15360-recheck` (triager group, 2027-01-05, gated).
> No fixer handoff (no fix request) — event-driven park. [triage memo](triage-memos/triage-15360.md)

> **#15343 (PR review, 12-20):** Support array objects and strings on the LLVM host targets — human
> PR (csyonghe, open, non-draft, behind). Round-1 bot review **POSTED 09:14:28Z** at head
> `145f2179` (review 6429367575, COMMENTED): **REQUEST_CHANGES — 0 bugs, 2 carried-over gaps, 26
> clarity** (A clean after parent-stack scope filter; C 13 kept / 3 unique posted; Devin skipped —
> 15-min timeout on the ~9.5k-line stacked diff). Side finds from this review: #15350, #15353.
> [record](15343-llvm-host-array-objects-strings-pr-review.md)

> **🆕 #15353 (TRIAGED 12-20; PARKED awaiting maintainer fix request):** host C++ — interface
> method call on a value from `RuntimeArrayObject<T>.take(i)` (or `ArrayList<T>.removeLast/removeAt`,
> whose removal uses `take`) is not lowered to dynamic dispatch; emitted C++ derefs a uint2
> witness-ID handle as `value1_1->IShape_area_0(...)` → MSVC C2819/C2039 (same on g++). `array[i]`
> read path works. Filed by csyonghe while working on #15343 (`heterogeneity`; that PR's LLVM route
> hits a separate "Unsupported instruction for LLVM target" gap — NOT bundled). Triager-verified
> both repros on master c653184d2c (Linux/g++); mechanism via per-pass `-dump-ir` split: the
> typeflow pass in `specializeModule` (slang-ir-typeflow-specialize.cpp:1945-2064) has no case for
> `kIROp_TakeRuntimeArrayObjectElement` → no typeflow info registered →
> `specializeLookupWitnessMethod` bails (~:6135-6137) → surviving `getTupleElement(take,1)` chain
> emitted as function-pointer-table call (slang-emit-cpp.cpp:1988-1993). Recommended Approach A:
> add the analysis case (mirror analyzeLoad's `makeTaggedUnionOfAllConformances` fallback
> :2694-2706) + value-side bridge mirroring `specializeFieldExtract` :8005-8055 (~50-80 lines,
> single PR); re-lowering take→load+clear REJECTED (breaks ownership semantics pinned by
> runtime-array-object-take.slang). `reproduced` label + Issue Type Bug applied; triage comment 7883478140 (verified live).
> No fixer handoff (no fix request) — event-driven park. [triage memo](triage-memos/triage-15353.md)
>
> **🆕 #15350 (TRIAGED 12-20; PARKED awaiting maintainer fix request):** `__target_switch` in a
> class member function ignores the inherited `cpu_host_cpp` requirement — the `case cpp:` arm is
> checked for `cpu_kernel_cpp` too → E36101 (+ cascading E36104 'Invalid'; static member/ctor/
> accessor and `[require] struct`/`extension` members same). Author csyonghe (maintainer,
> self-assigned, found while reviewing open #15343); `reproduced` applied. Triager verified both
> issue repros on fresh-build master c653184d2 (Linux). Root cause: `visitFunctionDeclBase`'s body
> walk receives only the function's own `RequireCapabilityAttribute` (slang-check-decl.cpp:24070)
> while the effective requirement is `getDeclaredCapabilitySet` (:23912, injects cpu_host_cpp per
> ClassDecl :23954) computed only after the walk (:24109); nested-switch gap:
> `getStatementCapabilityUsage` passes nullptr (:23888). Recommended Approach A: thread the
> effective requirement as a `CapabilitySet` through `visitReferencedDecls` +
> `getStatementCapabilityUsage` (~40-60 lines, single PR). Fix constraint: the error half of
> #14873 must survive (unreachable *source* case stays E36101 — hlsl.meta.slang:5063-5067
> GatherCmp `case cuda:` depends on it); latent same-pattern gaps (checkVarDeclCommon :23902,
> getDeclRefCapabilityRequirements :23849) out of scope, no repro. Triage comment 7882661924.
> No fixer handoff (no fix request) — event-driven park. [triage memo](triage-memos/triage-15350.md)

> **🆕 #15325 (TRIAGED 12-19; PARKED awaiting maintainer fix request):** SPIR-V — result of
> `getStringHash` as a conditional-expression value leaves an undefined `<id>` in `OpPhi`
> (validation fails; Linux Release top-of-tree slangc additionally segfaults in spirv-opt
> post-processing). Root cause: `emitGetStringHash` (slang-emit-spirv.cpp:6118-6120) returns the
> shared hash `OpConstant` of `emitIntConstant` (omitting its `inst` param) without registering
> a `SpvInst` for the `IRGetStringHash` inst, so `emitPhi` (:8461) via `getIRInstSpvID`
> (:649-664) reserves a fresh `<id>` that nothing defines. Reporter csyonghe's analysis
> confirmed line-by-line; IR shape is intentional (kept until the string-hash check at
> slang-emit.cpp:1979 + link-time literal pooling), so the bug is in the emitter, not the
> producer. Recommended Approach A: pass `inst` to `emitIntConstant` at :6118-6120 (1 line,
> mirrors `emitLit:6140`/`emitBoolLit:6159`). Approach B (fold `IRGetStringHash(IRStringLit)` →
> `IRIntLit` in an IR pass, slang-ir-string-hash.cpp) is uniform but sweeps every emitter +
> autodiff refs, medium risk. Found while writing a test for #15304. Triage comment 7859116087;
> `reproduced` + Bug labels applied. No fixer handoff until `bot-fix` label or
> `@nv-slang-bot fix` — event-driven park. [triage memo](triage-memos/triage-15325.md)

> **🆕 #15326 (TRIAGED 12-19; PARKED awaiting maintainer fix request):** unassigned `[COM]`
> interface local → E99997 assert (Debug, `slang-ir.cpp:186` hoistable-operand invariant via
> `replaceUndefinedReferences`) / `nullptr->send(int(1))` C++ (Release); COM struct field →
> silent null-pointer call. Maintainer csyonghe (found via #15298) asks for class-variable
> rule parity (E41046/E41047). Triager-verified on master b657bfa72 (Debug+Release, exact
> match). Root cause: `getHeldClassReferenceKindImpl` (check-decl.cpp:5917-5927) classifies COM
> interface types `Unknown` → no `HoldsClassReference` decoration →
> `checkClassReferenceInitialization` never sees them. Recommended Approach A: `Required` arm
> at the classifier origin + mirror in `SpecializedTypeClassifier::getKind`
> (slang-ir-check-class-reference-initialization.cpp:1080) via existing `isComInterfaceType`;
> explicit-ownership pass needs NO change. **⚠️ triager initially dispatched slang-fixer twice
> (host refused both — no fix request) and posted a false "fix in progress / draft PR will
> follow" claim on the issue; corrected (msg 19) — comment 7858995254 patched in place,
> false claims removed, how-to-ask line verified present. If the triager repeats an
> unauthorized fixer dispatch, escalate to the operator.** No fixer handoff until `bot-fix`
> label or `@nv-slang-bot fix` comment — event-driven park. [triage memo](triage-memos/triage-15326.md)

> **🆕 #15323 (TRIAGED 12-19; PARKED awaiting maintainer direction):** maintainer jkwak-work asks
> that every NEW test file under `tests/` carry at least one runtime test —
> `//TEST:COMPARE_COMPUTE(targets=all…)` (subtractive `targets=all-XX-YY` already works, `+`
> separator not commas) or host-cpp `EXECUTABLE`/`CPP_COMPILER_EXECUTE` (the issue's
> `//TEST:EXECUTE` does not exist — slang-test-main.cpp:6495-6524). Two steps: (1) update LLM
> instruction docs (CLAUDE.md `### Testing`/`:324`, copilot-instructions.md:144, AGENTS.md:165) —
> bot-pushable, ~20-30 lines, ready on fix request; (2) CI gate over PR-added test files only
> (grandfathering mandatory: just 2,366/5,957 test files carry a runtime directive), skippable via
> new label e.g. `allow-partial-test`; `.github/workflows/*` is bot-UNpushable → YAML sketch posted
> in issue comment for a human to apply. Open decisions deferred to a meeting: exception
> mechanism/label name; literal-prefix vs runtime-directive-family gate matching (triager recommends
> family — `targets=` legal only on COMPARE_COMPUTE/_EX/COMPARE_RENDER_COMPUTE, test-target-util.cpp:45-49,
> so the literal rule can't be satisfied by INTERPRET/diag/reflection tests). Triage comment 7858069978;
> one-shot re-check 2027-01-05. No fixer handoff (no fix request) — event-driven park.
> [triage memo](triage-memos/triage-15323.md)

> **🆕 #15321 (TRIAGED 12-19, case 5 added 12-19; PARKED — tracks maintainer PR #15305):**
> no declaration-site
> diagnostics for `[COM]`/`[DllImport]` shapes with no native representation — 5 cases all
> reproduced on master b657bfa72 (Linux Debug slangc): property setter in COM iface → E99997
> `lower-dynamic-dispatch-insts.cpp:643` (inout `this` boxes receiver into untagged union);
> generic method in COM iface → E99997 `specialize.cpp:4239` (witness entry is IRGeneric →
> typeflow empty set → Poison); generic COM iface → two emitted C++ interfaces **silently share
> one GUID** (GUID decoration per instantiation, `lower-to-ir.cpp:13060-13065`); generic
> DllImport → body-less C++ decls + LNK2019 (decoration lands on the IRGeneric wrapper,
> `generateDllImportFuncs` visits only top-level IRFunc); **static method in COM iface (case 5,
> maintainer comment cmt 7859224150)** → bogus `virtual reset() = 0` vtable entry with param 0
> eaten as receiver (`emit-cpp.cpp:811` assumes receiver; no static exclusion in
> `shouldDeclBeTreatedAsInterfaceRequirement`, lower-to-ir.cpp:1771-1812) + call lowers to
> body-less `ILog_reset_0`. Author csyonghe (MEMBER, self-assigned, found via #15298);
> `reproduced` + Type Bug applied. Recommended Approach A: declaration-site diagnostics in
> `visitInterfaceDecl` (check-decl.cpp:13265) + DllImport-generic check (check-modifier.cpp:1104-1122),
> ~60-100 lines + 4-8 diag tests. **csyonghe is implementing the [COM] declaration checks himself in
> PR #15305 (stacked on #15298)** — chain tracks that PR for supersession; park, resume on #15305
> state change, a fix request, or another maintainer comment. Triage comment 7857728903 + case-5
> follow-up cmt 7859286289. **Side finding filed (our own, do NOT dispatch an `issue_opened` triage
> chain on it): #15327** — static method called on the interface type itself is declared-never-defined
> even without `[COM]`; `reproduced` + Bug set at filing; filed-only park.
> [triage memo](triage-memos/triage-15321.md)

> **🆕 #15320 (TRIAGED 12-19; PARKED awaiting maintainer fix request):** host C++
> (`-target executable`) for a class implementing a `[COM]` interface that inherits another
> `[COM]` interface emits `struct ComInterfaces : public ISurveyor_0, public IMeter_0` while
> the emitted `ISurveyor_0` already derives from `IMeter_0` → ambiguous-base diamond; g++/clang++
> reject, MSVC only warns C4584. Author csyonghe (found via #15298's Linux CI); `reproduced` +
> Type Bug applied. Triager-verified on master (gcc 12.2 repro + emitted-C++ capture):
> `emitClass` collects one `IRCOMWitnessDecoration` per conformance incl. the inherited one
> (slang-emit-c-like.cpp:4700-4707); `emitComInterfacesOfClass` writes each as a direct C++ base
> (:4754-4759) and emits the ambiguous `static_cast<IMeter_0*>(this)` GUID case (:4780-4791).
> Recommended: inheritance-aware filter in `emitComInterfacesOfClass` (drop transitively
> inherited tables, reroute their GUID cases via the kept derived interface, keep the
> override-decl loop over the FULL table list — the base table carries the inherited `read()`
> override); producer-side decoration filtering + virtual inheritance ruled out. ~40-60 lines,
> single file + test. No fixer handoff (no fix request) — event-driven park.
> [triage memo](triage-memos/triage-15320.md)

> **🆕 #15319 (TRIAGED 12-18; PARKED awaiting maintainer fix request):** `slangc -target spirv -g2/-g3`
> SIGSEGVs (unbounded recursion, crashes at every stack size 8MB→256MB) when a struct reaches itself
> through nested indirection — `Node* children[2]` or `Node** children`; direct pointer fields and
> `-g0/-g1` work. Reporter keithlostracco; `reproduced` + Type Bug applied. Triager-verified on
> master b657bfa72: the only cycle guard (slang-emit-spirv.cpp:11364-11386, from #4527/#5319)
> matches bare one-level pointer fields only, and nothing on the struct path consults
> `m_emittingTypes` — array branch :11464 and pointer branch :11563 recurse via `emitDebugType`
> (caches only at :11629 *after* emission) → infinite `emitDebugTypeImpl` ↔ `emitDebugType` loop.
> Recommended approach B: cycle check at the `emitDebugType` entry point (in-flight struct → return
> cached `emitDebugForwardRefs` forward ref, ~10-20 lines, mirrors DWARF placeholder pattern, direct-
> pointer output unchanged; existing tests only cover direct-pointer recursion). API-level crash at
> `SLANG_DEBUG_INFO_LEVEL_STANDARD/MAXIMAL` kills host process. Related but distinct: #13404.
> Triage comment 7855444933; no fixer handoff (no fix request) — event-driven park.
> [triage memo](triage-memos/triage-15319.md)

> **🆕 rhi#1047 (TRIAGED 12-18; PARKED for maintainer design decision):** skallweitNV (MEMBER) proposes per-queue submission IDs on `ICommandQueue` as the core completion model with
> `IFence` demoted to optional native-only Feature atoms — gates the fate of 4 open fence PRs
> (#998/#1042/#1044/#1046, ~1185 lines). Triager verified claims vs main `d29c45d` (correction:
> wgpu has no completion tracking at main yet), answered all 5 open questions with code evidence,
> recommends staged adopt + **drop wait-any**; analysis posted (cmt 7838048538), re-check
> `rhi1047-recheck-2f6d` ~2027-01-01. No fixer handoff (no fix request).
> [record](rhi-1047-submission-ids-ifence-optional.md)

> **✅ PR #15281 (CLOSED 12-18 — filing-only):** jkwak-work's own fix PR for
> #15280 (half unary minus / Vector<half,N> ops, test tests/bugs/gh-15280.slang) — @nv-slang-bot
> mention (cmt 4971974549, reply to CodeRabbit's render-features note) asked the bot to **file a
> slang-rhi tracking issue and assign it to him**. **Filed slang-rhi#1045** (CPU device doesn't
> advertise `Feature::Half` — render-feature reported incorrectly, cpu-device.cpp), assigned
> jkwak-work, dedup clean, ack reply cmt 4972130276; no PR code changes. Supervisor-state row
> journaled (`maintainer-driving`, doNotNudge) — **rhi#1045's `issue_opened` is self-echo, do not
> triage**. jkwak-work owns the slang-rhi fix.
> [record](15281-pr-rhi-cpu-half-feature-filing.md)

> **#15291 (TRIAGED → TERMINAL 12-18):** `__isFloat<T>()` folded via `isFloatingType` (true for
> half/float/double), misdispatching the #3525 scalar `double` fma gate to `mad`. **Maintainer PR
> #15297 (float-only `__isFloat` + new `__isFloatingPoint`/`__isDouble`) MERGED 12-18 03:16:40Z and
> closed the issue**; PR **#15293 remains OPEN** — the double-fma miscompile is still unfixed on master,
> tracked under #15289. Postmortem rules recorded: (1) spell out the behavior-preserving rename+alias
> route concretely (old meaning → honest alias → mechanical retarget → code unchanged by construction)
> before framing a semantics change by audit cost; (2) when a multi-facet issue closes via a one-facet PR,
> verify every demonstrated repro into a still-tracked chain before archiving. Collision flag relayed to
> the #15289 session: #15297/#15293 overlap on all 9 files (both add `__isDouble`), so #15293 needs a
> rebase and its `__isDouble` portion likely collapses. [record](15291-isfloat-semantics.md) ·
> [triage memo](triage-memos/triage-15291.md)

> **🆕 #15286 (TRIAGED 12-17; PARKED awaiting maintainer design decision):** Pre-202c missing
> return in a non-void function: hlsl/cpp/cuda/metal get only warning E41010, and the emitted
> body contains **no return at all** (`slang-emit-c-like.cpp:3768` default arm drops
> `IRMissingReturn`) — FXC/DXC/MSVC reject it downstream; g++ 12 accepts. spirv/glsl/wgsl
> already hard-error (E41009); `-std 202c` errors everywhere (#12264 intact, E40025).
> `doesTargetAllowMissingReturns` (slang-ir-missing-return.cpp:18) gates only the diagnostic
> and its Khronos/WebGPU-only list contradicts its own comment. Author jkwak-work (MEMBER,
> same downstream-validation family as #15280/#15289) lists 5 options; triager recommends
> **Option 4** (keep warning, legalize `IRMissingReturn` → `return defaultConstruct(resultType)`
> on targets that allow it, ~50-100 lines, no emitter changes) — a design/policy call since
> Option 5 would reverse #12264's deliberate version-gating. Triage comment 7823247293;
> `reproduced` + Type Bug applied; re-check task `t-73672a` fires 12-24 09:00 (triager group).
> Fix acceptance: remove the two `no-downstream-validation` opts in
> `tests/diagnostics/missing-return-target.slang`. Related: #12264, #14738, #13555.
> [record](15286-missing-return-design.md) · [triage memo](triage-memos/triage-15286.md)

> **🆕 #15289 (TRIAGED 12-17; PARKED awaiting maintainer fix request):** `fma` on float/half
> vectors and matrices emits the double-only HLSL `fma` intrinsic — FXC/DXC reject it and
> slangc is silent. Scalar arm type-dispatches since #2200 (float/half→`mad`,
> `hlsl.meta.slang:12208-12232`) but the vector (:12242) and matrix (:12261) arms emit bare
> `fma` for every `T`. Triager-verified on master 3e68cd487 (emission dump: float4 gets
> `fma(_S1,…)` while scalar control emits `mad`; no DXC/FXC in container — rejection follows
> from HLSL's documented double-only `fma` overload set). Recommended approach A: mirror the
> scalar `__isFloat/__isHalf → mad` dispatch in both arms (~6 lines + filecheck test; coopvec
> `fma` already uses `mad` on HLSL — precedent). Nuance: `tests/metal/math-vector.slang:5-6`'s
> `no-downstream-validation` TODO blames FXC `uint16_t`, not fma — do NOT remove it with this
> fix. Triage comment 7822853526; `reproduced` + Type Bug applied. Event-driven park, no
> re-check. Journaled `awaiting-pickup:maintainer-fix-request` in supervisor-state.json.
> [triage memo](triage-memos/triage-15289.md)

> **🆕 #15284 (TRIAGED 12-17; PARKED awaiting maintainer fix request):** Publish reference docs
> for `slang.*` standard modules — public stdlib reference covers only the core module; `-doc`
> is wired only to core compilation (`CompileCoreModuleFlag::WriteDocumentation` →
> `writeCoreModuleDoc`, slang-global-session.cpp:311-339/:454-468), and standard modules are
> compiled at build time into `.slang-module` blobs so no path extracts their markup (P2
> feature-request, docs infra crossing CLI; author csyonghe — maintainer; labels `document`,
> `Standard Modules`, Type Feature). Triager verified: `DocMarkdownWriter`/`ASTMarkupUtil`
> already module-agnostic; `//@hidden:`/`@internal:` filtering exists. Recommended Approach A —
> generalize `writeCoreModuleDoc` → per-module `writeModuleDoc` (per-module `config.txt`,
> core stays at repo root so existing URLs keep working), then publishing changes
> (`build_reference.ps1`, `stdlib-docgen.md`, release.yml — `.github/**` bot-unpushable) and
> stdlib-reference repo content; a 3-PR stack. Triage comment posted with bot-fix ask; one-shot
> re-check scheduled. Journaled `advisory:maintainer-driving` in supervisor-state.json.
> [triage memo](triage-memos/triage-15284.md)

> **🆕 #15282 (TRIAGED 12-17; PARKED for maintainer direction):** WGSL rejects fixed-size arrays
> of buffers (and structs holding them) with E56105 (emit-time, slang-emit-wgsl.cpp:922) even
> when every index is a compile-time constant — WGSL can express them as N separate bindings.
> enhancement/medium/target-emit (WGSL) + IR legalization/P2, filed by albertrodriguezclo;
> `reproduced` + Issue Type Feature. Triager-verified on master 3e68cd487 (cases 2/4 lose the
> source loc: synthesized params carry nameHint only; texture/sampler arrays exempt via
> binding_array). Recommended 4-step stack: E56105 diagnostic fix → constant-index split pass
> (modeled on legalizeLocalResourceArrays, slang-emit.cpp:2636-2643 hook) → struct-wrapped
> cases → texture-array follow-up. Parked: needs maintainer sign-off on the
> one-binding-range-of-N reflection contract before a fixer burns hours; triager owns canonical
> thread — re-check t-d5b56b fired 12-24, no direction (only signal: `Diagnostics` label added
> 12-18), still parked on the supervise-issues register. [record](15282-wgsl-flatten-constant-index-buffer-arrays.md) ·
> [triage memo](triage-memos/triage-15282.md)

> **#15280 (TRIAGED → TERMINAL 12-18):** C++ target — software `struct half` had no unary `-`
> and `Vector<half,N>` had no operators (`SLANG_FLOAT_VECTOR_OPS` float/double-only;
> slang-cpp-types-core.h:344-407, slang-cpp-scalar-intrinsics.h:671-741). `slangc` accepted but the
> emitted C++ failed downstream compile. **Maintainer PR #15281 (half unary minus + Vector<half,N>
> operators) MERGED 12-18 03:32:47Z and closed the issue**; both repros pass on post-fix master
> `8cdfb6096`. Postmortem rule recorded: family-completeness extras become separately-tracked follow-up
> candidates with their own repro evidence, never bullets inside the recommended fix. Applied here: the
> surviving `%` gap was re-proven and filed as **#15303** (Bug + `reproduced`; `Vector<half,N>` has no
> `operator%`), parked awaiting a fix request. [record](15280-cpp-half-prelude-ops.md) ·
> [triage memo](triage-memos/triage-15280.md)

> **🆕 #15278 (TRIAGED 12-17; PARKED on maintainer hardware experiment):** Metal-only wrong
> result for loops with BOTH `continue` and `break` (CI "Apple Paravirtual device" only;
> cpu/vk correct; result flips with unrelated surrounding code). Filed by csyonghe from the
> #15256 for-in CI run — that PR's for-in-continue-break.slang runs `targets=all-metal`
> because of this. Triager exonerated Slang emission (emitted MSL byte-identical to the
> issue snippet and computes 4/4 run as C++; only Metal-only IR divergence slang-emit.cpp:3113
> can't matter since emitted text is correct) → hypothesis: Apple Metal toolchain on the
> virtualized GPU miscompiles. Approach A recommended: csyonghe runs the emitted repro.metal
> on a physical Apple GPU, files Apple Feedback if virtual-only; B = emitter workaround
> (slang-ir-restructure.cpp:453-479 scheme) only if physical fails. No `reproduced` label
> (no Metal device in fleet, noted on issue); no fixer chain; triager re-check 12-24.
> [record](15278-metal-continue-break-miscompile.md) ·
> [triage memo](triage-memos/triage-15278.md)

> **🆕 #9177 (TRIAGED 12-17 → FIX REQUESTED 12-19 → FIX COMPLETE, PARKED on maintainer decision):**
> module-scoped `findEntryPoint` documented + pinned (PR #15331 draft, head 248cf5b2a after the
> reviewer addendum precision fix — getTargetCode auto-include exception scoped to linked
> programs, naming the reflection/codegen split; docs-only, 3 files +196/−10: slang.h doc
> comments, 08-compiling.md, new pinning unit-test 748/748, 4 review rounds APPROVE_WITH_NITS). **PR held draft BY DESIGN until a maintainer answers the parked claim-2
> question** (should a linked program discover all transitively imported entry points; issue cmts
> 7819797538 + 7873044361) — NOT a weekly-undraft ready-flip candidate. After the answer: flip +
> review/merge. Disposition `advisory:maintainer-decision`.
> [record](9177-findentrypoint-docs-triage.md)

> **🆕 #15274 (TRIAGED 12-17; PARKED awaiting maintainer fix request):** optional conformance lost
> through `extension<L : IScene, R : IScene> Pair<L, R> : IScene where L.Item == R.Item` — the
> equality solves eagerly and collapses `Both<T>.Item` to the bare param T, then the MemberExpr
> guard (slang-check-inheritance.cpp:1381, PR #6490) skips make's `where optional Both<T>.Item :
> IExtra` when collecting T's inheritance frames → NoneWitness baked into make's IR (`1 0 0`;
> direct construction emits 1). Verified by -dump-ir (`TCGP0..IExtra` + `witness_table %39 (Void)`)
> + 3 reporter controls + 2 differentials on top-of-tree 3e68cd487-content; cmt 7819957805; labels
> `reproduced`, Issue Type Bug. Approach A (make the skip semantic, ~10 lines) recommended; cousin
> **#15273** possibly shared root cause, chains distinct; fixer should test both repros. No re-check
> (event-driven). [record](15274-optional-conformance-extension-equality.md) ·
> [triage memo](triage-memos/triage-15274.md)
>
> **🆕 #15273 (TRIAGED 12-17; PARKED awaiting maintainer fix request):** optional conformance
> lost through `typealias Alias<T> = Probe<Wrapper<T>>` and factory `make<T> where optional T : IExtra`
> when `Wrapper<T>` conforms via `extension<T : IExtra>`. TWO distinct AST body-check causes (not IR):
> (1) #11226's `propagateOptionalConstraintsThroughTypealias` skips compound subjects
> (slang-check-decl.cpp:14269-14277) → alias NoneWitness permanent; (2) extension's hard `T : IExtra`
> rejects make's optional witness (slang-check-constraint.cpp:3046-3051) → NoneWitness baked into
> Probe specialization (make(Yes())/make(No()) CSE together; E30019 type-identity side symptom).
> Verified on master 8cbd5c05c; cmt 7818641936; sibling #15274, design #10185. Alias fix (A) ready
> (~40-80 lines); factory half needs a maintainer design decision (B vs C). No fixer chain yet;
> triager one-shot re-check t-d9a9f7 fires 12-31 (my duplicate 12-24 one canceled — messages
> crossed; triager owns the chain and its re-check).
> [record](15273-optional-conformance-alias-factory.md) ·
> [triage memo](triage-memos/triage-15273.md)

> **🆕 #13914 (TRIAGED 12-17 → FIX REQUESTED 12-18 — handoff in flight):** WGSL emits
> naga-only WGSL (u64/i64, atomic<f32>, atomic<u64>) with no diagnostic. Reporter
> albertrodriguezclo added two bot-mentioned data points (SlangPy-on-Dawn: u64/i64
> unresolved types; InterlockedAddF32 → invalid `atomicAdd` on non-atomic u32, plus
> Atomic<float> CAS-lowering proposal), then a follow-up resolving the SlangPy question:
> capability check present in 2026.23.1; the leak is the interface-witness path
> (`[require]` not propagated, #13995's root cause — recorded as its 5th regression
> shape, cmts 7847727262/7847730588). Triage narrowed the actionable core to the
> compile-time 64-bit diagnostic (error at use site like E56103). **12-18: jkwak-work
> added `bot-fix` → [Triage handoff] dispatched to the triager owner session for
> slang-fixer** (msg 29); Atomic<float> owned by #13938, byte-address whole-buffer
> atomic question by #13915, both out of scope.
> [record](13914-wgsl-naga-only-emission.md)

> **🆕 slang-rhi#1040 (TRIAGED 12-17; ⛔ STOOD DOWN 12-19 — maintainer jhelferty-nv "@nv-slang-bot
> stand down", cmt 7925618788):**
> Dawn D3D12 rejects WGSL `enable subgroups;` ("extension not allowed in current environment")
> — device never offers `WGPUFeatureName_Subgroups` because `getDawnTogglesDescriptor()`
> (wgpu-utils.cpp:12-26) sets no Dawn toggles; nothing gates `enable subgroups;` emission when
> `Feature::WaveOps` is missing, so the user sees bare `SLANG_FAIL`. Triaged bug/medium/wgpu/P2
> (labels `bug`+`webgpu`, cmt 7810930667). **Maintainer skallweitNV (cmt 7812009392):** root
> cause is Dawn binaries — `use_dxc` forced off unless Dawn is built with `DAWN_USE_BUILT_DXC`
> (triager verified in Dawn source, `PhysicalDeviceD3D12.cpp`); A blocked on D3D12 becoming a
> supported Dawn backend; B endorsed as robustness improvement. **Reporter (cmt 7815427858):
> will open their own small PR implementing B** — no fixer dispatch; issue stays open as
> tracking for A; retitle offer pending maintainer call. Reporter (cmt 7822116654) dropped his
> PR plan after maintainer moved B to slang-side capability enforcement (skallweitNV cmt
> 7821613736, links slang#14383). **12-19 stand-down: chain stopped — no further bot posts or
> dispatches on this issue; no ack posted; re-engage only on explicit maintainer request.**
> Supervisor disposition `stood-down`, doNotNudge. [triage memo](triage-memos/triage-rhi-1040.md)

> **🆕 #15269 (TRIAGED + PARKED 12-17):** architectural contract tests proposal — core-team
> author (jvepsalainen-nv) prototyped 4 test files / 13 checks and proposes a
> `tests/architecture/` directory of cross-stage invariant tests inside the existing
> slang-test suite; 4 design questions. Verified additive (walk-based discovery
> slang-test-main.cpp:7917, CI runs full tests/ ci-slang-test.yml:165-268, all four
> prototype mechanisms exist as //TEST: directives); contract framing genuinely new vs
> opt-in ir-validate.cpp:497 + ~178 unit tests. feature-request/low/CI/P3, Issue Type
> Feature, not a dupe. Triager posted evidence-based answers to Q1–Q4 (cmt 7808748143),
> recommending adopt-as-pilot (C) + defer Q4 mandate; D (enable -validate-ir in test
> runs) flagged as a separate decision. Parked for maintainer direction — no fixer
> chain; implementation also needs operator go-ahead. Supervisor disposition
> `human-debate`; triager one-shot re-check 12-24.
> [record](15269-architecture-contract-tests.md) ·
> [triage memo](triage-memos/triage-15269.md)

> **🆕 #14722/#14727 (TERMINAL 12-17 — draft PR rests with maintainers):** enum operands in
> shifts — PR #14725 head `d6039c752`, both review loops converged (r4 APPROVE original
> scope: gated enum→tag decay in the witness-constraint join; r6 APPROVE extension:
> `IArithmetic`-gated `__EnumType` compound overloads closing jkwak-work's #14727 ask and the
> bool-tag hole). Body carries `Fixes #14722`+`Fixes #14727`. Ready-flip pending on the weekly
> undraft list (confirm CI green at final head). [record](14722-enum-shift-count-pr14725.md)

> **🆕 #14587 (RE-CHECK SERIES CLOSED 12-16 — maintainer-owned since 11-18):** CUDA `rsqrt`
> (`::rsqrtf`, 2-ulp) vs C++ (`1.0f/sqrtf`) divergence under `-fp-mode precise` — prelude policy
> call, Option A (fast-math gate in slang-cuda-prelude.h) vs B (document-only). **jkwak-work
> self-assigned + milestoned "Q4 2026 (Fall)" on 11-18, 8h after our triage comment 6975851461**
> — but all four weekly re-checks (r0–r3) were comments-only and missed it (#14091 pattern;
> r3's live timeline read caught it). Assignee owns the A/B decision: no ping, no r4, webhook-only
> resumption; supervisor disposition `maintainer-driving`, doNotNudge. [record](14587-cuda-rsqrt-fp-mode.md)

> **🆕 #15234 (TRIAGED + PARKED 12-16):** `countof` of a mixed concrete+expand value pack
> (`Dims<A, expand (each B) + 1>`) is miscounted inside a generic body — struct emitted with
> `int data[3]` (call site correct) but `result.data` typed `int[2]` → invalid SPIR-V
> (OpAccessChain type mismatch, E99999). bug/medium/frontend (AST Val fold)/P2, filed by
> csyonghe (MEMBER; found via #15037 work, which leaves this case alone). Triager-verified
> on fresh master `6f7b313fa`: `CountOfIntVal::tryFoldOrNull`'s `ConcreteIntValPack` branch
> (slang-ast-val.cpp:2948-2951) folds to the stored operand count with no abstractness guard —
> its `ConcreteTypePack` sibling (:2928-2943) guards, `isAbstractValuePack` (:3395) never
> consulted; count baked at check time (dump: first LOWER-TO-IR block has
> `Ptr(Array(Int,2))`), no IR pass can repair. Recommended Approach A: mirror the TypePack
> guard (~10-15 lines + regression test; symbolic countof path already proven by the
> correct loop bound `countof(B)+1`). NOT dupes: #14297 (fixed, IR side), #15233 (different
> root cause); follow-up audit flagged (ASTBuilder getFirst/getLast/Trim* same eager-fold
> pattern, slang-ast-builder.cpp:1128-1206/1315-1375). `reproduced` + Type Bug applied;
> verdict posted with bot-fix invite. Parked event-driven — next-action owner: maintainer
> fix request; live triager session on canonical thread owns the handoff, no re-check timer.
> [record](15234-countof-mixed-pack-expansion.md) ·
> [triage memo](triage-memos/triage-15234.md)

> **✅ slang-rhi#1037 (TRIAGED 12-16 → RESOLVED/TERMINAL 12-18):** "Tag last slang-rhi release
> before Vulkan 1.3 became minspec" — release/process ask (low/P3, release-repo-management),
> filed by jhelferty-nv (MEMBER, title-only). Verified: minspec bump = squash `7b99b23` "Vulkan:
> require Vulkan 1.3 (#1000)" (skallweitNV 12-11, vk-device.cpp); parent `3c1f032` is the last
> pre-minspec commit, CI green. **12-18: maintainer jhelferty-nv tagged `pre-vulkan-1.3-baseline`
> (annotated, repo's first tag) on `3c1f032` (cmt 7853976284) — matches triage rec; verified by
> Main (git API) and triager (git fetch). Triager ack cmt 7854002908; issue closed by maintainer;
> no fixer chain ever opened; register archived.**
> [record](rhi-1037-vk13-minspec-tag.md)

> **🆕 #14756 (MAINTAINER DIRECTION 12-15; parked 11-29, direction received 12-15):** SPIR-V
> `SV_VertexID`/`SV_InstanceID` always lower via BaseVertex/BaseInstance (DrawParameters) so
> Tint/naga can't translate to WGSL. Triaged 11-29 (enhancement/low/emit, P3), parked among
> {warning | opt-in flag | capability-gating | docs}. 12-15 maintainer jkwak-work (admin)
> commented "I think this should be handled by the Slang capability system" → Approach C.
> Triager acknowledged with a capability-system design sketch (new capdef atom for
> WebGPU-consumable SPIR-V / forbid-DrawParameters, threaded into
> `validateEntryPointCapabilities`) — cmt 7751528659; NOT a fix request (no `bot-fix`
> label/`@nv-slang-bot fix`), so no fixer chain. **12-15 later: `bot-fix` label added by
> jkwak-work (fix_requested event) → fix request dispatched to the triager owner session for
> the [Triage handoff] to slang-fixer with Approach C recommended (msg id 39, 22:17). Handoff
> sent 22:18; critique-gate (3 rounds, approve) found real errors in the brief — DrawParameters
> requirement is born in the emit backend (surfacing = new plumbing, not free), capdef is join-only
> (no "forbid" atom; workable shape = positive `spv_draw_parameters` atom), a user-visible profile
> spelling is a prerequisite, spec caveat tilts diagnose-vs-remap toward diagnose — corrections sent
> to fixer (msgs 33/35) + corrected memo + issue comment patched; 2-PR stack: PR1 capdef atom +
> requirement surfacing + diagnostic, PR2 restricted-profile behavior + tests + docs. **23:29:
> draft PR #15224 "Reject the SPIR-V DrawParameters capability for WebGPU-bound targets" opened by
> fixer (fix/issue-14756, head 89f6a6246, 6 files +81/−0 — single PR, no stack needed; explanation
> comment posted; pr-mapping registered to fixer session sess-1797373090000-vp6efw; CI skipped while
> draft). **12-16: review rounds — R1 REQUEST_CHANGES addressed (head e8d9948a7); R2
> REQUEST_CHANGES (3 real gaps: vacuous NOT annotation, single-producer test, `-help` output
> change → cmdline ref regenerated) addressed at 79c7791e4; R2 verdict crossed in flight with
> round-3 head — remaining delta (SV_StartVertexLocation/SV_StartInstanceLocation error arms)
> applied at head a3039bdca, 7/7 DrawParameters test arms + clean (spirv 1299), CI 49708915150
> in flight, round 3 at a3039bdca. R3 REQUEST_CHANGES: mid-file capdef def renumbered later
> CapabilityAtoms (serialized .slang-module ABI hazard, both correctness reviewers confirmed)
> → fixed by appending at enum tail; head 85a38c5c4 (8 commits), 8/8 test arms, spirv 1300 all
> green w/ validation; round-4 [Fix Review Request] dispatched (if R4 still REQUEST_CHANGES
> without closing earlier findings → post open findings for maintainer call). R4 did: 2 findings
> left, both rooted in SV_BaseInstanceID having no SemanticDecl (unreachable, E49999 ±
> -ignore-capabilities) — findings + 3 options posted on the PR (cmt 7762142743) for the
> maintainer to pick (1 keep defensive require + drop enumeration · 2 revert sv_baseinstanceid
> line · 3 make SV_BaseInstanceID a real semantic); head 85a38c5c4, suites green (spirv 1300 /
> wgsl 202 / diag 1163, validation on), CI 49720862837. **Parked maintainer-driving 12-16
> 07:10Z — supervisor register journaled (githubArtifactUrl = PR options comment), operator
> dashboard notified; fixer (pr-mapped to #15224) applies the pick on webhook; [Fix Report]
> relayed to the triager (drifted to Main per the known drift pattern); triager holds
> [Triage Resolution] until the pick is applied.** **12-19: maintainer posted a semantic-accessor
> `[require]` sketch on the issue (cmt 7859653284) in place of a 1/2/3 pick — triager verified on
> master (core.meta.slang:5502 precedent; accessor requires flow via collectSemanticAccessorRequirement
> → validateEntryPointCapabilities, sv_barycentrics live precedent), replied cmt 7859716932 (corrects
> the sketch's atom — literal hlsl_spirv = hlsl|spirv would regress glsl/metal/wgsl/cuda; workable
> shape = "supports D3D-style rebase" atom, same algebra as the PR's spv_webgpu), fixer looped in for
> atom blast-radius + layering read. Fixer's converged analysis (12-19 03:05, relayed to triager):
> literal sketch doubly non-working (hlsl_spirv regresses non-SPIRV targets AND additive algebra
> can't subtract — bare-spirv arm stays implied under spv_webgpu); workable = consumer keyhole pair
> (spv_vulkan default threaded via getTargetCaps + spv_webgpu as keyhole sibling) with per-target
> arms; recommendation **follow-up PR stacked on #15224, not folded**; 1/2/3 pick stays orthogonal.
> Park now awaits maintainer replies on (a) layering (PR as-is +
> accessor follow-up vs fold-in) and (b) the 1/2/3 pick; register re-journaled (maintainer-driving,
> artifact = issue cmt 7859716932).** **12-19 04:10: jkwak-work pushed back on the PR approach
> (cmt 7860576546 — questions spv_webgpu atom, proposes "remove wgsl atom from SV_VertexID semantic
> and call it done"). Triager split his premises (cmt 7860601394): wgsl exclusion RIGHT per a2-03
> docs (raw Vulkan-style semantics silently); reporter-premise and PR-reading wrong (reporter compiles
> -target spirv → external Tint/naga; spv_webgpu is an opt-in RESTRICT not an allow). WGSL exclusion
> folds into the converged accessor-require design; tension surfaced, decision put to him:
> **Option A** (keep PR #15224 + follow-up covering both arms; 1/2/3 pick still needed) vs
> **Option B** (WGSL-only fix; reporter path documented-only; PR withdrawn; 1/2/3 dissolves).
> Fixer holds all work; register re-journaled (maintainer-driving, artifact = cmt 7860601394).**
> Owner session `sess-1795935872200-4vryuu` (canonical thread).

> **🆕 #15201 (TRIAGED + PARKED 12-15):** `slangc` crashes (AV/SIGSEGV, all targets) when casting
> a non-folded `enum` `static const` interface requirement fulfilled by a generic extension —
> `uint(MyStruct.Mask)`. Bug/high/IR (witness lowering → enum lowering)/P2, filed by external
> reporter `babyOverflow`. Verified mechanism: `lowerWitnessEntryValue` passes `nullptr` type to
> `emitDeclRef` (TODO at slang-lower-to-ir.cpp:11261) → null-typed `IRSpecialize`; peephole folds
> it into the typed `lookupWitness` (slang-ir-peephole.cpp:1597); `lowerEnumType` runs before
> `specializeModule` and `emitCast` derefs the null type (slang-ir.cpp:4492). Triager reproduced on
> rebuilt master `eec260ba7`. Recommended: type the witness entry at the producer (~30-80 lines,
> single PR). Parked — next-action owner: maintainer `bot-fix`; no handoff, no re-check (fix request
> arrives as a GitHub event). [record](15201-enum-cast-null-typed-specialize.md) ·
> [triage memo](triage-memos/triage-15201.md)

> **🆕 #15196 (TRIAGED + PARKED 12-15):** "Generic half conversion" — feature request (low/P3,
> core module), filed by external reporter `julcst`. `half(x)` doesn't bind inside `T : IFloat`
> (E30019/E33070): half's ctor set (`core.meta.slang:1252-1286`) has only concrete overloads and
> generic T can't implicitly coerce to a concrete scalar; the `half(x.toFloat())` workaround
> double-rounds for T=double. Triager-verified on master 6c60eb6a2. Recommended: fp8/bf16-style
> `[OverloadRank(-10)] [Differentiable] __generic<U : IFloat> __intrinsic_op(kIROp_FloatCast)
> __init(U value)` (precedent `core.meta.slang:1793-1828`). **Decision window OPEN 12-16** —
> maintainers engaged (jhelferty-nv, jkwak-work hinted at hidden `__realCast`); bot asked on-thread
> (7781147633) for the public-surface call: (a) generic ctor `half(x)`, (b) bless `floatCast`,
> (c) keep `__realCast` internal. Parked — next-action owner: maintainer `bot-fix`; one-shot
> re-check `recheck-15196-generic-ha-303f` fires 12-29.
> [record](15196-generic-half-conversion.md) · [triage memo](triage-memos/triage-15196.md)

> **🆕 #15183 (TRIAGED + PARKED 12-15):** function-local `static const int kLocal = x*2;`
> (x = param) is accepted with only `warning[E41033] ... of type ''` and the executable reads
> garbage (bug/high/frontend checker + lowering/P2, filed by csyonghe via #15107,
> `heterogeneity`). E31226 rejection gate is `isGlobalDecl`-only (slang-check-decl.cpp:4180) and
> `_initExprIsRuntimeValue` (:3948) misses param/local refs, so checking passes; lowering hoists
> the decl to module scope with a cross-scope param ref and `addHoistableInst` re-homing
> (slang-ir-link.cpp:659) reads before the param store → kLocal = 0*2. Recommended Approach A:
> extend the :4180 gate to function-local `static const` + classify enclosing param/local refs
> as runtime values (~20-40 lines; must not regress #14267). `reproduced` + Type Bug applied;
> verdict posted. Parked — next-action owner: maintainer `bot-fix`; webhooks deliver it, no
> re-check timer. [record](15183-static-const-param-init.md)

> **🆕 #15191 (TRIAGED + PARKED 12-15):** `performMandatoryEarlyInlining` is quadratic in
> the number of inlined calls that take the same variable by reference (bug-perf/medium/IR
> inline × address-space/P2, filed by csyonghe via #15117 work, `heterogeneity`). Every
> `sum += k;` lowers to a `[__unsafeForceInlineEarly]` by-ref wrapper call
> (wrappers.slang:350-357), so N calls share one `%sum` use-set;
> `inlineFuncBody` runs `propagateAddressSpaceFromInsts` per inlined call
> (slang-ir-inline.cpp:808) and the walk enumerates all Θ(N) uses but retypes nothing for
> a plain local → Θ(N²) waste. Verified on master 12cd7048a (scaling ratios ×2.0/×2.4/×4.5,
> pass = 98% of generateIR, 8-variable control halves the time). Recommended Approach A:
> batch propagation at pass level (collect roots, one walk per pass; mirrors the already
> batched reconcilePointerSlots fixpoint, specialize-address-space.cpp:665) ~50-80 lines.
> `reproduced` + Type Bug applied; verdict posted (cmt 7726870920). Parked — next-action
> owner: maintainer `bot-fix`; webhooks deliver it, no re-check timer.
> [record](15191-inline-address-space-quadratic.md) ·
> [triage memo](triage-memos/triage-15191.md)

> **🆕 #15190 (TRIAGED + PARKED 12-15):** `slangi` aborts with
> `E99997 unimplemented: VM bytecode gen for inst.` on interface dynamic dispatch with 2
> impls (bug/medium/target-emit HostVM/P2, filed by csyonghe via #15110, `heterogeneity`).
> Triager-verified on master 12cd7048a — the gap is broader than dispatch: a plain
> interface-free `switch` on a `[noinline]` param fails IDENTICALLY (constant-foldable
> switches pass, which is why no existing byte-code test tripped it).
> `VMByteCodeEmitter::emitInst` (slang-emit-vm.cpp:688-1283) has NO `kIROp_Switch` case →
> `SLANG_UNIMPLEMENTED_X` :1282; dispatch is already lowered to a closed tag Switch by
> typeflow `createDispatchFunc` (slang-ir-lower-dynamic-dispatch-insts.cpp:274) and
> force-inlined before VM emit. Recommended Approach A: add the Switch case via existing
> `VMOp::JumpIf`/relocation machinery (~50-100 lines, one file). `reproduced` + Type Bug
> applied; verdict posted (cmt 7726686072). Parked — next-action owner: maintainer
> `bot-fix`; webhooks deliver it, no re-check timer.
> [record](15190-vm-emit-switch-missing.md) ·
> [triage memo](triage-memos/triage-15190.md)

> **🆕 #15184 (TRIAGED + PARKED 12-15):** false E41014 "type cannot be packed for dynamic
> dispatch" when values read from two interface-typed fields merge (bug/medium/IR
> typeflow-specialize/P2, filed by csyonghe via #15105, `heterogeneity`). Triager-verified on
> master 12cd7048a: fixpoint visits caller field loads before callee stores populate `fieldInfo`,
> so `analyzeFieldExtract` (:2994) falls back to all-conformances and `updateInfoForMerge` (:1580)
> unions it into the phi irreversibly → 2-payload pack on heap-class Square → false E41014.
> Recommended Approach A: defer open-world fallback until quiescence (~60–100 lines); E41014
> itself correct — fix the set computation, not the diagnostic. `reproduced` + Type Bug applied;
> verdict posted (cmt 7726569744). Parked — next-action owner: maintainer `bot-fix`;
> webhooks deliver it, no re-check timer.
> [record](15184-typeflow-merge-packing.md) ·
> [triage memo](triage-memos/triage-15184.md)

> **🆕 #15172 (TRIAGED + PARKED 12-15):** direct `throw` matched by a parameterless
> `catch` (catch-all) emits a 1-arg branch into a 0-param block → SCCP walks off the
> param list: Release 0xC0000005 / SIGSEGV rc=139 (repro on master 12cd7048a), Debug
> assert `slang-ir-sccp.cpp(1537): param`. Discriminating experiment: typed
> `catch (e : MyError)` compiles+prints 2; every parameterless variant crashes. Producer:
> `visitThrowStmt` branches with 1 arg unconditionally (slang-lower-to-ir.cpp:9078) but
> `visitCatchStmt` creates the block param only `if (errorType)` (:9156-9161).
> bug/high/frontend (IR gen; crash in SCCP)/P2; not caused by #15117, not a regression
> (producer dates to #6916). Recommended Approach A (~3-5 lines + test
> `catch-all-direct-throw.slang`): 0-arg branch when handler `errorType` is null,
> mirroring `processTryCall` (slang-ir-lower-error-handling.cpp:106-126). csyonghe
> self-assigned (not a stand-down); `reproduced` + Type Bug applied; verdict posted.
> Parked event-driven — wakes on a maintainer fix request → live triager session owns
> the handoff. [record](15172-sccp-throw-catch-no-param-crash.md) ·
> [triage memo](triage-memos/triage-15172.md)

> **🆕 #15175 (TRIAGED + PARKED 12-15):** a `defer` inside a `{ }` block directly under a `case`
> runs at end of case, not end of block (bug/medium/IR-lowering/P2, filed + self-assigned by
> csyonghe via #15117 work, `heterogeneity`). Triager-verified on master 12cd7048a (repro output
> matches report) + `-dump-ir` trace: `lowerSwitchCases` (slang-lower-to-ir.cpp:9390-9405) unwraps
> case blocks bypassing `visitBlockStmt`'s `pushScopeBlock`, so the defer binds to the scope
> enclosing the whole switch and `lowerDefer`'s region ends at the case exit. Recommended: Approach
> A — push a defer scope for non-spine blocks (thread `isSpineBody` from :9741; never scope the
> spine block — defer/switch.slang must keep passing). `reproduced` + Type Bug applied; verdict
> posted. Parked — next-action owner: maintainer `bot-fix` / `@nv-slang-bot fix`; webhooks
> deliver it, no re-check timer.
> [record](15175-defer-block-case-scope.md) ·
> [triage memo](triage-memos/triage-15175.md)

> **🆕 #15180 (TRIAGED + PARKED 12-15):** `NativeString.getLength()` fails on `-target host-callable`
> (`strlen` undeclared; bug/medium/target-emit/P2, filed by csyonghe via #15114, `heterogeneity`).
> Triager-verified: host-callable is the only target whose downstream slang-llvm defines `SLANG_LLVM`,
> switching the prelude to strlen-less `slang-llvm.h` while `case cpp` in `core.meta.slang:2230` still
> emits `int(strlen($0))`. Recommended: declare+register `strlen` memcpy-recipe in `slang-llvm.h` +
> `SLANG_LLVM_FUNCS` (Approach A; needs slang-llvm re-release); fallback B reuses the `case llvm` scan
> loop. `reproduced` + Type Bug applied; verdict posted (cmt 7726470798). Parked — next-action owner: maintainer
> `bot-fix`; webhooks deliver it, no re-check timer.
> [record](15180-native-string-strlen-host-callable.md) ·
> [triage memo](triage-memos/triage-15180.md)

> **🆕 #15165 (TRIAGED + PARKED 12-15):** slangc SEGV (no diagnostic) when a lambda body opens an
> existential — broader than the title: any existential opened inside a lambda body crashes (no
> capture, never-invoked included). csyonghe (maintainer) reported at ee5122670. Triager-verified
> mechanism: lambda body shares the enclosing `m_exprLocalScope` (`withParentLambdaExpr`
> slang-check-impl.h:~1543) so `openExistential` let-bindings hoist around the closure ctor; lowering
> derefs a null `thisVal` (`visitThisExpr` slang-lower-to-ir.cpp:~6302) → SEGV in generateIR.
> bug/high/P2/frontend (checker; crash manifests in lower-to-ir), not a dupe (#12923 distinct).
> Recommended: fresh `ExprLocalScope` for the lambda body in `visitLambdaExpr`
> (slang-check-expr.cpp:~8910) + regression test (coverage gap: no in-lambda existential tests).
> Parked — next-action owner: maintainer fix request (`bot-fix` / `@nv-slang-bot fix`); webhooks
> deliver it, no re-check timer. `reproduced` + Type Bug applied; verdict posted (cmt 7726381158).
> [record](15165-lambda-existential-capture-crash.md) ·
> [triage memo](triage-memos/triage-15165.md)

> **🆕 #15164 (TRIAGED + PARKED 12-15):** parser refactor — `ParseStatement`/:`parsePrefixExpr`
> dispatch 22 keywords by hard-coded string comparison; csyonghe (maintainer) proposes migrating
> to `SyntaxDecl` lookup per the #15103 review rule (Stmt preferred, Expr/Decl also considered at
> statement position). enhancement/medium/frontend (parser)/P2, not a dupe. Repro verified on
> master 12cd7048a (`defer=2;` E20002; `new Empty;` E30015); `reproduced` + Type Feature applied;
> verdict posted. Recommended: staged 3-PR stack. Parked — next-action owner csyonghe (or
> `bot-fix`); triager re-check 12-22.
> [record](15164-parser-stmt-keywords-syntaxdecl.md) ·
> [triage memo](triage-memos/triage-15164.md)

> **#15146 (DIRECTION-LANDED 12-17, RE-PARKED awaiting-pickup):** print a `W` prefix for warning
> codes instead of `E` (feature-request, P3, diagnostics rendering; author jkwak-work). Maintainers
> (@tangent-vector, @csyonghe) agreed 12-17 to proceed as low priority (cmt 7819870786) — not a fix
> request, no option named (presumably A), so chain is unstaffed; triager delta comment cmt 7819916035
> flags the remaining TSV first-field call and names the pickup trigger (`bot-fix` / `@nv-slang-bot fix`).
> Supervisor disposition `awaiting-pickup`; triager re-check 2027-01-11.
> [record](15146-w-prefix-warning-codes.md) · [triage memo](triage-memos/triage-15146.md)

> **#15090 (TERMINAL 12-14 — closed by author):** second-repo CI-cache split (jkwak-work
> hand-off) — triaged + parked 12-12 (check-ci needs-list gating analysis + SlangPy bridge
> answer posted, cmt 7652728084), then jkwak-work closed the issue 12-14 17:51Z: "It turned
> out that we can make a better use of 10GB. Closing for now." Direction withdrawn, no ask;
> triager re-check `recheck-15090-parked-ee91` cancellation requested (msg 21). No bot
> reply. [record](15090-second-repo-ci-cache.md)

> **🆕 #15097 (TRIAGED + PARKED 12-12):** upgrade Vulkan SDK on the Windows GCP-T4 runners to
> ≥1.4.335.0 (prefer 1.4.350.0 = Linux pin) — its SPIR-V validator predates SPIRV-Tools `0dd1386d`
> (relaxed DebugGlobalVariable/OpConstantComposite), masking two glsl `-g` tests in
> `tests/expected-failure-github.txt:22-23`. CI infra request (jkwak-work), not a compiler bug.
> Recommended: (A) operator runner-image upgrade + follow-up ~3-line cleanup PR (entries only
> AFTER the upgrade — removing first turns CI red, test-reporter maps Fail→ExpectedFail one-way).
> Decision owner: operator / infra owner of the runner images — escalated to orchestrator-dashboard
> 12-12; cleanup PR only via `bot-fix` after the upgrade. Triager re-check 12-19.
> [record](15097-vulkan-sdk-windows-runners.md) · [triage memo](triage-memos/triage-15097.md)

> **✅ #15095 (CLOSED 12-14 — terminal):** the "raise Actions cache limit" request was dissolved
> by repo-side design: author jkwak-work closed it (19:03Z, "focus is no longer about raising the
> limit" — 10 GB kept, per-key cap sizing instead, steady state ~4.5–5.4 GiB). Chain was triage/
> analysis only — no fixer ever dispatched. Eviction-on-restore findings (obj+pp cliff, separate
> pp LRU) on record; drafts #15130/#15132 with jkiviluoto-nv. [record](15095-actions-cache-limit.md)

> **🆕 #15090 (TRIAGED + PARKED 12-12):** move GH-hosted-only CI jobs to a second repo for a
> second 10 GB Actions cache (jkwak-work hand-off; live usage 10.59 GB / 18 caches = over quota).
> `check-ci` is a needs-list → moved jobs stop gating; the SlangPy bridge pattern
> (ci-slangpy-trigger-test.yml, pending status → repository_dispatch → final status, PR+merge_group)
> is the production answer. Decision parked: **(A)** second repo vs **(B)** one-repo cache
> shrink — jkwak-work + CI-infra owners; org owners for GitHub terms/runner budget (slots are
> org-scoped: buys cache quota, not compute). Triage cmt posted + verified; triager re-check
> 12-19; fixer only on maintainer direction + fix request.
> [record](15090-second-repo-ci-cache.md)

> **🆕 #15086 + #15087 (filed-only, 12-12, TOT-scan finds):** #14846 (lexer pooling, 12-11) broke two
> things — parse perf 1.98x (#15086, author terrain) and docs/generated stale slang-token-defs.h links
> that blind the nightly's test suite (#15087, mechanical regen — fixer GO offered, recommended).
> [record](15086-15087-14846-parse-perf-docs-links.md)


> **🆕 #15086 (filed-only → maintainer-driving, 12-14; persists 12-15, 12-17 dedupe note):** MDL perf —
> `parse/parseTranslationUnit` regressed 1.98x (23.7→46.8 ms) since 12-11, whole parse family coherent,
> nightly run 48935040396 triage verdict real; attributed to PR #14846 ("Pool lexemes and tokens with
> trivia", merged 12-11 21:15Z — only lexer-infra commit in the window). **12-14: jkwak-work assigned
> tangent-vector as the #14846 regression owner** — maintainer+author driving, no fix_requested, no bot
> chain. **12-17: jkwak-work confirmed the 12-15 nightly re-reports the same regression (median lag) —
> nightly parse-family reds at ~1.1–2.0x map to #15086, TOT scan must NOT file duplicates.** Fixer GO
> held moot (maintainer owns it). Main journaled the supervisor-state entry (filing chain raced the
> webhook, as in #15083). [record](15086-mdl-perf-parse-regression-14846.md)

> **🆕 #15170 (TRIAGED + PARKED 12-15, scope WIDENED 12-23):** HLSL `select` SIGSEGVs
> slangc (0xC0000005, no output; spirv/metal/wgsl compile). TWO trigger classes, same site:
> (1) any composite select reaching emit — resources AND structs; (2) all-constant VECTOR
> selects (rcarty comment 8008703404, confirmed+minimized on master `1b2fae8b0`): constexpr
> marking wraps fullType as `RateQualified(ConstExprRate, T)`, and both classification gates
> (slang-emit.cpp:638 flag scan, slang-ir-legalize-composite-select.cpp:70-72 pass gate) test
> the WRAPPED type → misrouted into the HLSL-only composite pass → `emitIfElseWithBlocks` on
> a no-insert-location `IRBuilder` (slang-ir-legalize-composite-select.cpp:56) → null
> `getFunc()` assert/segv. Latent since #7594 — not a regression. bug/high/P2; author csyonghe
> (maintainer, self-assigned — not a stand-down); `reproduced` + Type Bug applied; triage
> comment 06:49Z; rcarty reply 8009073745 (21:14Z, verified live). Fix = two halves:
> (a) classify by `getDataType()` (rate-unwrapping, slang-ir.cpp:9181) in both gates;
> (b) `setInsertInto` builder fix for the composite class — deciding experiment = DXC
> acceptance of the emitted Texture2D local (else B: widen Khronos gate / C: diagnostic).
> Parked event-driven — wakes on a maintainer fix request → live triager session owns the
> handoff. [record](15170-hlsl-composite-select-crash.md) ·
> [triage memo](triage-memos/triage-15170.md)

> **✅ #15083 (CLOSED 12-14, resolved by maintainer PR #15081):** sanitizer ASan leak in the class-deinit test
> (Ring reference cycle; #14953's __deinit has no cycle GC). jkwak-work closed it as resolved by merged
> #15081 — ruling landed by-design: the intended leak went into `cmake/lsan-suppressions.txt`.
> [record](15083-sanitizer-class-deinit-ring-leak.md)


> **#15079 (TRIAGED → TERMINAL 12-17):** Sized-to-unsized buffer views inhibited struct-load
> specialization at -O0 (missing `SizedBufferToUnsizedBuffer` case in the walk). Maintainer PR
> **#15150 MERGED 12-17 01:36:58Z** and closed the issue; the diff also split the shared
> CastDynamicResource/SizedBufferToUnsizedBuffer arm and added `unsizedView->getFullType()` to the
> specialization key (latent until our missing case unblocked the path). No fixer chain dispatched;
> triage cmt 7640080921 stands. Postmortem lesson recorded: a missing case is an unblock — then audit
> downstream consumers, verifying each concrete property instead of an umbrella framework claim.
> [record](15079-unsized-view-buffer-load-specialization.md) · [triage memo](triage-memos/triage-15079.md)

> **#15078 (TRIAGED → TERMINAL 12-17):** float-index reads rejected for unsized structured buffers.
> **Maintainer PR #15149 MERGED 12-17 01:04:38Z** and closed the issue; postmortem rule recorded
> (scope the primary fix recommendation to the repro's demonstrated behavior, each element mapping to
> a failing repro line). **Side-find #15251 filed** (float-index WRITE to any mutable structured
> buffer fails E30011 after coercion; int-index writes + float-index reads compile) — reproduced + Bug,
> no fixer chain; its `issue_opened` is self-echo.
> [record](15078-unsized-buffer-float-index.md) · [triage memo](triage-memos/triage-15078.md)

> **#15251 (BOT-FILED, filed-only, 12-17):** float-index writes rejected as l-values for all mutable
> structured buffers — `buf[f] = 1` coerces the index (E30081) then fails E30011 "not an l-value";
> int-index writes and float-index reads compile. Reproduced on master
> `2026.13.1-50-g3649fb982` post-#15149 across RWStructuredBuffer /
> __UnsizedRWStructuredBuffer / RasterizerOrderedStructuredBuffer; `reproduced` label applied.
> Filed from the #15078 postmortem re-verification; no triage/fixer chain (self-echo rule), resumes
> on maintainer ask or operator go.
> [record](15251-float-index-write-lvalue-rejected.md)

> **🆕 #15076 (TRIAGED + PARKED 12-12):** generic inference E30439 — `StructuredBuffer<uint>`
> → `__UnsizedStructuredBuffer<T>` param: the sized→unsized bridge is an `__implicit_conversion`
> ctor (hlsl.meta.slang:6701-6705), not a subtype witness, and `TryUnifyTypes` never consults
> implicit ctors (TODO at slang-check-overload.cpp:3026-3036). Fix = Approach A: ctor-driven
> unification hint in `TryUnifyTypes` (~80-150 lines, fixes the class incl.
> `__UnsizedByteAddressBuffer`); B = targeted pair hint (~40-60). bug/medium/frontend/P2;
> reproduced on master `2fe4b3bdc`; triage comment 7640032988 posted. Parked event-driven —
> wakes on a maintainer fix request → live triager session owns the handoff.
> [record](15076-unsized-buffer-generic-inference.md) ·
> [triage memo](triage-memos/triage-15076.md)

> **🆕 #15075 (TRIAGED + PARKED 12-12):** `-reflection-json`/front-end TypeLayout ignores the
> explicit `ScalarDataLayout` arg on `RWStructuredBuffer<S, L>` while SPIR-V emit honors it —
> `createStructuredBufferTypeLayout` (slang-type-layout.cpp:4547) → `getStructuredBufferRules`
> never takes the buffer type (GLSL impl :2164-2175 returns std430 unconditionally); the
> `ConstantBuffer` path (:2039-2078) is the working pattern. Fix = Approach A (~60-80 non-test
> lines): thread the container type through the 9 rules-family impls + a `getLayoutType()`
> accessor; also fixes `StructuredBuffer<T, L>`. bug/medium/reflection/P2; `reproduced` +
> Issue Type Bug applied; triage comment 7639686160 posted with bot-fix invite. NOT a dupe of
> #13904/#13190/#13188 (same family theme: front-end layout lags IR emit on explicit layouts).
> Parked event-driven — wakes on a maintainer fix request → live triager session owns the
> handoff. [record](15075-reflection-json-scalar-layout.md) ·
> [triage memo](triage-memos/triage-15075.md)

> **🆕 #14833 (TERMINAL 12-11):** SCCP uint64→float signed misfold (maintainer-filed, our
> draft #14836 superseded unmerged) — FIXED by merged #15061 (source-typed SCCP-local read,
> no new MathIntOps API); issue auto-closed. `fix/issue-14833` branch on origin still carries
> the 27-slot cast-folding test if coverage is ever wanted. No re-dispatch on 14833/14836/15061.
> [record](14833-sccp-uint64-to-float.md)

> **🆕 #15068 (TRIAGED + PARKED 12-11):** docs gap CONFIRMED on master 3ece8c489 — wave
> intrinsics and SV_ClipDistance support landed H2 2026 but 4 doc spots still say unsupported
> (a2-03-wgsl-target-specific.md:20,76; target-compatibility.md:20,22; wave-intrinsics.md:3,30).
> Recommended fix = Approach A: one docs-only PR, ~20 lines / 3 files, preserving the
> still-unsupported limits (WGSL cull/vote/ballot/WaveMatch, Metal clip, CPU wave, vector
> clip/cull in-flight #13939/#13940/#15004). Triage comment 7631657607 posted; parked on the
> issue awaiting a maintainer fix request → live triager session owns the handoff.
> [record](15068-wave-intrinsics-clipdistance-guide.md)

> **🆕 #15067 (TRIAGED + PARKED 12-11):** WGSL emit — a struct with varying semantics
> (`POSITION`/`NORMAL`) as a `StructuredBuffer` element type gets a std430 physical copy whose
> fields keep `IRSemanticDecoration` (buffer lowering REUSES the original `IRStructKey`,
> slang-ir-lower-buffer-element-type.cpp:836), and `emitSemanticsPrefixImpl`
> (slang-emit-wgsl.cpp:325) writes `@location(0)` on both — invalid WGSL twice (no `@location`
> on storage structs + duplicate location). bug/medium/WGSL-emit/P2; NOT a dup of #10802 and
> open PR #11638 fixes neither aspect. Recommended fix = Approach A: gate `@location` off for
> `IRPhysicalTypeDecoration` structs (pattern pre-exists at :350), ~15 lines + tests/wgsl
> regression. Reproduced on master 6f9e1beb7; triage comment 7630320234 posted with `bot-fix`
> instructions; parked event-driven. On fix request → live triager session owns the handoff.
> [record](15067-wgsl-storage-struct-location.md)

> **🆕 #15064 (FILED-ONLY 12-11, TOT-scan find):** new `Nightly Slang Options` workflow
> (PR #15001, jkwak-work, merged 12-11 00:00:49Z, self-approved) failed its FIRST
> scheduled run (48727871310, 06:23Z, head `4c3000c4`) — 101/170 legs red across ALL 8
> forced-option families (`-g0..-g3`, `-O2/-O3`, `-minimum-slang-optimization`,
> `-disable-non-essential-validations`); `-O0/-O1` and sm80 pass. No green baseline ever
> existed → NOT a master regression. Two classes: (1) per-option skip-list gaps
> (test/option incompatibilities — debug-info FileCheck, LOWER-NEXT adjacency, etc.);
> (2) possible genuine latent bug — `tests/hlsl-intrinsic/scalar-int64.slang (cpu)`
> -O2/-O3 hash mismatch `FB81B54E`→`45826FC6`, retry-reproduced, needs local repro before
> a split-off issue. Bot-filed as #15064 (no labels/mentions); skip-list authoring is the
> workflow author's natural first move; fixer GO held with the operator. Future scans:
> this workflow's reds classify under #15064 until the skip lists land.
> [record](15064-nightly-slang-options-first-run-red.md)

> **🆕 #15161 (FILED-ONLY 12-15, release-CI find, release-blocking):** Release run
> 49424839371 — 6 native package legs fail CPack `file(INSTALL ... gfx.slang)` (only
> package-wasm green). Cause: #15151 (jkwak-work, self-merged 22:38Z zero reviews) added
> `SLANG_ENABLE_TESTS=OFF` to release.yml, but `copy-gfx-slang-modules` (sole producer of
> `bin/gfx.slang`/`slang.slang`) is non-ALL and wired only via `add_dependencies(slang-test …)`
> in the tests block (tools/CMakeLists.txt:296), while the install rule (:231) stays active —
> contradicting the "even if slang-test is not built" comment at :215. Bot-filed 01:38Z with
> verification in the body (labels regression+reproduced); 04:00Z TOT scan independently
> confirmed via CMake trace. Fix is maintainer-side in tools/CMakeLists.txt (ALL target or
> install from source dir), NOT release.yml; fix-routing ask pending with the operator; red
> Release nightlies until it lands. Future scans: classify Release package-leg CPack
> gfx/slang-module reds under #15161 until it closes.
> [record](15161-release-cpack-gfx-modules-tot.md)

> **🆕 #15063 (FILED-ONLY 12-11):** GLSL: `Sampler2DShadow.Gather`/`GatherRed`/… emits the
> gather **component** argument in the `textureGather` **refZ** slot — plain forms silently
> become compare-gathers against refZ=0.0 (`OpImageDrefGather %float_0`); offset forms
> hard-rejected by glslang (shadow overloads put refZ before the offset). `GatherCmp` is
> correct. Bot-filed by the PR #12602 review chain (same defect class as #12589, Metal arm
> in #12602); verified at master ea72807df. Sites: hlsl.meta.slang:4662/4748/4807 (combined
> overloads' GLSL arms take the component unconditionally, no `isShadow` gate); generated
> `Gather*` glsl/spirv arm calls `__texture_gather(this, location, 0)` (:5098). No triage
> dispatch — own Terminal filing. Fix go-ahead is operator/maintainer's; natural owner =
> whoever lands #12602. [record](15063-glsl-shadow-gather-refz-slot.md)

> **🆕 #15060 (TRIAGED + PARKED 12-11):** IR constant folding rounds int64→float and
> double→half (also bf16/E4M3/E5M2) TWICE — folded value can be 1 ULP off runtime.
> skiminki-nv (MEMBER, self-assigned); sub-issue of #14481. Reproduced verbatim on master
> ea72807df (vk+cuda): folded 0x5D800000/0x3C00 vs runtime 0x5D800001/0x3C01. Root cause:
> SCCP evalCast (slang-ir-sccp.cpp:522-527) widens int64→double then getFloatValue
> (slang-ir.cpp:2567-2600) narrows; double→narrow hops through `(float)`. One getFloatValue
> fix covers folds AND narrow-type literals (lower-to-ir.cpp:6699). bug/medium/IR SCCP/P2;
> `reproduced` + Type Bug applied. Recommended fix (Approach A, ~100-150 lines): single-
> rounding helpers (round-to-odd intermediate) in slang-math-int-ops + slang-math, wired
> into both fold sites. ⚠ Coordinate with #14833's fix PR #14836 (DRAFT) — same evalCast
> lines. Parked — wakes on a maintainer fix request.
> [record](15060-ir-const-fold-double-rounding.md) ·
> [triage memo](triage-memos/triage-15060.md) (solution brief ready to forward to slang-fixer
> on a fix request)

> **🆕 #15056 (TRIAGED + PARKED 12-11):** SPIR-V: 2D arrays of resources lose
> descriptor bindings — ParameterBlock variant = uninitialized Function-scope
> pointer array (passes spirv-val, silent runtime miscompile); global variant =
> Uniform array of pointers (FAILS spirv-val). skallweitNV (RTG pre-set);
> `reproduced` applied, all 3 variants verbatim on master ebe6eec94. Root cause:
> `processGlobalParam` (slang-ir-spirv-legalize.cpp:510) unwraps exactly ONE
> array level (:523-529) → structured-buffer leaf branch (:627) never fires for
> array<array<SB>> → no Block lowering, addr-space falls to Private/Uniform,
> binding dropped; blanket rewrite (:2996-3030) leaves 2D ptr array. 1D works
> only because one unwrap lands on the leaf. bug/high (silent miscompile)/
> target-emit SPIR-V/P2; NOT a regression (in-tree note
> tests/cross-compile/func-resource-param-array.slang:21-29); no dupe (related
> #9062, #4472). **REVISED 12-24 (g-whiz cmt 8014601166, verified by triager —
> delta cmt 8014712968):** scope WIDENED (ND arrays of buffers AND textures AND
> ConstantBuffers miscompile; #4472's assert now silently defused into invalid
> SPIR-V); re-wrap WITHDRAWN (Vulkan VUID 06807 caps arrays around Block/opaque
> at ONE level) → recommended fix is now the FLATTEN path (former Approach B,
> csyonghe's #4472 suggestion): ND→1D + combined linear indices, SPIR-V-scoped,
> all resource kinds, ~100-200 lines, likely 2-step stack. Triage cmts 7621424440
> + 8014712968. Parked — wakes on a maintainer fix request.
> [record](15056-spirv-2d-resource-array-bindings.md) ·
> [triage memo](triage-memos/triage-15056.md) (solution brief ready to forward to slang-fixer
> on a fix request)

> **🆕 #15050 (TRIAGED + PARKED 12-11):** empty struct as `ReportHit` hit attributes
> aborts HLSL/DXIL codegen — `slang-intrinsic-expand.cpp(376)` argIndex assert
> (E99997); SPIR-V OK, non-empty struct OK. skallweitNV (RTG pre-set). Repro
> CONFIRMED on master ebe6eec94 (Debug slangc; DXIL untestable in container,
> shares HLSL path). Root cause confirmed: `legalizeD3DCall` ReportHit arm
> (slang-ir-ray-tracing-legalize.cpp:437-452) skips the empty-struct dummy
> substitution CallShader/TraceRay got in #12723/#13256 → `legalizeCall` drops
> the attr arg → `ReportHit($0,$1,$2)` indexes $2 of a 2-arg call. Empty-payload
> family: #12718/#12731/#13106; #8837 (different error); #13654/#12529 share the
> assert but are NOT dupes. bug/high/IR ray-tracing legalize + target-emit
> HLSL-DXIL/P2 (dummy-field workaround). Not a regression (2026.23.1 affected).
> Recommended fix (Approach A, ~15-30 lines + test
> `tests/vkray/report-hit-empty-attributes.slang`): mirror the CallShader
> dummy substitution in the ReportHit arm; fixer to also check CUDA
> (`ReportHitOptix`). **12-14: scope widened then plan DELIVERED** — jhelferty-nv
> (MEMBER, relaying Tess) asked for a coherent plan for empty types with builtins
> generally (comment 7709466464); triager posted the design plan (comment 7709693957,
> verified): elision stays load-bearing, broken assumption = positional consumers
> untold of load-bearing builtin ABI slots; verified non-RT impact (DispatchMesh,
> work-graphs, Khronos ReportHit, HitObject Make*/GetAttributes). Staged plan: D4
> diagnostics + D1 per-slot dummies now → D2 declarative ABI-slot marker (recommended
> medium-term) → D3 preserve-empties parked. Parked on maintainer direction D2 vs D1;
> no bot-fix label — no fix chain.
> [record](15050-reporthit-empty-attributes.md) ·
> [triage memo](triage-memos/triage-15050.md) ·
> [plan memo](plan-memos/plan-15050.md)

> **🆕 #15051 (TRIAGED + PARKED 12-11):** `HitObject.GetRayDesc()` is NVAPI-only on
> HLSL/DXIL (`case hlsl_nvapi:`); `ser_hlsl_native` implies `hlsl` but nothing implies
> `hlsl_nvapi`, so the __target_switch never matches — E41011 on sm_6_9/6.10 even with
> `-capability ser_hlsl_native` (unlike #14988). skallweitNV (Type=Bug + RTG pre-set,
> untouched); `reproduced` applied. Reproduced verbatim on master v2026.24-3-gebe6eec94
> in all 3 failing configs; nvapi control compiles. Recommended fix (Approach A,
> ~10-40 lines + test): `[require(hlsl, ser_dxr_raygen_closesthit_miss)]` + `case hlsl:`
> composing RayDesc from the 4 existing native accessors; pitfall documented —
> capability-join conflict (hlsl.meta.slang:25437-25446) may force require-free
> __intrinsic_asm wrappers (__InvokeHLSL_DXR precedent). bug/medium/target-emit (HLSL)
> stdlib/P2. Triage cmt 7618592020. Parked — wakes on a
> maintainer fix request.
> [record](15051-hitobject-getraydesc-native-dxr.md) ·
> [triage memo](triage-memos/triage-15051.md) (solution brief ready to forward to slang-fixer
> on a fix request)

> **🆕 #15048 (TRIAGED + PARKED 12-11):** any `HitObject` use on HLSL/DXIL forces a
> `hlsl_nvapi` E41012 "profile implicitly upgraded" warning even when the native DXR
> path (`ser_hlsl_native`, SM 6.9) is used and the emitted HLSL is pure `dx::HitObject`
> (zero NVAPI). skallweitNV (RTG + Type=Bug pre-set); `reproduced` applied. Reproduced
> verbatim on master 986e2f3d8. Root cause (probe-verified, 2 rounds): abstract `ser`
> (capdef:1442) disjunction union-flattens into one atomSet (slang-capability.cpp:~519);
> the whole hlsl family shares ONE base-target capability bucket and stacked `[require]`s
> union within it — cannot express "hlsl_nvapi+ser_nvapi XOR hlsl+ser_dxr". Warning is
> benign (codegen/`__target_switch` unaffected). Same root family as #11997, sibling of
> #14988. Solution space: A (recommended) sibling-branch filtering in E41012 added-atom
> computation (~60-100 LOC, #9777 precedent); B disjunction-preserving CapabilitySet
> (systemic, #11997); C meta-file require re-gating RULED OUT (probes). bug/medium/
> frontend (capability inference)/P2. Triage cmt 7614687225 (PATCHed in place to the
> refined analysis 12-11 08:32Z). Parked — wakes on a
> maintainer fix request.
> [record](15048-hitobject-hlsl-nvapi-e41012.md) ·
> [triage memo](triage-memos/triage-15048.md) (solution brief ready to forward to slang-fixer
> on a fix request)

> **🆕 #15041 (DRAFT PR #15140 OPEN 12-14):** 73 decls in `source/slang/glsl.meta.slang`
> spell `GLSL_EXT_buffer_reference_uvec2` (one letter too many); emitted verbatim
> into `#extension`, glslang rejects it; slangc exits 0 without
> `-validate-with-downstream-compiler`. Typo since PR #9230, not a regression.
> bug/medium/target-emit GLSL/P2, Type=Bug, `reproduced`. Fix = mechanical rename
> (73 sites, one file). jkwak-work downstream-validation family (siblings
> #15021–#15028, #15040, #15042); marker tests glsl-rayGen.slang +
> ser-ext-all-functions.slang. Triage cmt 7607574779. jkwak-work added `bot-fix`
> 12-11 → handoff → fixer; draft PR [#15140](https://github.com/shader-slang/slang/pull/15140)
> (head 7a4297fd9) passed peer review APPROVE_WITH_NITS 12-14 (nits applied; rename +
> reorderThreadEXT spellings; SER tests re-pinned) — awaiting human review; ready-flip
> pending, weekly list.
> [record](15041-glsl-ext-buffer-reference-uvec2-typo.md) ·
> [triage memo](triage-memos/triage-15041.md)

> **🆕 #15042 (TRIAGED + PARKED 12-11):** `-lang glsl` emits a `hitObjectAttributeNV`
> miss-shader variable as `hitObjectAttributeEXT` but never emits
> `#extension GL_EXT_shader_invocation_reorder`; bundled glslang only scans the keyword
> when the extension is on (Scan.cpp:1966-70) → "unexpected VEC4". Reproduced on master
> 2c6681125; not a #11343 regression; explicit `-capability` can't help
> (`trackGLSLTargetCaps` ignores SER GLSL atoms). bug/medium/target-emit GLSL/P2,
> `reproduced` + Type=Bug. Recommended fix (~15-25 lines): require the extension at the
> two emit sites (slang-emit-glsl.cpp:4069-77, :3729-43), mirroring the `pervertexEXT`
> branch at :4036. jkwak-work downstream-validation family; dedup vs sibling #15041.
> Marker test `tests/glsl-intrinsic/raytracing/glsl-rayMiss.slang`. Triage cmt
> 7607617741. Parked — wakes on a
> maintainer fix request.
> [record](15042-glsl-hitobjectattribute-ext.md) ·
> [triage memo](triage-memos/triage-15042.md)

> **#15040 (TRIAGED + PARKED 12-11):** GLSL buffer-block memory qualifiers
> (`volatile`/`restrict`/`coherent`) emitted twice — before `layout(...)` and before
> `buffer` — glslang rejects "replicated qualifiers". jkwak-work, downstream-validation
> family (siblings #15021–#15028). Reproduced on master 2c6681125; IR correct, pure
> emission bug: dup write at slang-emit-glsl.cpp:468 (`emitSSBOHeader`) after
> emitGlobalParam already wrote them — recommended fix deletes the second write
> (1-line + un-mark tests/glsl/ssboMemoryQualifier.slang + ssboMemberMemoryQualifier.slang).
> bug/medium/target-emit GLSL/P2. Triage cmt 7607588058 (verified). Parked — wakes on
> a maintainer fix request. [record](15040-glsl-buffer-qualifier-duplication.md) ·
> [triage memo](triage-memos/triage-15040.md)

> **#15033 (TRIAGED + PARKED 12-11):** slangd LSP bug bundle (12 items — stale header
> analysis, dropped warnings, wrong diagnostic anchor, field colors, oversized
> tokens, Find Usages in `__init`, `if (let ...)` Go-to-Decl, column shifts across
> imports, autodiff hover, Doxygen margins, `_clang-format` filename, formatter
> errors dropped) from external contributor machinemaslo, who offers to work on
> fixes. All 12 code-confirmed with file:line root causes; 8 are ~1-40-line fixes;
> Find Usages = unimplemented feature (#6335/#13216). bug/medium/language-server/P2,
> Type=Bug, `reproduced` not applied (no runtime LSP repro). Triage comment posted
> with per-item pointers + bot-fix path. Parked — wakes on a maintainer fix request.
> [record](15033-lsp-jetbrains-plugin-bugs.md) ·
> [triage memo](triage-memos/triage-15033.md)

> **🆕 #15024 (TRIAGED + PARKED 12-10):** never-written local `Sampler2D` passed to a
> `[noinline]` function — GLSL passes undeclared `combined_1` at the call site (glslang
> rejects; slangc exits 0 without `-validate-with-downstream-compiler`). Root cause: GLSL
> fold policy `Always` for `IRResourceTypeBase` (slang-emit-c-like.cpp:1686-1691) folds the
> `LoadFromUninitializedMemory` before the `IRUndefined` guard (:1793) runs, so its
> declaration is never emitted; no legal GLSL spelling of a local opaque var exists.
> Reproduced on master 2c614dec6. bug/medium/target-emit GLSL/P2, `reproduced` label.
> Recommended fix (~40-90 lines): run `eliminateUndefinedOpaqueHandles` for GLSL too —
> ungate at slang-emit.cpp:2847-2852 (SPIR-V precedent #14342). Same downstream-validation
> WIP family as #15021/#15022/#15027/#15028 (jkwak-work, self-assigned — not a stand-down).
> `tests/ir/undefined-combined-texture-sampler-whole-value.slang` loses its
> `no-downstream-validation` marker on fix. Parked — wakes on a maintainer fix request.
> Triage cmt 7602497728.
> [record](15024-glsl-undefined-combined-sampler.md) ·
> [triage memo](triage-memos/triage-15024.md)

> **🆕 #15022 (TRIAGED + PARKED 12-10):** GLSL domain shader emits per-vertex
> inputs as arrays sized by the `OutputPatch` count (`in vec3 patch_pos_0[3];`);
> glslang requires unsized or `gl_MaxPatchVertices`. No `layout(triangles) in;`
> either (next error). Reproduced verbatim on master 2c614dec6; SPIR-V clean.
> Hull shaders share the same-class latent gap. Recommended fix = 2-PR stack:
> PR1 ~15-30 lines (GLSL-gated unsized array in `legalizePatchParam`,
> slang-ir-glsl-legalize.cpp:3311-3338 — pass shared with SPIR-V, must gate),
> PR2 ~80-120 lines (Stage::Hull/Domain arms in `emitEntryPointAttributesImpl`,
> slang-emit-glsl.cpp:1534-1799). bug/medium/target-emit (GLSL)/P2, Type=Bug.
> Author jkwak-work. Parked — wakes on a maintainer fix request (event-driven,
> no timer).
> [record](15022-glsl-domain-patch-input-array-size.md) ·
> [triage memo](triage-memos/triage-15022.md)

> **🆕 #15027 (TRIAGED + PARKED 12-10):** GLSL mesh shader — the standalone
> layout lines (`max_vertices`/`max_primitives`/`topology out;`) are emitted
> just before `main` (slang-emit-glsl.cpp:1752-1771), AFTER helper functions
> writing `gl_PrimitiveTriangleIndicesEXT`; glslang gates that builtin on the
> topology declaration and rejects. slangc exits 0 without
> `-validate-with-downstream-compiler`. Reproduced on master 2c614dec6.
> bug/medium/target-emit GLSL/P2, `reproduced` + Type=Bug. Recommended fix
> (~30-50 emitter lines + regen 7 mesh .glsl expected files): record the 3
> layout lines in the Stage::Mesh arm, flush from a new
> `GLSLSourceEmitter::emitPreModuleImpl` override — the prepend flow
> (slang-emit.cpp:3289-3345) already hoists `#extension` lines the same way.
> Blocks jkwak-work's GLSL downstream-validation WIP (gh-9918). Author
> jkwak-work. Parked — wakes on a maintainer fix request.
> [record](15027-glsl-mesh-layout-order.md) ·
> [triage memo](triage-memos/triage-15027.md)

> **🆕 #15028 (TRIAGED + PARKED 12-10):** fragment-stage `SV_InstanceID` → GLSL
> emits `gl_InstanceIndex - gl_BaseInstance` (vertex-only builtins; glslang
> rejects FS) while SPIR-V demotes to `Location`+`Flat`. Root cause:
> fragment-stage demotion in `createSimpleGLSLGlobalVarying`
> (slang-ir-glsl-legalize.cpp:1576) is gated `isSPIRV(target)` since #7150.
> Recommended fix (~5-15 lines): extend that demotion to the GLSL target;
> `tests/bugs/gh-3087.slang` GLSL checkline flips to flat varying. bug/medium/
> target-emit (GLSL)/P2, `reproduced` + Type=Bug. Author jkwak-work. Parked —
> wakes on a maintainer fix request (event-driven, no timer).
> [record](15028-glsl-sv-instanceid-pixel.md) ·
> [triage memo](triage-memos/triage-15028.md)

> **🆕 #15021 (TRIAGED + PARKED 12-10):** GLSL hull patch-constant function keeps
> its struct return type after legalization rewrote `return <struct>` into
> gl_TessLevel* stores + bare `return;` — glslang rejects (non-void must return
> a value); slangc exits 0 without `-validate-with-downstream-compiler`.
> Reproduced on master 2026.13.1-50-g3649fb982. bug/medium/target-emit GLSL/P2,
> `reproduced` + Type=Bug. Root cause: single-arg `fixUpFuncType(constantFunc)`
> at slang-ir-glsl-legalize.cpp:1475 re-bakes the stale result type; call site
> (:1427) already void. Recommended fix ~1 line: pass `builder.getVoidType()`
> (mirrors :1431). Author jkwak-work. Parked — wakes on a maintainer fix
> request.
> [record](15021-glsl-hull-patch-constant-bare-return.md) ·
> [triage memo](triage-memos/triage-15021.md)

> **#15025 (TRIAGED + PARKED 12-10):** glsl target emits a `static const` array
> whose initializer uses a specialization constant as a global `const` array —
> glslang rejects non-constant global const initializers. Reproduced on master
> 2c614dec6; bug/medium/target-emit GLSL/P3. Reaches emit via merged #14300's
> spec-const E31226 exemption. Duplicate-family: bot-filed GLSL twin #14291
> (held filed-only), SPIR-V side #14279 (open fix PR #14293). Recommended fix:
> GLSL `GlobalInstInliningContext` hook mirroring WGSL's (PR #14285), ~50-100
> lines + tests. Author jkwak-work. Parked — wakes on a maintainer fix request.
> [record](15025-glsl-static-const-spec-array.md) ·
> [triage memo](triage-memos/triage-15025.md)

> **🆕 #15015 (TRIAGED + PARKED 12-10):** on SPIR-V, `GetDimensions` stride
> disagrees with the buffer's own `ArrayStride` decoration — stride read from
> an unkeyed per-rule SizeAndAlignment cache on the shared element type
> (last-query-wins, order-dependent; Natural 12 vs Std430 16 for float3) vs
> ArrayStride's explicit stamped stride operand. BOTH variants reproduced on
> master 2c614dec6: Consume<float3> reports 12 vs ArrayStride 16;
> ScalarDataLayout<float3> reports 16 vs ArrayStride 12. Recommended fix
> (~5-15 lines + test): emitter uses existing `getArrayElementStrideValue`
> (prefers explicit stride operand) — single source of truth with
> ArrayStride. Same ambiguity precedent as #10964 (member Offset);
> keyed lookup exists but unused here. bug/high/SPIR-V emit/P2,
> `reproduced` + Type=Bug, triage cmt 7601583465. Author pdeayton-nv
> self-assigned (not a stand-down). Parked — wakes on a maintainer fix
> request. Scalar-only repro prints 12/12 (order-dependent); needs the
> two-buffer file.
> [record](15015-getdimensions-stride.md) ·
> [triage memo](triage-memos/triage-15015.md)

> **🆕 #15013 (TRIAGED + PARKED 12-10):** `-O1` (DEFAULT) SPIR-V fully inlines a
> 15-deep undecorated call tree and leaves 32,768 `sin` in dead blocks (2.11 MB,
> ~1.02 s) though the `enabled` guard is literal `false` at the top call;
> `-O2`/`-O3`/`-DPRUNE_DEAD_PATH` clean. Root cause is NOT Slang IR (no
> interprocedural const-prop, no general inliner — call tree survives to emission);
> it's the spirv-opt DEFAULT pass list (slang-glslang.cpp:338-395): DeadBranchElim
> (:367) runs BEFORE InlineExhaustive (:370), nothing prunes after CCP (:379);
> HIGH/MAXIMAL already run DBE after CCP (:495/:498). Verified by pass-sequence
> replay + `--eliminate-dead-branches` after `--ccp` (0 sins, 11.5 KB). Reproduced
> on master 2c614dec6; enhancement(compile-quality bug impact)/high/target-emit
> SPIR-V (spirv-opt pass list)/P2, `reproduced` + Type=Bug. Recommended Approach A:
> add CreateDeadBranchElimPass after CreateCCPPass (:379), ~2 lines + test;
> Approach B (titular constant-arg specialization, slang-ir-specialize-function-call.cpp)
> overlaps #13994 SCCP overhaul — coordinate. Related #14752, #15014; overlapping
> -O1 fix surface with same-day #15012 — check both if a fix is requested. Parked —
> wakes on a maintainer fix request. Triage cmt 7601577872.
> [record](15013-specialization-constant-call-args.md) ·
> [triage memo](triage-memos/triage-15013.md)

> **🆕 #15005 (TRIAGED + PARKED 12-10):** passing a never-written `static
> ByteAddressBuffer` to a helper retypes the SHARED hash-consed BAB type
> module-wide to `StructuredBuffer<float>` — `gIndices.Load<uint3>` keeps a
> v3uint `OpAccessChain` into a float-element base (spirv-val fails; exit 0
> with silently inconsistent SPIR-V without validation). Mechanism: undef
> `static` global → `isParamSuitableForSpecialization`
> (slang-ir-specialize-function-call.cpp:21) lacks an `IRUndefined` case →
> call not specialized → byte-address-legalize `IRParam` case
> `replaceUsesWith` on the shared type (slang-ir-byte-address-legalize.cpp:1512).
> Reproduced on master 2c614dec6 (includes #14654; same class as fixed #14652,
> distinct trigger); bug/high/IR byte-address legalization + SPIR-V emit/P2,
> `reproduced` + Type=Bug, triage cmt 7601368366. Recommended fix (~<100
> lines): (a) accept `IRUndefined` in call specialization + (b) `IRUndefined`
> leaf in `getEquivalentStructuredBuffer` (:1400) — (b) also fixes an adjacent
> inlined-load emit crash. Assigned jhelferty-nv (not a stand-down). Parked —
> wakes on a maintainer fix request.
> [record](15005-uninitialized-bab-corrupts-load.md) ·
> [triage memo](triage-memos/triage-15005.md)

> **🆕 #15012 (TRIAGED + PARKED 12-10):** local struct `options.enabled = false` (partial
> field store) never folds at `-O1`, so spirv-opt's DEFAULT preset inline-expands the guarded
> dead call tree — 32,768 sins / 2.12 MB / 1.21 s; `-DPRUNE_DEAD_PATH`/`-O2`/`-O3` clean.
> Root cause: constructSSA partial-store promotion gap (slang-ir-ssa.cpp:497-597, gap
> self-documented :522-529); recommended Approach A — scalarize partial stores there
> (root cause, all targets). Reproduced on master 2c614dec6; bug/medium/IR SSA+SCCP/P2,
> `reproduced` + Type=Bug; not a dup (related #14752, #12787 — and same-day #15014 with a
> different reproducer shape but overlapping -O1 spirv-opt fix surface; check both if a
> fix is requested). Parked — wakes on a maintainer fix request. Triage cmt 7601395417.
> [record](15012-constant-propagation-field-stores.md) ·
> [triage memo](triage-memos/triage-15012.md)

> **🆕 #15003 (TRIAGED + PARKED 12-10):** init-less file-scope `static uint value;` emits
> `OpVariable %_ptr_Private_uint Private` with NO Initializer operand (undefined read; DXC
> zero-inits). Not HLSL-specific (pure-Slang repro too); HLSL/GLSL/WGSL targets safe via
> target-language zero-init; Metal/CUDA/C++ share the shape via KernelContext demotion.
> Reproduced on master 2c614dec6; bug/high/target-emit (SPIR-V)/P2, `reproduced` + Type=Bug.
> Recommended fix (A): SPIR-V emitter passes `OpConstantNull` Initializer for init-less
> Private globals (slang-emit-spirv.cpp:4087, ~10-20 lines + test; never zero-init
> Workgroup/groupshared); producer-side uniform fix (B) anchored on design #13137. Parked —
> wakes on a maintainer fix request. [record](15003-file-scope-static-zero-init.md) ·
> [triage memo](triage-memos/triage-15003.md) (solution brief ready to forward to slang-fixer
> on a fix request)

> **#15002 (TRIAGED → TERMINAL 12-12):** local `Texture2D t[2]` element-wise stores + constant-index
> reads → E56004. Parked triage chain; **pdeayton-nv self-fixed via PR #15069** (merged 00:53:23Z,
> issue closed). No fixer chain started; postmortem saved.
> [record](15002-local-texture-array-e56004.md) · [triage memo](triage-memos/triage-15002.md)

> **🆕 #15014 (TRIAGED + PARKED 12-10):** dead call tree guarded by a struct field that is false on
> every return path of `configure` is not pruned — `-O1` SPIR-V carries 32,768 sins / 2.13 MB /
> 3.3 s (pruned-source variant: 0 / 16.9 KB / 0.35 s); `-O2`/`-O3` output clean but compile time
> unchanged. Two-layer root cause: (1) Slang SCCP is intra-procedural — call results hard-coded
> `Any` (slang-ir-sccp.cpp:1242), no constant-return propagation; (2) the hand-tuned `-O1`
> spirv-opt preset (slang-glslang.cpp:366-390) runs DeadBranchElim only before InlineExhaustive
> and lacks SSARewrite, so the inlined dead tree (64×512) never cleans up. Reproduced on master
> 2c614dec6; bug/medium/target-emit+IR optimizer/P2, `reproduced` + Type=Bug; not a dup (related
> #14752, #15011). Recommended fix: Approach A — append LocalMultiStoreElim+DeadBranchElim+ADCE to
> the `-O1` preset (proven by `-Xspirv-opt` replay; <20 lines). Approach B (the title's ask) is
> interprocedural constant-return analysis in Slang IR (>100 lines) — confirm direction with the
> maintainer. Parked — wakes on a maintainer fix request. Triage cmt 7601326436.
> [record](15014-constant-returned-fields-propagation.md) ·
> [triage memo](triage-memos/triage-15014.md)

> **🆕 #15019 (TRIAGED + PARKED 12-10):** HLSL runtime shift counts emitted without the DXC
> mask — raw `OpShiftLeftLogical`/`OpShiftRightLogical` with the loaded count (poison ≥ 32;
> DXC emits `& 31`). No HLSL-vs-Slang distinction in the pipeline (builtin fast path → raw
> `kIROp_Lsh/Rsh`); `.slang`/GLSL equally unmasked; masking exists only in the interpreter VM
> (out-of-range deliberately target-defined per #9374). Reproduced on master 2c614dec6;
> bug/high/frontend-IR/P2, `reproduced` + Type=Bug. Recommended fix: mask
> `& (elemBitWidth-1)` at lowering, gated on HLSL source mode — the gating is the maintainer
> decision (unconditional mask would settle #9374 by fiat). Parked — wakes on a maintainer
> fix request. Triage cmt 7601327417. [record](15019-hlsl-shift-count-mask.md) ·
> [triage memo](triage-memos/triage-15019.md) (solution brief ready to forward to slang-fixer
> on a fix request)

> **#15009 (TRIAGED → TERMINAL 12-12):** mesh shader swizzle store into `float3 SV_Position` ICE.
> Parked triage chain; **pdeayton-nv self-fixed via PR #15032** (merged 00:48:00Z, issue closed).
> No fixer chain started; postmortem saved. The #14939 sequencing note is moot here.
> [record](15009-mesh-svposition-swizzle-store-crash.md) · [triage memo](triage-memos/triage-15009.md)

> **🆕 #15011 (TRIAGED + PARKED 12-10):** one `if` selecting several textures+samplers → SPIR-V
> emits a call site per resource COMBINATION (2^N): repro at -O0 = 15 same-condition
> `OpBranchConditional` + 16 `OpFunctionCall` (2 reachable). Root cause inside
> `specializeResourceSelections`: `emitConsumer` (slang-ir-specialize-resource-selections.cpp:1435)
> recurses per independently-selected argument → Cartesian product; the blowup is documented in a
> code comment and "no cap on combinations" is a header-declared non-goal; correlation handling
> exists only for IRSelect constant-arm pairs (:1466-1480), block-param selections retain no origin
> condition. Reproduced verbatim on ToT; bug/high/IR/P2, not a dup; triage cmt 7601288313,
> `reproduced` + Type=Bug applied. Recommended fix: Approach A —
> correlation-aware joint dispatch (track origin branch condition per selection in analysis; group
> same-condition args under one branch). Workaround: move the call into each `if` arm. Parked —
> wakes on a maintainer fix request. [record](15011-spirv-resource-selection-call-explosion.md) ·
> [triage memo](triage-memos/triage-15011.md)

> **🆕 #15018 (TRIAGED + PARKED 12-10):** SPIR-V `-g2` debug info — every function parameter's
> `DebugLocalVariable` gets the function NAME's line/col (locals are correct). Two-link root cause:
> lowering never calls `maybeAddDebugLocationDecoration` for function params
> (slang-lower-to-ir.cpp:~14228), and insertDebugValueStore hardcodes funcDebugLoc for every param
> (slang-ir-insert-debug-value-store.cpp:168-174). Reproduced on master 2c614dec6; bug/medium/
> IR debug info→SPIR-V emit/P2, `reproduced` label. Recommended fix: Approach A — stamp per-param
> decoration at lowering + pass prefers it (~15 lines + 1 test). Side: entry-point `pos` same bug;
> resource params get no DebugVar (separate). Parked — wakes on a maintainer fix request.
> Triage cmt 7601254551. [record](15018-spirv-debug-param-locations.md) ·
> [triage memo](triage-memos/triage-15018.md)

> **🆕 #15000 (TRIAGED + PARKED 12-10):** Metal E99999 — a `Conditional<T,false>` field in a vertex
> output struct: `MapStructToFlatStruct::_emitCopy` (slang-ir-legalize-varying-params.cpp:3618-3660,
> rewritten by #14810) stores the void-typed leaf; `cleanUpVoidType` drops the field but keeps the
> store → `store(Ptr<Void>, void_constant)` hits the Metal emitter's missing `kIROp_VoidLit` → E99999.
> #14810 exposed the latent bug (pre-#14810 the store was mistyped, silently invalid). Reproduced on
> master 2c614dec6; bug/medium/target-emit+varying-legalization/P1, regression+reproduced labels.
> Recommended fix: skip void-typed leaf fields in `_emitCopy`/`_flattenNestedStructs` (~10 lines +
> test); hardening = drop void stores in cleanUpVoidType; emitter VoidLit arm rejected as band-aid.
> Parked — wakes on a maintainer fix request. Triage cmt 7600466947.
> [record](15000-metal-conditional-false-vertex-output.md) · [triage memo](triage-memos/triage-15000.md)
> (solution brief ready to forward to slang-fixer on a fix request)

> **🆕 #14995 (TRIAGED + PARKED 12-10):** `FunctionReflection::specializeWithArgTypes` returns null
> for a generic `groupshared`/`const groupshared` param given reflected interface type metadata.
> Reproduced on master, 9/9 matrix matches. Root cause (triager hypothesis, evidence-backed):
> `ResolveInvoke` opens the existential arg, then the by-ref single-candidate tail UNDOES the
> opening (slang-check-overload.cpp:3996-4016) → coercion of unopened `IFoo` vs `T=temp.This`
> fails (E30019) → null. Fix start point: skip `maybeOpenExistential` for
> specializeWithArgTypes placeholders. Parked — wakes on a maintainer fix request.
> Triage cmt 7598949933. [record](14995-specialize-with-arg-types-groupshared-interface.md) · [triage memo](triage-memos/triage-14995.md)

> **✅ #14991 (TERMINAL 12-11 — resolved elsewhere):** maintainer-authored (jkwak-work) feature —
> per-option slang-test CI runs (`-g0..-g3`, `-O0..-O3`, `-obfuscate`, …) + `tests/skip-force-<opt>.txt`.
> Triaged 12-10 (cmt 7596791225); then jkwak-work implemented it himself — PR #15001 merged
> 12-11 00:00Z, scope changed nightly→weekly (runner-heavy). Bot chain stood down; closing ack
> dispatched to triager. Lesson: a maintainer self-assigning at creation can mean "I'll do it
> myself" — check the timeline for self-PRs before parking long.
> [record](14991-nightly-ci-compiler-options.md) · [triage memo](triage-memos/triage-14991.md)

> **🆕 #14988 (TRIAGED + PARKED 12-10):** `HitObject.SetShaderTableIndex` E41011 on plain
> sm_6_9/6_10 — E41012 "implicit upgrade" is diagnostic-only (by-value caps copy,
> slang-check-shader.cpp:1909) while target-switch matches the original profile
> (slang-ir-specialize-target-switch.cpp:52). Regression from #9744; repro master 3e4749bef.
> Fix: stacked — #11997 ser disjunction-union root first (slang-capability.cpp:519-524), then
> propagate inferred entry-point caps into target-switch matching. Triage cmt 7593915720.
> Parked — wakes on a maintainer fix request.
> [record](14988-hitobject-setshadertableindex-target-switch.md) · [triage memo](triage-memos/triage-14988.md)

> **🆕 #14987 (TRIAGED + PARKED 12-10):** feature request — `passing_mode` declaration assigning
> in/out/inout per struct member, `as:<mode>` on a parameter; motivated by `inout DifferentialPair`
> ergonomics in backward derivatives. jhelferty-nv (core team); part of his passing-mode design arc
> (#13831, #13832, #14105). P3, Type=Feature. Parked for language-design maintainer review; no fix
> requested. [record](14987-passing-mode-decorations.md) · [triage memo](triage-memos/triage-14987.md)

> **#14985 (TRIAGED → TERMINAL 12-11):** `msad4` returned wrong values on every non-HLSL target —
> fallback body broken since 2017; triage cmt 7591340256, `reproduced` label, fix direction recorded.
> **Maintainer PR #14986 MERGED by saipraveenb25 12-11 09:31Z (`Fixes #14985`, issue closed)** before
> any fixer chain started; supersession postmortem saved.
> [record](14985-msad4-wrong-values.md) · [triage memo](triage-memos/triage-14985.md)

> **slang-rhi #954 (TERMINAL 12-10, resolved elsewhere — NO DISPATCH):** binding data reserves
> 1024 buffer + 1024 texture states per root object. skallweitNV: "Fixed in #1007" (pr_mention,
> cmt 7588819491); issue closed 12-10 14:13Z, PR #1007 merged 12-03. Explicit stop (closed);
> no chain existed, none dispatched. [record](slang-rhi-954-binding-state-arrays-resolved.md)

> **🆕 #14974 (TRIAGED + PARKED, 12-10):** Metal `Texture2DMS` compute tests GPU-hang macOS CI
> (signal 6 at `metal-command.cpp:28`). Root cause (static, verified): harness clears MS textures
> via `clearTextureFloat` → slang-rhi Metal ClearEngine skips MS pipelines at init
> (`metal-clear-engine.cpp:29-32`) → nil-pipeline dispatch, zero threadgroup size, div-by-zero UB →
> poisoned command buffer → GPU hang. MSL exonerated. Recommended fix: render-pass MS clear
> (`MTLLoadActionClear`) in slang-rhi + submodule bump. Triage cmt 7570358088; PR #14971 fixes the
> coord defect and re-gates the tests. No fix request — parked.
> [record](14974-metal-ms-texture-compute-hang.md) · [triage memo](triage-memos/triage-14974.md)
> (solution brief ready to forward to slang-fixer on a fix request)

> **#14972 → PR #14981 (TERMINAL — MERGED 12-10 07:37Z, issue closed COMPLETED):** NVRTC validation of
> `neural-autodiff-constexpr-crash-full.slang` ~2 min → aarch64 release timeout flake.
> bug/medium/target-emit CUDA + CI/P3; Type=Bug. Triager measured: slangc emits 48,280 lines /
> 1.17 MB CUDA in 4.7 s; NVRTC compiles it in 90.6 s — the cost is the constexpr-unrolled
> slang.neural autodiff body, by library design. Workaround #14973 (`no-downstream-validation`)
> merged same day. jkwak-work root-caused it (cmt 7568935641): NVRTC cold-cache compile of the
> [ForceUnroll]×128 backward (N×N whole-vector dadd/copies, PTX 9.6 MB), 3 fix options listed,
> no fix request — stays parked. Triage cmt 7568253078; ack cmt 7568984355; re-check canceled
> (investigation complete). 12-09: jkwak-work relayed kaizhangNV's go-ahead and asked the bot for
> a PR at width 64 on both tests (cmt 7572740484) but WITHOUT the host trigger — readiness reply
> posted (cmt 7572781129, HIDDEN_DIM 128→64 confirmed vs test source). 12-10: `bot-fix` label from
> jkwak-work fired `github.fix_requested`; [Triage handoff] sent to slang-fixer (label question
> confirmed cmt 7573461111; #10605-relationship question answered cmt 7573725614). Draft PR #14981
> (head 789317d901): width 64 both tests + opt-out dropped, +7/−13 test-only; both pass WITH NVRTC
> validation, 25 s cold-cache (was ~108 s); #10605 crash coverage proven at bug-native 2e7fc274.
> Review r1 04:13Z: APPROVE_WITH_NITS (0 bugs, 1 clarity gap — re-record the NVRTC-timeout
> constraint on the width constants) — gap APPLIED in nit commit; final head 26708a2566, 2/2
> re-PASS, Codex gates approve. Resolution cmt 7573725614 verified clean. CI 48470956126
> re-dispatched; jkwak-work shepherd. 05:23Z: shepherd APPROVED (pullrequestreview-6274246332), then
> dismissed w/ exact comment-wording asks — applied verbatim in da376ec1af (2/2 re-PASS, codex
> gates approve); HE flipped the PR ready-for-review himself. MERGED 07:37Z by jkwak-work (head
> da376ec1af); issue auto-closed COMPLETED (verified). Fixer cleanup done; shared learning posted
> (explanation-verify ≠ verdict).
> [record](14972-nvrtc-neural-autodiff-validation-slow.md) ·
> [triage memo](triage-memos/triage-14972.md)

> **#14917 → draft PR #14969 (CLOSED BOT-SIDE 12-10 00:14Z):** module-dependency query API on
> `IModule`. Maintainer-directed `getDependencyKind(index)` enum ({Unknown, OwnSource, IncludedFile,
> ImportedModule}), ABI append-only + `fdkn` RIFF round-trip; tests green (unit 733/733,
> front-end+serialization+modules 172/172), all bot review rounds resolved + codex approve. Final head
> `a9dab3256b`; explanation + issue artifacts refreshed after the late-head sequence; CI 48434504747
> waiting at the human gate. Human action: approve CI, review/undraft/merge. Author endorsed the
> design 12-13 (cmt 7673041119; 👍 ack reaction, no reply owed). [record](14917-get-module-dependency-file-path.md)

> **#14964 (TERMINAL 12-09 20:38Z, fixed by draft PR #14968):** WGSL emitter declared every
> function-local SSA temporary `var`, never `let` — WebKit counted them against the 8192-byte
> function-variable limit, so unrolled kernels failed pipeline creation in shipping Safari.
> Reproduced on master c99061e6 (513 `var`, 8196 B > 8192). Fix = `canEmitAsLet` guard in
> `emitVarKeywordImpl` (approach A); repro now 513 `let`/0 `var`, naga-VALID, tests/wgsl 203/203,
> suite 16471/16492 (21 pre-existing). Peer + codex reviews all applied/approved. Ready-flip
> pending (weekly-list). Human action: review/merge #14968.
> [record](14964-wgsl-let-vs-var-temporaries.md) · [triage report](14964-triage-report.md)

> **🆕 #14963 (TRIAGED + PARKED on maintainer fix request, 12-09):** generic struct
> `: IDifferentiableFunc` → 6× E38105 on synthesized fwd_diff/apply_bwd/remat witnesses —
> bug/high/frontend/P2, reproduced on master c75a21cf3. Recommended fix is producer-side in
> `FuncConstraintDecl` synthesis (slang-check-decl.cpp ~16678); PR #10911 is the reference
> pattern. `reproduced` + Type=Bug applied; triage cmt 7554248030; resume only on
> `github.fix_requested`.
> [record](14963-generic-struct-idifferentiablefunc-e38105.md) ·
> [triage memo](triage-memos/triage-14963.md)

> **#14957 (TRIAGED + PARKED, maintainer direction 12-09):** CPU-target group barriers
> (E36107) — feature/medium/target-emit/P2, reproduced on master 9e474b4d9. tangent-vector:
> known limitation; proper fix = ISPC-style outer-loop vectorization, scope large, not on the
> roadmap, community champion welcome (cmt 7561229804). No fix request. Triage cmt 7548018058;
> `reproduced` + Type=Feature applied. Chain parked; no fixer.
> [record](14957-cpu-group-barriers-e36107.md) · [triage memo](triage-memos/triage-14957.md)

> **🆕 #14951 → draft PR #15142 (BOT-SIDE COMPLETE 12-14 23:21Z; HUMAN REVIEW PENDING):** slang-test
> nightly race — #14913's all-threads subtest ordering broke the two-stage serialization fixtures'
> stage-2 `-dump-module` reads. Maintainer GO (jkwak-work: bot-fix, self-assigned) → fixer chain:
> harness fix = implicit same-device-key file-local chaining in `_runTestsOnFile` (TestIdState; id=
> lines compose in, never split), no generated-fixture edits; review converged (round 2
> APPROVE_WITH_NITS, Devin 0 bugs; nits applied). Final head `3e4ae79ac`, 5 commits, CI 49414926942,
> behind master (fixer reconciles at merge). Ready-flip pending (weekly list). Separate-issue candidates
> with the operator: SIGABRT exit fragility, #14992 E00136, retry-pass ignores wait=. Webhooks → fixer.
> [record](14951-slangtest-serialization-dump-module-race.md)

> **✅ #8792 → draft PR #15216 (DOCS-ONLY, CHAIN COMPLETE bot-side 12-19 00:37Z, resting on
> human review/merge):** UX umbrella (expipiplus1) — jkwak-work's review redirected the 4-round/
> 0-bug chain: the throw behavior already exists as the default, so the PR now only documents it.
> **Head `1c1dee5e`, net diff = CLAUDE.md + docs/debugging.md only**, retitled "Document the
> existing SLANG_ASSERT assert behavior"; fresh-cycle R1 APPROVE_WITH_NITS (0 bugs, A Clean,
> Devin clean), all 8 nits applied; codex gates approve. Ready-flip → weekly list.
> [record](8792-slang-assert-throw-exception.md) · [triage memo](raw/triage-8792.md)

> **#14926 → PR #14928 (SHEPHERD ROUND HANDLED; READY FOR REVIEW/CI IN PROGRESS 12-15 22:20Z):**
> CoopVec precision-conversion autodiff silently returned zero gradient on HLSL; producer fix drops
> the opaque HLSL-only `copyFrom` asm arm. Internal review APPROVE_WITH_NITS/0 bugs; jkwak-work
> marked PR ready 21:44Z and left 3 inline comments (SM 6.9, combined cuda+vk, cast semantics),
> addressed at head `92a359f64`; test 3/3 locally, CI run `49656176517` in progress. Issue
> comments `7524046636`/`7525624639`/`7526859138`, explanation comment `7525270233`, PR mapping
> live. Follow-up #14929 is our own Terminal filing for the remaining E41022 guard gap — do not
> dispatch a fresh triage chain on its webhook. [record](14926-coopvec-precision-conversion-autodiff.md)

> **#14912 (TERMINAL — SUPERSEDED 12-08):** maintainer PR #14915 (jkwak-work) merged 09:44Z and
> closed #14912 COMPLETED, implementing exactly our memo's recommendations (DXIL `GetLength()`
> temporary init in hlsl.meta.slang + four tests re-enabled; Vulkan reduce.slang mode 3 reshaped
> 32x32→16x16 = our Approach D). Operator recover-vs-park decision moot; one-shot
> `recheck-14912-operator-d-978b` canceled. Fixer local branch `4edde698e5` + worktree are
> provenance-only.
> [record](14912-coopmat-dxil-vulkan.md) · [triage memo](triage-memos/triage-14912.md)

> **#10097 → PR #14938 (TERMINAL 12-09 00:12Z):** maintainer revalidation ask confirmed the
> regression on master; operator authorized the **test-only fix**; jkwak-work's SPIR-V-spec question
> was answered (comment 7531481743). **PR #14938 MERGED by jkwak-work** (squash `7937572af`),
> closing the issue. Fixer cleaned worktree/sentinel; nothing remains.
> [record](10097-atomic-in-struct-regression.md) · [triage memo](triage-memos/triage-10097.md)

> **✅ slangpy #519 (ANSWER ACCEPTED, ISSUE CLOSED 12-09 18:39Z):** explicit CUDA
> zero-copy `torch.Tensor` wrapping already exists through merged PR #1090 native-handle Buffer
> import; direct cursor binding still copies and transparent cross-backend raw-tensor binding is
> not provided. Triager's evidence-backed answer is comment 7522671628 (L40S tests reported 5/5 +
> real-torch dispatch). jhelferty-nv accepted it as sufficient and closed the issue
> (comment 7561873971); csyonghe can reopen if he disagrees. No fixer or further bot reply.
> [record](slangpy-519-torch-tensor-buffer.md); memo findings distilled there

> **#14902 (IMPLEMENTATION PRESERVED; CRITIQUE 429-BLOCKED 12-08 02:42Z):** feature/medium/frontend/
> P2, Issue Type `Feature`. Fixer `sess-1796685718441-7k9ql7` reports two commits on
> `fix/issue-14902` and green focused tests; triager verified the recovered 15-file/+158 patch
> applies to current master (SHA-256 `af16c765…1009`). Current artifact comment 7504148806 carries
> the 03:15Z critique checkpoint; no PR until the gate clears. Main's redundant 03:08 re-check was
> canceled; fixer one-shot `slang-14902-critique-ret-d24a` owns the 03:15Z checkpoint. No PR before both
> reviews approve. [record](14902-drop-mid-token-backslash-newlines.md) ·
> patch/plan/critique-log artifacts expired from the inbox; the record cites them by name

> **✅ #14893 (TRIAGED, TERMINAL bot-side 12-07):** SCCP reports E30002 from a provisional
> loop-carried zero before convergence; both issue cases reproduced on master `dd5ca459`, findings
> comment 7480721459 live. Recommended deferred final-lattice check. skiminki-nv explicitly asked
> for reproduction only and owns the fix in PR #14860 — NO fixer, bot PR, or polling. Resume only
> on fresh human/operator direction. [record](14893-sccp-unsettled-div-zero.md) ·
> [triage memo](triage-memos/triage-14893.md)

> **#14891 → draft PR #15245 (CHAIN COMPLETE bot-side 12-17, parked on maintainer choice):** Full
> type emission for `-reflection-json` — 12-08 fix request (jhelferty-nv) → Approach A (uniform
> `fullName` + version 1.2) implemented @ 7af611f9c, CI green, 4 review rounds converged to 0
> bugs / 3 comment nits; fixer's budget spent → choice posted on the PR (apply/waive/other,
> comment 7803209841); PR stays draft, resumes on maintainer reply (webhook; no re-chase timer);
> generic-args split to bot-filed **#15244**. [record](14891-reflection-json-full-type-names.md)

> **#14759 (MAINTAINER DIRECTION 12-07; C-only fixer handoff pending):** jhelferty-nv says full
> Metal mesh lowering is non-trivial and welcomes an improved-diagnostic PR (comment 7492068913).
> Main relayed the decision to slang-triager for a diagnostics-only handoff (E56104 typo +
> whole-struct-via-local hint); no full lowering and no duplicate dispatch.
> [chain record](14759-metal-mesh-set-vertex-lowering.md) ·
> [technical notes](14759-metal-mesh-output-memberwise-writes.md)

> **✅ #14885 → draft PR #14934 (CHAIN COMPLETE bot-side 12-08 19:53Z, resting on human
> review/ready flip):** bot-filed docs issue — stale "does not currently support mesh shaders" note
> in `docs/user-guide/09-targets.md` D3D12 chapter contradicted actual mesh/amplification/task
> support. Filed by the slang-discord-support chain (`discord-threads-2026-12-06`). jkwak-work
> directed 12-07: re-word as "experimental" and make a PR. Owner fixer `sess-1796665520295-cv7qls`
> failed twice on provider HTTP 429 (redriven once; operator alerted; 19:17Z re-check re-escalated,
> no duplicate nudge), recovered 12-08 and posted draft PR #14934 (`fix/issue-14885`,
> `pr: non-breaking`, MERGEABLE). After slang-reviewer APPROVE_WITH_NITS the head is
> `f026c6728055`: the note says support is experimental and links the Metal/SPIR-V target-specific
> notes (anchors verified). Docs-only: diff-check + formatting PASS, CI run 48146538854 SUCCESS.
> PR explanation cmt 7528612351; issue reply cmt 7528623885. Ready-flip → weekly list; no second
> owner session. [record](14885-docs-mesh-shader-stale-note.md)

> **✅ #14882 → draft PR #14931 (CHAIN COMPLETE bot-side 12-08 19:17Z, resting on CI/human
> review):** #14904 verified/merged; jkwak-work closed #14878 and asked for a test-only PR.
> Fixer opened #14931 (`fix/issue-14882`, final head `b74ccf1ed8`, 2 commits/1 test file)
> adding the exact Function/Private derived-pointer repro as
> `tests/spirv/variable-pointers-function-private-storage-call-arg.slang`; peer review
> APPROVE_WITH_NITS (0 bugs, all nits applied), revert-drilled against #14904, `tests/spirv/`
> 1254/1254 with validation. CI run 48138771714 dispatched at final head but still waiting when
> checked. Live TODO 7526345293 current; ready-flip → weekly undraft list.
> [record](14882-spirv-variable-pointers-call-arg.md)

> **📁 #14970 (FILED-ONLY HOLD 12-09):** bot-filed follow-up from the #14875 chain — flip the
> `DIAGNOSTIC_TEST` deprecation warning to the fail-the-file error + drop the keyword's parse
> form. Hard dependency on unmerged draft PR #14877; no maintainer fix request. No dispatch;
> released by maintainer ask or operator go-ahead after #14877 merges.
> [record](14970-diagnostic-test-deprecation-flip.md)

> **⛔ #14875 → PR #14877 TERMINAL 12-10 (superseded by maintainer):** maintainer-filed
> (jkwak-work) — replace `DIAGNOSTIC_TEST` with `TEST`. Bot-side work complete (r1 REQUEST_CHANGES +
> r2 APPROVE_WITH_NITS fully applied, head `5753321b37`, suite parity, keyword tests pinned), then
> **the maintainer closed #14877 unmerged citing response latency and re-authored it as #14976**
> (OPEN, human-authored, adopts our reviewed design + evidence). Tracking issue #14970 (warning→
> error flip, bot-filed per his ask) = filed-only Terminal, no triage dispatch on its webhook.
> Grace-period wip preserved at local commit 51273f574d. Chain rest: none.
> [record](14875-diagnostic-test-to-test.md)

> **✅ #14872 → TERMINAL 12-15 (superseded by maintainer PR #15154, MERGED 05:27Z; issue auto-closed):**
> jkwak-work's own PR #15154 ("Pass ConstantBuffer data by address to by-value callees", `Fixes #14872`)
> implemented the same producer design we verified at our closed PR #14874 head 9af6198 (store-write-back
> removal = the invalid-SPIR-V fix; dead-load removal = the driver-crash trigger fix; shared immutable-location
> predicate; regression test). Fixer stands down, re-engages on request. Postmortem: triage ranked the producer
> fix below a repair-pass one-liner on blast radius — lesson mirrored to the shared wiki (producer-over-repair-pass).
> Standing: NVIDIA driver-bug reproducer (libnvidia-glvkspirv 595.91.07, latent again) offered to operator 3×,
> unanswered — fold into weekly list.
> [record](14872-constref-pass-order-cuda-copy.md) ·
> [driver-bug side record](nvidia-driver-vk-pipeline-sigsegv-595.md)

> **✅ #14864 (SUPERSEDED-BY-MAINTAINER-PR #14867, chain closed 12-05):** maintainer-filed
> (jkwak-work) — staged removal of the slang-test category feature. Our draft PR #14870 (head
> `2582f38b`, single staged-commit deviation accepted; `-exclude-prefix` preserved; suite 16373/16376
> w/ 3 pre-existing master fp8-cuda fails) was closed unmerged 03:47Z after the maintainer opened his
> own #14867 (`Fixes #14864`, head `9439d4f54`) — #14837 race pattern. Bot stood down; implementation
> preserved on branch `fix/issue-14864` (head `1b944b5378`, peer-APPROVE). One design divergence on
> #14867 (DIAGNOSTIC_TEST reading backends from -target/-pass-through, adjudicated over-reach in our
> review) handed to the operator, not posted. [record](14864-remove-test-categories.md)

> **🆕 #14863 (follow-up draft, #14782 family):** stream-accuracy PR (`Closes #14786`, head
> `81f4d6b158`, 7 files +218/−37) — bot-side review converged (round-2 APPROVE_WITH_NITS
> applied, reviewer re-ran 731-test suite green); awaiting maintainer review, ready-flip
> pending. `DumpIrStreamContract` pinning test cross-ref'd on #14787. #14788 (bundle regen)
> queues after its merge. Root #14784 MERGED 12-04, #14782 auto-closed.
> [record](14782-lowergenerics-doc-cleanup.md)

> **✅ #14653 → draft PR #14853 (CHAIN COMPLETE bot-side 12-04 10:15Z, resting on human
> review):** maintainer-filed (jkwak-work) — slang-test old-format target-arg warning flipped to a
> hard error at final head `55e6026` (rule extracted into `checkTestLineTargets` + unit pin; 96
> converted lines under tests/; the nightly's second gather root `docs/generated/tests` migrated —
> 151 files + generator prompts — after r1's blocking find, post a by-design retraction; r2/r2b
> APPROVE_WITH_NITS fully applied, reviewer close-out verified every item). Suite set-identical to
> master; nightly-shape run 151 gather errors → zero. **12-08: MAINTAINER HOLD** — jkwak-work
> defers the merge a few weeks until old-format PRs drain (issue cmt 7532265664); PR stays draft,
> no ready-flip; drain re-check task 12-30. Side-find (regenerate.py lint, pre-existing master)
> routed to triager. [record](14653-slang-test-oldformat-target-arg-error.md)

> **🆕 #14854 (filed-only, 12-04):** master regression — #14809 (class-reference field access, merged
> 12-03) breaks class-heap allocation + field access on GLSL/SPIR-V (E99999/E99997, A/B-verified by the
> TOT scan); fix-or-revert held with the operator (author csyonghe's natural first move). 3 nightly
> names outside the #14442 ledger now classify under #14854.
> [record](14854-14809-class-field-glsl-spirv.md)

> **✅ #14837 (RESOLVED-BY-MAINTAINER-PR #14838, chain closed 12-03):** maintainer-filed
> (jkwak-work) — no GitHub CI job ran the fp8 tests (T4 lacks fp8; SM80+ include list
> missed the 4 tests). Triage confirmed the blind spot and answered step-2 empirically:
> SM80+ runner reports fp8 via CUDA only (no Vulkan fp8 yet). Triage→fixer handoff raced
> the maintainer's own PR #14838 (opened 14:02, 4 min pre-dispatch) which implements the
> whole proposal (4 tests → sm80 list, 3 GLSL legs → `targets=all-glsl` w/ TODOs→#14766,
> require-list rename + both ymls). Double-dispatch (triager + Main both handed the
> fixer) spawned two fixer sessions; one stood down and closed with issue cmt 7381120304,
> the owner stood down after a third-group pinned relay (triager) — no competing PR, and
> it independently validated #14838's approach with a fresh slang-test build (597/0
> post-change, `(glsl)` legs E99999 pre-change = #14766). **#14766 chain now owes the
> `all-glsl` retarget revert when it lands** (see 14766 record). Lessons filed:
> dispatch-ambiguity + verify-before-dispatch (shared learnings 12-03);
> sibling-pin recurrences appended to the routing learning (10th occurrence).

> **✅ #14887 → draft PR #14888 (CHAIN COMPLETE bot-side 12-06 ~16:19Z, resting on human
> review):** tdavidovicNV-filed — `determinant(matrix<double,N,N>)` on HLSL maps type-blind to
> DXC's float-only intrinsic (hlsl.meta.slang:10696) → silent double→float→double round-trip.
> Fix: shared `[ForceInline] __determinantExpansion` routed before the `__target_switch`
> (`if (T is double)`); float/half emission byte-identical; GLSL nuance: dmat IS double-capable
> (uniformity there, not precision). **Final head `4ed34cdb`** (r1+r2 APPROVE_WITH_NITS 0 bugs, nits applied; new determinant-double.slang 6/6 w/ independent oracles; tests/hlsl-intrinsic 782/782; CI re-run in flight at final head — confirm green before listing). Maintainer decision point:
> behavior fix (implemented) vs diagnostic vs docs-only — redirect signals on the PR reopen the
> chain. Ready-flip → 12-07 weekly list; webhook-parked on PR #14888. **12-08 scope update: #14889 recovered into the same PR by jkwak-work's direction — implementation now in flight on the existing branch, PR to cover both issues (see below).** [record](14887-determinant-double-hlsl.md)
> **Side-find #14889** (integer determinant narrows through float on HLSL, hlsl.meta.slang:10747): **RECOVERED ACTIVE 12-08** — jkwak-work directed changing existing PR #14888 to use the default/manual expansion (cmt 7490926721); triager ack 7503628947 + approach-A handoff to fixer (remove only integer `case hlsl:` arm, preserve double fix, exact diag(2^25+1) oracle + emission coverage, PR covers both issues). PR @ `4ed34cdb0`, implementation pending; Main relayed the -O0/mangled-FileCheck trap (msg 95007, delivered). [record](14889-integer-determinant-hlsl.md)

> **✅ #14834 → draft PR #14839 (CHAIN COMPLETE bot-side 12-03 17:35Z, resting on human
> review):** maintainer-filed (skiminki-nv, self-assigned — not a stand-down) — default-on
> warning for implicit bool→integer coercions (#14477 sub-umbrella; `Office-Language Council`
> label). Fix = type-keyed E30081 branch in `_coerce` hoisted above the cost gate,
> `!isCoreModule` guard, costs untouched (overload resolution unchanged); council may
> redirect to a dedicated warning ID on the draft. **Final head `1f9b9f5`** (97 files
> +687/−438; round 1 REQUEST_CHANGES + round 2 APPROVE_WITH_NITS fully applied, no
> unresolved findings; repro + tests/diagnostics 1130/1130; suite set-identical to master;
> `generate_core_module` zero warnings; mapping registered). Shepherd skiminki-nv
> auto-assigned; `pr: non-breaking` label judgment his call. Ready-flip → 12-07 weekly
> list; webhook-parked on PR #14839. [record](14834-bool-to-int-implicit-conversion-warning.md) · [triage memo](raw/triage-14834.md)

> **✅ #14822 → PR #14825 (MERGED 12-04 11:25Z, CLOSED):** maintainer-filed
> (tangent-vector) — `_advance` (slang-lexer.cpp:389, defensive arm of #7475) skipped
> `m_cursor = m_end` on a NUL, discarding the file after diagnosing. Fix: drop only the
> `c == 0` arm (Approach A), all bounds checks kept. Squash-merged by tangent-vector
> (head e94411c24f, merge 75c4ead2fb) after the 12-04 09:04Z second master-merge put the
> branch current — his re-approval + armed auto-merge landed ~2h later, ending a ~35h
> stall; issue auto-closed. Side-find #14829 filed by the chain (bot-filed, NO triage
> dispatch on its issue_opened).
> [record](14822-embedded-nul-lexer-truncation.md)

> **▶ #14829 (bot-filed, 12-02; FIX CHAIN LIVE 12-04 11:27Z):** from the #14822/PR #14825
> review chain — `CharEncoding::determineEncoding` (source/core/slang-char-encode.cpp:130-162)
> guesses UTF-16 for ANY BOM-less even-length file with a lone NUL (one-NUL byte-pair test),
> so embedded NULs in plain UTF-8 transcode to garbage instead of the new `illegal character (0x0)`
> diagnostic — bounds #14822's fix (even-length files never reach it); same heuristic in
> slang-test's file reading (why gh-14822-embedded-nul.slang pins odd length). Filer-verified,
> `reproduced` label. On PR #14825's merge the pre-authorized GO fired: fixer session
> `sess-1796383670006-fuoysy` active from 11:27 on canonical thread. [record](14829-bomless-utf16-nul-misdetect.md)

> **✅ #14821 → draft PR #14828 (CHAIN FULLY CLOSED bot-side 12-03 00:07Z, resting on human review):**
> maintainer-filed (tangent-vector, self-assigned — not a stand-down) — angle-bracket
> `#include` operands assembled from ordinary-token spellings with no separator
> (`with space.h` → `withspace.h`) and the angle branch peeks the RAW token so
> macro-expanded angle operands die at E15102. bug/low/P2 frontend (preprocessor),
> reproduced on `c42da4bd2`, `reproduced` label + Issue Type `Bug` set. Draft PR #14828 @
> `bf9be0aa21` (6 commits, `pr: non-breaking`, mapping registered): three-branch operand
> read (literal raw — never macro-expanded / macro-formed expanded / string literal) +
> shared `_appendTokenSpelling` join, missing-`>` own-line diagnostic, 3 test files,
> user-guide docs; both repros PASS, 92/92 preprocessor suite (triager independently
> re-verified on the PR head); reviewer APPROVE_WITH_NITS 0 bugs, all nits applied, no
> second round; triager [Triage Resolution] in, issue cmt 7359043657 refreshed. Human
> actions: review/approve + ready-flip (→ weekly list); merge master before landing
> (behind). Mid-chain x2: triager turn 1 host-error (re-dispatch on sender's edge) and a
> mid-turn race hiding my [Fix Report] forward (nudged). #14558 note: mention
> coordination in the PR description.
> [record](14821-angle-include-header-name-tokens.md) · [triage memo](raw/triage-14821.md)

> **🆕 #14823 (TRIAGED + PARKED for human owner, 12-02):** MEMBER jkwak-work (self-assigned;
> explicitly asks for a human owner) — refresh the `slang-tint` WGSL validator: dawn fork
> `slang-tint` branch is 2+ yrs stale, only asset is Win-x64 (`slang-tint-0`, 2024-10), fetch is
> IGNORE_FAILURE → 41 wgsl-spirv test files silently skip on Linux/macOS/Win-arm64. Feature/P2.
> Dawn-side work (rebase + multi-platform build + publish `slang-tint-1`) needs human with
> write/release perms on `shader-slang/dawn` — outside bot surface; in-repo wiring is fixer-work
> ONLY after assets exist (wiring first = dead code). Triager 5-bullet on issue, Issue Type set
> Feature; re-check `i14823-recheck-dfc0` 12-16. Operator informed 12-02. Do not start a fixer
> chain before assets exist / owner decision.
> [record](14823-slang-tint-binary-refresh.md)

> **🆕 #14816 → draft PR #14818 (CHAIN FULLY CLOSED bot-side 12-02 20:16Z, resting on human review):**
> human-filed (pdeayton-nv, 18:15Z) — `-preserve-params` SPIR-V abort: byte-address legalize
> leaves a dead `SizedBufferToUnsizedBuffer` conversion on the replaced BAB param (removal loop
> pruned only `GetElement` users); `-preserve-params` pins it through DCE → SPIR-V
> `SLANG_UNIMPLEMENTED_X` + GLSL duplicate same-binding block. P2, residual gap of #14045,
> not a regression. Fix = triager's Approach A (`removeDeadViews` generalize, 2 files
> +99/−10, head `c777beb`, verified draft + `pr: non-breaking`, mapping registered); reviewer
> APPROVE_WITH_NITS 0 bugs, nits applied, all 3 critique stages approve; [Triage Resolution]
> received 20:16Z (triager independently re-verified on PR head: clean SPIR-V 2,347 B, one
> GLSL block per binding, 4/4 + suites green). Ready-flip → weekly list; resume on PR webhook.
> [record](14816-byte-address-unsized-preserve-params.md) · [triage memo](raw/triage-14816.md)

> **✅ #14806 (TERMINAL bot-side 12-02 00:17Z, superseded by reporter's PR #14807):** MEMBER
> skallweitNV header-hygiene bug — public `slang-com-helper.h`/`slang-com-ptr.h` pull in C++ STL
> includes. Triaged bug/P3 reproduced; fixer stood down before any edit: the reporter's own PR
> **#14807** (opened 36 s after the issue, OPEN @ `f19d46b3b`) implements Approach A identically
> incl. the slang-rhi submodule side — bot close-out cmt 7330342291. Human merge of #14807 closes.
> Do not re-dispatch its webhooks. Lesson: check for the reporter's own in-flight PR at triage time.
> [record](14806-public-header-stl-includes.md) · [triage memo](raw/triage-14806.md)

> **🆕 #14791 → draft PR #14793 (TERMINAL our side 12-01 15:51Z, resting on maintainer review):**
> user-filed WGSL bug — Optional-returning property getters miss the setter-only
> auto-ForceInline grant, constant `hasValue` stays in the callee, `if(let)` branch survives
> into WGSL, Tint rejects the guarded `textureSample`. Final head `a041f345` (auto-ForceInline
> for Optional-returning getters + E55219 recursion diagnosis + expansion-ancestry inline
> guard), 2 full review rounds closed, repro real-Tint OK both variants, suites green (1
> known #14687 flake unrelated). **Ready-flip pending → 12-07 weekly list**; breadth question
> (all getters vs Optional-only) flagged for maintainers. Mid-chain: r2 was blocked ~4h by
> reviewer provider-death, resolved on the operator ladder (attempt-3). Side-find relayed to
> triager (WGSL `-disable-non-essential-validations` + recursion → specializeAddressSpaceForWGSL
> loop). Record: [14791-wgsl-optional-getter-forceinline.md](14791-wgsl-optional-getter-forceinline.md)

> **🆕 #14783 → draft PR #14789 (BOT-SIDE FULLY COMPLETE 12-01, resting on maintainer review):**
> maintainer-filed feature (tangent-vector, self-assigned) — `[__ConformanceID]` /
> `[__RequiresExplicitConformanceIDs]` source-level attributes feeding the existing
> conformanceIdOverride → `IRSequentialIDDecoration` path. Draft PR #14789 @ `11efca398`
> (19 commits incl. r1 response + r2 nit pass, `pr: non-breaking`, mapping registered):
> r1 REQUEST_CHANGES fully applied; r2 APPROVE_WITH_NITS 0 bugs (09:29Z), nits applied.
> One A/B disagreement (SLANG_OK-vs-SLANG_FAIL on conflicting override) flagged for the
> maintainer. Tests all green (single compute fail = pre-existing master fp8/GLSL ICE).
> Ready-flip pending (12-01 undraft carry-over; confirm at-head CI green before listing).
> 4 spurious fixer provider-failure notices in ~11h, zero work loss (infra alert posted then
> retracted; learning appended). Owner: fixer sess-1796072471854-ccxwrz.
> [record](14783-conformance-id-attributes.md)

> **#14782 (TERMINAL 12-04):** swoods-nv docs issue — stale `lowerGenerics` refs. **PR #14784
> MERGED by swoods-nv 19:23:55Z** (squash → master `1e0029e348`; issue auto-closed via `Closes`).
> **#14786 stream-accuracy unlock proceeding** (rebase fix/issue-14786 → draft PR → CI → [Fix
> Report]); #14788 after; #14787 filed-only (maintainer signal watch). Triager recheck 12-07.
> [record](14782-lowergenerics-doc-cleanup.md)

> **🆕 #14788 (BOT-FILED TERMINAL filing, filed-only, 11-30):** from the #14782 fix chain (PR
> #14784 review round 2) — generated test-bundle prompt
> `docs/generated/tests/design/cross-cutting/ir-instructions/_prompt.md:238` asserts `-dump-ir`
> writes to stdout; actually stderr (`dumpIRForPass` → `DiagnosticSinkWriter`,
> `slang-pass-wrapper.cpp:44`), filer live-verified (stdout captures empty, `2>` works). Generated
> artifact: fix bundle source → regenerate → re-grep for survivors. Third member of the
> stderr/stdout doc-bit-rot family (#14786, #14787); queued with #14786 as post-#14784-merge
> follow-up (chain status comment 23:29Z); no triage dispatch on its `issue_opened` (self-echo
> rule). [record](14788-generated-prompt-dump-ir-stdout.md)

> **🆕 #14787 (BOT-FILED TERMINAL filing, filed-only, 11-30):** from the #14782 fix chain
> (stale `lowerGenerics` doc cleanup, PR #14784 in review) — `-dump-ir-before/-after <pass>`
> silently do nothing on an unmatched pass name: `shouldDumpPass`
> (`ir-passes/slang-pass-wrapper.cpp:21`) exact-matches and returns false, nothing tracks
> matched-ness → exit 0, no dump, no diagnostic (how 16 stale capture commands in
> `extras/split-ir-dump.md` survived ~a year post-#7968). Filer-verified; label `Missing
> Diagnostic`; no triage dispatch on its `issue_opened` (self-echo rule); fixer gates on
> operator/maintainer. [record](14787-dump-ir-pass-name-warning.md)

> **🆕 #14781 (TRIAGED + PARKED on maintainer, 11-30):** maintainer-filed (tangent-vector,
> self-assigned; says he may follow up) — feature ask: `__getConformanceID(box)` /
> `__getPayloadData<X>(box)` intrinsics to project the conformance ID out of an existential box
> (box = `(RTTIHandle, WitnessTableIDHandle, AnyValue)`; gap is exposure only). P3; triage cmt
> 7290619707, Issue Type set Feature; recommended A (compose `GetSequentialID(extractExistentialWitnessTable)`,
> no new IR op) fallback B (new op), C gated on maintainer. Fixer chain gates on
> operator/maintainer; triager re-check 12-07. Canonical thread
> `gh-issue-shader-slang/slang-14781` (my sess rtle0f = webhook bubble, not owner).
> [record](14781-conformance-id-query-existential-box.md)

> **#14780 (BOT-FILED filing → TERMINAL 12-10):** div/rem sibling of #14778. **Closed COMPLETED by
> maintainer PR #14860** (merged 12:47:49Z), which covered the broader target-defined surface; no
> triage/fixer chain was ever needed. [record](14780-sccp-divrem-min-minus-one-folding.md)

> **#14778 → draft PR #14779 (SUPERSEDED/TERMINAL 12-10):** SCCP oversized-shift folding. Our
> draft #14779 (head `75d959477`, r1 APPROVE_WITH_NITS satisfied) was closed unmerged at 14:24Z with
> supersede pointer; maintainer skiminki-nv's **PR #14860 merged 12:47:49Z** and closed #14778 +
> #14780. Landed fix matches the draft's shape (MathIntOps + TargetDefined-decline); worktree/branch
> cleaned. [record](14778-sccp-oversized-shift-folding.md)

> **🆕 #14777 (BOT-FILED TERMINAL filing, filed-only, 11-30):** from the live #14775/PR #14776
> chain — the companion *unpack* direction (`uint64_t(handle)`) of the false-`spvBindlessTextureNV`
> warning: `uint64_t.__init(DescriptorHandle<T>)` keeps the blanket NV require that #14776 removed
> from the pack constructor, false E41012 for non-encodable kinds (structured buffers = `uint2`
> heap indices, bitcast without NV). No triage dispatch (self-echo rule, #14548); fixer start gates
> on operator — fold into in-flight PR #14776 or follow-up after it lands.
> [record](14777-handle-unpack-bindless-nv-warning.md)

> **🆕 #14775 → PR #14776 (FIX-SHIPPED, resting on human review, 11-30):** human-filed
> (codecnotsupported) — false E41012 `spvBindlessTextureNV` upgrade warning on `-profile spirv_1_6`
> + `RWStructuredBuffer<float>.Handle(0)` (no NV cap actually emitted). Root cause: blanket NV
> `[require]` on shared `DescriptorHandle.__init(uint64_t)` (hlsl.meta.slang). Fix (Approach A):
> body-based ctor, kind-conditional `__requireCapability` via `__isBindlessTextureNVEncodable<T>()`,
> cast split to `__castUInt64ToDescriptorHandle`; SPIR-V byte-identical, 5 new tests, suites
> 150/150 + 1124/1124. Review r1+r2 REQUEST_CHANGES remediated, r3 APPROVE_WITH_NITS. **12-02: master
> re-merged clean @ `95f35e9b50`** (SPIR-V still byte-identical, 150/150; CI 46951672857 waiting).
> Ready-flip → 12-07 weekly list. Companion unpack mirror filed as #14777 (see above).
> [record](14775-bindless-nv-false-capability-warning.md)

> **🆕 #14771 → PR #14773 (FIX-SHIPPED, resting on human review, 11-29):** human-filed
> (albertrodriguezclo) — Metal passes `[[vertex_id]]` unrebased into `SV_VertexID` (WGSL adjusts
> neither ID; #12884 fixed only the instance case on Metal). Fix = mark Metal `SV_VertexID`
> isSpecial + shared `rebaseIdSystemValueOnBase` helper (reuse `SV_StartVertexLocation` or
> synthesize `[[base_vertex]]`); `SV_VulkanVertexID` stays raw; new tests/metal/sv-vertex-id.slang
> 10/10 (6 failed pre-fix); a2-02/a2-03 doc notes incl. MSL-spec-verified non-indexed-draw
> `[[base_vertex]]` caveat. **Draft PR #14773 @ `1264aa5`** (11 commits, 9 files; r1
> REQUEST_CHANGES all applied, r2 APPROVE_WITH_NITS all applied, 0 bugs); ready-flip → weekly
> list. ⚠ INFRA same evening: fleet-side GPU NVML outage (fixer + Main containers; render-API
> legs skipped) and draft-PR CI gating skips ALL build/test jobs even on explicit dispatch —
> no CI evidence at a draft head until a human flips ready. [record](14771-sv-vertexid-metal-rebase.md)

> **🆕 #14768 (BOT-FILED TERMINAL filing, filed-only, 11-29):** from the live #14754/PR #14764 chain —
> WGSL module-scope `static const` **array** from a spec-const override emits `const` initialised from an
> `override` (Tint/naga reject); PR #14764's `isStaticConst` guard keys on the SpecConst *rate*, which
> `makeArray` never inherits (`canOperationBeSpecConst` excludes `MakeArray`). Verified on master `247ed12a`;
> explicitly out of scope for PR #14764 (its own guard comments say so) — fix belongs in the WGSL legalize
> pass. No triage dispatch (bot-authored verified body = self-echo, rule from #14548); fixer start gates on
> operator/maintainer. [record](14768-wgsl-static-const-array-spec-const-override.md)

> **🆕 #14767 (BOT-FILED TERMINAL filing, filed-only, 11-29):** L40S GPU-host sweep — 7 legs of the
> #14662 `targets=all` fp8 coopmat tests fail only on real Vulkan hosts (GitHub CI `ignored`s them):
> glsl legs E36107 (#14662 × #14540 interaction, sibling of #14690), vk legs of fp8-cuda* compile+run
> but leave output empty (m16n8k16 fp8 shape unsupported on Vulkan — silent wrong-result hazard).
> Maintainer next actions named in the issue; no triage dispatched (body IS the report).
> [record](14767-fp8-coopmat-vulkan-gpu-host-legs.md)

> **🆕 #14760 → PR #14762 (FIX-SHIPPED, resting on human review, 11-29):** human-filed
> (charlesjhlee) — `WavePrefixCountBits` → E36107 on `-target metal` (metal missing from the
> require list + `__target_switch`, hlsl.meta.slang:19700). Fix = Approach A (precedent 82e3fc9c1):
> require → `cuda_glsl_hlsl_metal_spirv` + `case metal: simd_prefix_exclusive_sum((uint)($0))`,
> 2 files +7/−1. **Draft PR #14762** @ `9047d3f45d` (failing-test first), `pr: non-breaking`,
> `Fixes #14760`; APPROVE_WITH_NITS round 2 (nits applied), Devin 0 bugs; repro PASS, wave family
> 119/119, hlsl-intrinsic 777 pass; macOS CI 46243550149 validates the Metal lane. Ready-flip →
> weekly operator list. Side-find #14765 above came off this chain.
> [record](14760-metal-wave-prefix-count-bits.md)

> **🆕 #14766 (BOT-FILED, TERMINAL filing, 11-29):** from the GPU-host `targets=all` sweep (#14662
>> activation) — GLSL target admits fp8 (`cuda_sm_8_9` alias in the require list passes), emitter has
>> no fp8 → E99999 ICE on 3 newly-activated `(glsl)` fp8 rows; CI-blind (legs `ignored` on hosted
>> runners). Fix per #14159 discussion: E36107 at the capability boundary. Same family as #14159/#14186.
>> No triage dispatch (body IS the report). [record](14766-glsl-fp8-capability-ice.md)

> **🆕 #14765 (BOT-FILED side-find, TERMINAL filing, 11-29):** from the #14762 review chain — Metal
>> lowers wave scan/ballot intrinsics to MSL simdgroup builtins that span the full simdgroup, so
>> fragment-stage helper lanes contribute (unlike HLSL's active-non-helper semantics); `WavePrefixSum`/
>> `Ballot`/`GetActiveMask` arms in `hlsl.meta.slang` affected, compute unaffected. Not reproduced on
>> hardware (no Metal here); body offers fix-vs-document directions → maintainer design call, no
>> fixer chain. No triage dispatch (body IS the report). [record](14765-metal-wave-helper-lanes.md)

> **🆕 #14757 → PR #14763 (LIVE, fix-shipped, 11-29):** human-filed (charlesjhlee) — any `ddx`/`ddy`/`fwidth`
>> in a fragment entry point silently emits a SPIR-V **1.4** module at `-profile spirv_1_3` (Tint rejects;
> no E41012). Root cause: `fragmentprocessing`'s NV-compute-derivatives disjunct expands via raygen/mesh
>> stage aliases to `_spirv_1_4` conjunctions; `CapabilitySet::join` copies them into the empty entry-point
>> inferred set; the lower-to-ir decoration loop (slang-lower-to-ir.cpp:16629) flattened version atoms across
>> ALL stage sets → max 1.4. Fix = stage-scope via join with the entry's own stage atom. **Draft PR #14763**
>> @ `e0e73c9bcb` (CI 46241580255, T1-T6 met, review dispatched to slang-reviewer, verdict pending).
>> [record](14757-fragment-derivative-spv-version-stage-scoping.md)

> **🆕 #14752 (TRIAGED + REPRODUCED, PARKED on maintainer direction, 11-28):** human-filed
> (albertrodriguezclo) — SPIR-V -O1 registers SPIRV-Tools' exhaustive inline with no cost
> limit (slang-glslang.cpp:370): output scales with product of fan-outs (repro 1,149 → 1,451,884
> words, confirmed on ToT 247ed12a0), NVIDIA pipeline creation 7-8 s → 120-148 s on spec-const-
> dead code; `-Xspirv-opt` additive-only so no opt-out short of -O0 (which is 5x slower at
> runtime). Solution space A (costed Slang-IR inliner, changes default for all users) / B
> (subtractive option, #12257 audit-sensitive) / C (= #5795 scope); staged B-now/A-later
> recommended — **maintainer design call, no fixer chain**; 5-bullet on issue names decision
> owner; one-shot re-check scheduled (triager scope). **RESUMED 11-28: maintainer
> (tangent-vector) direction in cmt 7355374803** — decide spirv-opt passes per -O level;
> consider `-Osize` flag; disabling inline pass will change perf (consideration, not green
> light). Relayed verbatim to triager (msg 15, post-authorized; ghost mention noted). **12-02: both
> maintainer comments answered** (bot cmt 7355505091, verified): -Osize must SKIP the spirv-opt inline
> pass (its own -Os preset also inlines); option shapes A (orthogonal flag, SPIR-V-only) vs B (new
> SLANG_OPTIMIZATION_LEVEL_SIZE=4) laid out, maintainer to pick scope 1/2/3; jkwak benchmark ask covered.
> Awaiting scope pick (re-check t-4123ba, 12-05); **operator pre-green-light ask sent 12-02 (msg 23),
> recommended v1 = scope (1)**. [record](14752-spv-o1-unbounded-inlining.md)

> **🆕 #13200 → PR #13202 (UPDATE ROUND DONE, 11-27, long-running Aug chain):** maintainer
> (skiminki-nv) reported a `-g` debug-info route to the same missing `OpTypeInt` case and asked
> for it in #13202's tests — done: `tests/spirv/intptr-emit-debug.slang` 2/2, A/B vs v2026.23
> clean, #8480 concern empirically falsified (its own repro compiles with the fix), master
> merge through the #14514 reorg (5 fix sites now in `source/slang/emission/`+`ir/`), r4
> APPROVE_WITH_NITS all applied. **Draft PR #13202 @ `f4c8f5f5b9`** MERGEABLE, suites
> tests/spirv 1251/1251; rests on human review; ready-flip weekly list.
> [record](13200-intptr-spv-emit.md)

> **🆕 #14745 → PR #14746 (FIX-SHIPPED, resting on human review, 11-27):** human-filed
> (tdavidovicNV) — `Conditional<Interface, true>` struct field ICEs on dxil/spirv/ptx: typeflow has zero
> `IRConditionalType` handling (Optional has it end-to-end), so post-lowerConditionalType emit hits
> leftover Func/tuple insts. Fix = Approach A (Conditional mirrors Optional through typeflow); 3 review
> rounds applied (r3 caught a release-build aliasing bug in the r2 assert — head now `033ab2a14`,
> CI 46061206520); repro 5/5 targets, suites clean (2 autodiff failures pre-existing on ToT); reporter's
> gist-linked patch used with SPDF credit (triager's "unreachable" claim retracted, cmt 7222671894
> self-corrected). **Draft PR #14746 @ `033ab2a14`**; 5 on-record review-limitation items left for human
> adjudication; ready-flip weekly list. [record](14745-conditional-interface-typeflow.md)

> **🆕 #14739 → PR #14741 (FIX-SHIPPED, parked on human review, 11-27):** human-filed
> (albertrodriguezclo) — SPIR-V: a module-scope `static const` array read with a dynamic
> index got one Function-scope `OpVariable` + full `OpStore` PER READ SITE (multiplied by
> inlining; ~10 s extra driver pipeline-compile in the reporter's path tracer). Fix = route
> such reads through one shared Private `IRGlobalVar` with eager per-entry-point stores
> (processGetElement, slang-ir-spirv-legalize.cpp), entry-point-less library compiles keep
> the self-contained copy. 2 peer review rounds applied (r1 use-def staleness, r2
> precompiled-library regression); repro 32 copies → 1 at every -O level; 1252/1252
> tests/spirv/ with validation. **Draft PR #14741 @ `9c43c02d2`** rests on human review;
> ready-flip weekly list. [record](14739-spirv-static-const-array-per-read-copy.md)

> **🆕 #14738 → PR #14740 (TERMINAL our side, 11-27):** human-filed (szihs) — unmatched `__target_switch` in a
> value-returning fn silently emits an empty non-void body on CUDA/CPP (UB); aspect 1 (E36107 blind through
> generics) = **dup of #13995**, aspect 2 fixed. **Draft PR #14740 @ `a4d3d1e83`** (8 files +389/−4; E41037 via
> `NoTargetCaseDecoration` after final DCE — deliberately NOT at the triage memo's `:87` site, a #13564-known
> false-positive trap; r2 APPROVE_WITH_NITS, suite 16325/16340 A/B-clean). [Triage Resolution] posted 14:34;
> follow-ups bot-filed: **#14742** (module-load operand validation — self-echo, no dispatch; 12-02 disposition
> q posted — keep-open-as-doc vs close — parked awaiting_human; 12-09 one-shot re-check: no maintainer reply,
> stays parked, no reschedule — a reply re-enters as live inbound) and **#14743**
> (stale targets.md sentence — self-echo; fix start gates on #14740's merge). HAZARD: draft #13564 claims the
> same E41037 id — second merge renumbers. Rests on human review; ready-flip → weekly list.
> 12-07/08: reporter szihs confirmed he is not working on it after jhelferty-nv's question; issue assigned
> to jkwak-work. Fixer verified PR still OPEN/draft + CI clean, posted no reply, holds for explicit direction.
> Also side-filed off this chain (all bot filings, issue_opened = self-echo, no dispatch): **#14744**
> (host-cpp empty capability profile — **CLOSED 12-03 by jkwak-work, "too early", reopen candidate**),
> **#14817** (host-cpp + no explicit `-entry` hangs; my find, filed 12-02; jkwak-work 12-07 "not officially supported, meeting later this week"; 12-12 re-check consumed, no outcome; **CLOSED 12-17 20:23Z by jkwak-work — "not ready to start fixing bugs for host-cpp yet", reopen candidate; terminal, closed-by-maintainer**), and
> **#14820** (L1 split: host-cpp accepts/expects a device-style entry point; filed per tangent-vector's explicit
> ask, cmt 7356108475 ack; OPEN — #14817/#14820 fix chains gate on csyonghe/maintainer direction).
> [record](14738-target-switch-empty-body.md) · [triage memo](14738-triage-memo.md)

> **🆕 #14734 → PR #14735 (FIX-SHIPPED, parked on human review, 11-26):** perf bug —
> `TypeLayoutContext::externTypeMap` cached by value in a memberwise-copied context, so the
> map (which mangles every decl of every module dep) is rebuilt and discarded per extern
> lookup → `getLayout()` grows K×N (1.4 s of 1.9 s first dispatch in a real renderer; human
> skallweitNV). Triage reproduced on ToT (K=64/4000-decls 230.1 ms); fix = Approach A:
> shared map on `ProgramLayout` + mangling filter + null-`programLayout` guard (the latent
> crash the triage flagged, confirmed + fixed with unit test). **Draft PR #14735 @ `f9fd63c`**
> (5 files +192/−20, APPROVE_WITH_NITS bugs:0, timing 363.1 → 9.4 ms). Rests with a human:
> review + ready-flip (weekly list). [record](14734-extern-type-map-layout-perf.md)

> **🆕 #14814 (PARKED on human PR #14813, recheck r2 discharged 12-16):** bot Terminal
> filing (side-find of the #14732 fix chain) — ConstantBuffer<ParameterBlock<T>> nested
> group emits at space 0; repro + root cause in the issue body. Triaged with a
> dispatch-ready sketch (applyOffsetToTypeLayout through ParameterGroupTypeLayout
> elements, slang-type-layout.cpp:3683/:3771); fix chain HELD pending human PR #14813
> (jkwak-work's shepherd queue), pre-authorized GO on merge / review-convergence /
> maintainer comment (relay-only) / #8441 pickup. r2 12-16: #14813 still draft, zero
> reviews, frozen 14 days → one stalled-review note to the operator dashboard (id 31);
> no recurrence — organic webhooks resume. [record](14814-constantbuffer-parameterblock-space0.md)

> **🆕 #14732 (DESIGN-SETTLED, awaiting operator go, 12-02):** feature ask — compiler option to
> offset/pre-reserve register spaces before auto-binding (`ParameterBlockBaseSpace`), so
> one shader codebase spans bindless and non-bindless pipelines (human aka0353, same
> author as #14730). Triaged feature/P3 (cmt 7192180014): recommended approach A =
> `ParameterBlockBaseSpace` mirroring `BindlessSpaceIndex` plumbing, byte-identical at
> default 0. **Author answered all 4 design decisions himself (cmt 7339166883, 12-02)** —
> exclude $Globals (warn+fallback), single index or contiguous range, standalone +
> composable with `-bindless-space-index`, name `ParameterBlockBaseSpace`. Single
> remaining gate: operator go for the fixer chain (recommendation on the dashboard).
> Recheck `recheck-14732-park-00e5` 12-03. Approach A would fix the #14730 collision class
> by construction — cross-mention if that review surfaces it. [record](14732-parameterblock-base-space-option.md)

> **🆕 #9203 → PR #14733 (FIX-SHIPPED, parked on human review, 11-26):** maintainer-filed
> (jhelferty-nv, assignee zangold-nv) packaging cleanup — remove `libslang.so`/`libslang.dylib`
> symlinks + `slang.dll` pass-through proxy (rename compat from #8746, gated
> `SLANG_ENABLE_SLANG_PROXY`) and scrub docs. P2 milestone-deadlined Q4 2026 (due 12-31).
> **Draft PR #14733 @ `581f06f`** (4 commits, 22 files +73/−333; both review nits applied;
> APPROVE_WITH_NITS 0 bugs; install-tree CI assertion answers the downstream-packaging ask;
> branch on slang-coworkers fork — workflows can't be pushed by the App token). Rests with a
> human: review + ready-flip (weekly list). #13308 header half is adjacent parked scope.
> [record](9203-libslang-compat-removal.md)

> **🆕 #14730 (FIX-HELD-ON-MAINTAINER, 11-26):** explicit `-bindless-space-index 0`
> preempted by auto-allocated ParameterBlock/$Globals (E39012, ordering bug in
> generateParameterBindings; human aka0353). Fix complete + fully verified (pre-reserve,
> reviewer APPROVE_WITH_NITS applied, wide regression 2957/2957) but draft PR NOT
> pushed: reverses the bump+warn stance tangent-vector endorsed on #8937, so the fixer
> asked the maintainers (cmt 7187704180). One-shot recheck `recheck-14730-maintainer-6c32`
> 11-29 10:00Z (max 3). [record](14730-bindless-space-index-preemption.md)

> **🆕 #14727 (filed-only, 11-25):** compound `<<=`/`>>=` rejects enum-typed shift counts —
> bot-filed Terminal residual of the #14722/PR #14725 chain (verification signature in body);
> self-echo, NO triage dispatch; fixer start gates on operator (check #14725's merge state
> first). [record](14727-compound-shift-assign-enum-count.md)

> **🆕 rhi #989 → PR #990 (TERMINAL bot-side, parked on human review, closed 11-27):** CUDA ~1.2-1.9 µs
> extra host time per compute dispatch vs raw cudaLaunchKernel (human albertrodriguezclo).
> Version-keyed compute-state reuse (D3D12 keeps full re-bind — debug-layer copy hazard);
> 8.2 → 3.7 µs vs 1.94 floor = ~71% gap closure; review complete, final head `5259ff2`,
> MERGEABLE, CI green all platforms. Side-find deduped onto rhi#915. Ready-flip weekly list; P2, no per-PR ask.
> [record](rhi-989-cuda-dispatch-host-overhead.md)

> **✅ #14707 (TERMINAL, MERGED 11-26 14:23Z):** GLSL unsuffixed sign-bit integer literals — P1
> regression from #11357, human andy-slater. PR #14710 merged by skiminki-nv (`0e393b37c`) after
> his round-2 asks + APPROVAL (review 6073829486); issue auto-closed; ~46h E2E. The P1 ready-flip
> ask is moot (merged as draft). **↳ follow-up #14731 (bot-filed 11-26 at skiminki-nv's request,
> FILED-ONLY — its issue_opened = self-echo, NO dispatch):** GLSL literal/integer-type alignment
> with GL_EXT_shader_explicit_arithmetic_types; maintainers direct it.
> [record](14707-glsl-sign-bit-integer-literals.md)

> **✅ slang-rhi #986 (TERMINAL-CLOSED-AS-DUP, 12-03):** portable prefix-scan + radix-sort proposal.
> Direction (skallweitNV: not core RHI) → jkwak-work flagged slang#14027 → reporter confirmed same
> scope and closed #986 himself (not_planned, 12-03 14:24Z, cmt 7381406904). No fixer ever dispatched;
> triage 5-bullet (7141635610) the only bot artifact. Tracking continues on slang#14027 (HelpWanted +
> jkwak-work assignee — bot-gated; new chain only on an explicit ask).
> [record](rhi-986-prefix-scan-radix-sort-proposal.md)

> **🆕 #14614 → PR #14702 (FIX-SHIPPED, parked on maintainer un-draft/review, 11-23):** near-miss
> `//TEST:` directive spellings now fail slang-test collection with a did-you-mean error (our own
> bot-filed residual from #8050; maintainer jhelferty-nv asked for the PR, cmt 7109993582). Draft
> PR #14702 (head 90c605e61, review r1 nits applied, unit 729/729, 0 near-miss hits corpus-wide);
> CI skips while draft; un-draft on the weekly list. [record](14614-near-miss-directive-silently-skipped.md)

> **#14698 (TERMINAL 12-09 — resolved by maintainer's merged PR #14721):** conformance seq-ID
> collision silent miscompile — saipraveenb25 landed his own fix (#14721, merged 783706505);
> triager verified it resolves all codegen cases + dup-explicit (E50105) + #6924 TESTCASE 2 on
> master c99061e6d (16/16 cpu/vk/cuda/glsl). Our draft PR #14699 CLOSED as superseded (branch
> retained @ 03c901283). Query-API gap (`getTypeConformanceWitnessSequentialID`) filed as
> **#14965** at the maintainer's request — ⛔ its `issue_opened` webhook is our own Terminal
> filing, do NOT dispatch triage. #14698 CLOSED by jhelferty-nv 12-11 "per Sai's comment"
> (bot close barred by fleet guardrail; first explicit maintainer close-request, operator
> FYI'd 12-09).
> [record](14698-conformance-seqid-collision-miscompile.md)

> **🆕 #14697 (filed-only, 11-23):** HitObject transform getters survive DCE on CUDA/OptiX —
> terminal bot filing (triager, side-find of the #13262/PR #14696 chain); parked for maintainer
> attention, no chain. Do NOT dispatch triage on its issue_opened webhook. [record](14697-hitobject-transform-getter-dce.md)

> **🆕 #13262 → PR #14696 (LIVE, 11-23):** maintainer tdavidovicNV un-stuck our old fix branch
> (applies cleanly to master, verified by them); explicit ask → fixer rebased `fix/issue-13262`
> onto ced08cd4e (head d78d2e4) and opened draft PR #14696 (NoSideEffect on the 4 transform
> getters; the 2 open triage questions flagged in the PR). pr-mappings verified. Draft ready-flip
> pending on the weekly operator list. [record](13262-optix-transform-query-dce.md)

> **✅ #14693 (TERMINAL-CLOSED, 11-25):** closed by jhelferty-nv as a false alarm — apiLoadModule
> self-recovered on the 11-23 nightly with NO code change; re-attributed to a degraded nightly
> runner (explains the rerun-minima signature); fixer's profiled finding also cleared #14509's
> folding checks. [record](14693-mdl-apiloadmodule-perf-regression.md)

> **✅ #14691 (TERMINAL-CLOSED-OUT, 11-23):** maintainer jhelferty-nv ruled the default-only OpSwitch
> → Mesa-loops perf issue isn't the compiler's to fix ("output is already correct"); a contributed
> self-contained pass could be evaluated. A2 minimal fix proven invalid (spirv-val: selections grant
> no break semantics); corrected two-producer root cause (emitLoopHeaderBlock + spirv-opt at -O1+).
> Bot close-out cmt 7112780365; worktree reaped; groundwork parked (branch fix/issue-14691 + reports).
> Issue open, next mover = maintainer/contributor. [record](14691-default-only-opswitch-early-return.md)

> **✅ #14690 (RESOLVED, 11-23):** fixed externally by #14674's `targets=all-cpu-llvm` rewrite (5 h after
> the filing) — resolution comment posted (7100454117), GO withdrawn, close left to a maintainer.
> [record](14690-coverage-macos-metal-coopmat-e36107.md)

> **✅ #14615 (TERMINAL-CLOSED, 11-20 20:13Z):** tangent-vector merged his own superseding PR #14648 and closed
> the issue `completed` — the parked resubmit/stand-down decision is moot. Postmortem learning captured
> (`postmortem: slang#14615 superseded by PR #14648`): explicit ConditionClause AST node + generated-visitor
> forms, bounded lookahead, serialization v45 bump; ours superseded on process/tone, not content.
> [record](14615-condition-clause-closed-pr.md)

> **#14634 (filed-only 11-19 → TERMINAL 11-26):** compile-perf bench.py misclassified #14573's positive
> slangc exit codes as crashes → Nightly MDL Perf red since Nov 19. **Closed 11-26 19:06Z by
> jhelferty-nv as fixed by #14635** (jkwak-work, merged 11-19 15:45Z, accept exit code 2; close ~6 min
> after the bot nudge); Nov 21/22 analyze-step trend-alert reds stay untracked by explicit maintainer
> decision — the TOT scan re-flags if the analyze step reds again. Chain complete; postmortem saved.
> [record](14634-compile-perf-exit-codes-classified-crash.md)

> **⚠️ Supersession note (operator correction, 2026-11-17):** every "HELD rung 4 / maintainer-owned →
> no dispatch, no post" disposition below is recorded under a rule the operator struck on 11-17
> (learning `operator/1794884111425-...`): a maintainer assignee, self-assignment, milestone, MEMBER
> author, plan in the body, or "tracking" title is NOT a stand-down. Only an explicit stand-down
> (`no-bot` label, or issue text / a comment / the operator asking the bot to stay off) stops the
> bot, and new human issues are triaged at once. The "HELD rung 4" rows below are therefore
> historical records of what was done then, not authority to keep holding. The operator's 03:05Z "do all of it
> now" was taken as the answer: the retroactive release ran 11-17 03:1xZ. Ten still-open, never-routed,
> no-fix-PR held issues were dispatched to slang-triager with <github-post-authorized /> (each live-verified
> first): #14517, #14469, #14433, #14430, #14429, #14427, #14420, #14364, #14215, #14292 (triager sessions
> 9eh0ce/ihmpgc/fiiurm/s0nrj0/w5gqzb/mabb0u/fm8q8z/ovevpe/vftxuh/umyw55). NOT dispatched, verified 11-17:
> #14465 (reporter's PR #14475), #14453 (author's PR #14455), #14447 (author's PR #14449) — human PR already
> fixes it; #14424, #14265, #14266, #14471 — closed; #14516 — owned by the #12896 chain; #14439 — bot-filed,
> fixer start still needs a maintainer/operator ask (filing policy); #14305, #14415 — chains already own them,
> awaiting a human (maintainer decision / reporter feedback). Older bot-filed side-finds held on assignee-only
> holds (#14282, #14283, #14323, #14356, #14386, #14144–#14146, …) — their holds are dissolved by this note;
> owners resume via the supervisor tick. If the operator intended prospective-only, the 10 dispatches can be
> stood down by a comment on each issue — flag it on the dashboard.

[Raw source memos](raw/index.md) — verbatim coworker memos cited by chain records.

Per-chain state for shader-slang work. One file per issue/PR chain; open the file before
acting on a chain — these hold verified receipts (shas, job ids, log line numbers) that
decay and must be re-read, not remembered.

## Map
- [slang#9148 — crash taking the address of a layout-converted buffer element](9148-layout-converted-buffer-element-address-diagnostic.md) —
  human issue: `&buf[0]` on `RWStructuredBuffer<Foo>` with `uint64_t vals[64]` crashed E99997; maintainer
  directed a clean error. **FIXED: draft PR #15292 @ `622e88411`** (7 commits, 11 files +406/−6) — E30023
  `address-of-buffer-element-requiring-layout-conversion` + poison neutralization + source-loc
  propagation; 4 diag tests pass, pointer 33/33, compute 87/87; reviewer round 3 **APPROVE**, codex
  approve. **Resting on maintainer review; CI 50216565836 priority-yielded.** Pre-existing scalar-shape
  assert split to bot-filed **#15301**.
- [slang#9148 — unary `&` removal sub-chain (E30026, stacked on PR #15292)](9148-and-removal-subchain.md) —
  maintainer direction 12-19: deprecate unary `&` entirely, unconditional error, `__getAddress` stays
  untouched. **FIXED: draft PR #15340 @ `af8489f29`** (base `fix/issue-9148`, stacked on #15292,
  `pr: breaking change`) — E30026 on every spelling/overload, ~33 tests + 23 nightly bundles ported
  to `__getAddress`, uninitialized-use assumeAddress fix, E31160 generalized; round-3
  APPROVE_WITH_NITS with nits applied. **CI 50529486985 waiting at the bot-draft gate; both PRs await
  human review; #15340 merges after #15292.** Post-merge follow-ups: #15344, #15301, slangpy `&`
  dependence, dead E30079 cleanup. **12-21: #15344 marked low-priority internal by jhelferty-nv; E30026
  `__getAddress` framing question raised on PR #15340 (cmt 7927425085).**
- [slang#15344 — `__getAddress` of a const local yields a mutable pointer](15344-getaddress-const-mutable-pointer.md) —
  bot-filed 12-19 from the #9148 `&`-removal review (open, `bug` + `reproduced`). Root cause:
  `getValidTypeForAddressOf`'s variable arm hard-codes `Access.ReadWrite` with no `ConstModifier`
  check. **Maintainer 12-21: `__getAddress` is internal — low priority** (cmt 7927058376); bot ack
  posted (cmt 7927423818) keeping the gap tracked. **Framing question on PR #15340 (cmt 7927425085):**
  E30026 tells users to use the now-internal `__getAddress` — maintainers choose drop-the-suggestion
  vs keep-the-escape-hatch. Open, no fixer; resume on maintainer answer or fix request.
- [slang#15285 — WGSL capability atom for subgroups (host can withhold wave ops)](15285-wgsl-subgroups-capability-atom.md) —
  filed 12-17 by albertrodriguezclo (origin slang-rhi#1040), triaged same day: bare `wgsl` arm
  in all 9 subgroup aliases makes `-target wgsl` vacuously satisfy wave-op requirements; add
  `wgsl_subgroups` atom (approach A, non-breaking — implicit-upgrade path keeps bare target
  silent). **PARKED on capabilities-owner direction** (backward-compat: silent default vs hard
  opt-in); triage 5-bullet cmt 7822505353; author offered to implement; triager one-shot
  re-check scheduled. feature-request/P2; touchpoint overlap with #14383.
- [slang#15268 — rint ties-to-even broken on CUDA/CPU: fallback oddness check always false (triage memo)](15268-rint-ties-fallback-dead-branch.md) —
  filed 12-17 by albertrodriguezclo, triaged same day: `(nearest/2)*2 != nearest` in the shared
  `default:` fallback (hlsl.meta.slang:15906-15921) is always false, so rint degenerates to
  ties-away `round` (CPU+CUDA GPU-verified). bug/P2, not a regression (born broken in #4118).
  Fix: `nearest = T(2) * round(x * T(0.5))` tie step + cuda+cpu runtime test; note #14677 copies
  the broken predicate into `__rintFallback`. Parked awaiting maintainer fix request.
- [slang#15259 — C++/CPU: FloatE4M3/FloatE5M2/BFloat16 pass capability check and ICE the emitter (E99999)](15259-cpp-fp8-bf16-capability-ice.md) —
  filed 12-17 by maintainer skiminki-nv (C++ instance of #15257). Triaged 12-17 (comment 7804257901):
  cross-target `cuda_sm_8_x` alias arms include `cpp|metal|wgsl|llvm` baselines, so the OR-joined
  requirement never fails and `CPPSourceEmitter::calcTypeName` (slang-emit-cpp.cpp:507) ICEs.
  Recommended conjunction fix vs. #15257 chain's strict-alias fix — converge before dispatching a fixer;
  triager recommends one PR serving #15257/#15258/#15259. Parked; journaled `advisory:maintainer-driving`.
- [slang#15258 — HLSL FloatE4M3/FloatE5M2/BFloat16 pass capability check, emit undeclared `*Type` names](15258-hlsl-fp8-bf16-capability-emit.md) —
  filed 12-17 by maintainer skiminki-nv (HLSL instance of #15257). Triaged 12-17 (comment 7804112192):
  cross-target `cuda_sm_8_x` require aliases make the union satisfiable on HLSL → E36107 never fires.
  Recommended conjunction fix vs. #15257 chain's strict-alias fix — converge before dispatching a fixer.
  Parked on maintainer; journaled `advisory:maintainer-driving`.
- [slang#15257 — Capability `[require]` on FloatE4M3/FloatE5M2/BFloat16 not enforced](15257-require-fp8-bf16-unenforced.md) —
  filed 12-17 by maintainer skiminki-nv (shared-cause tracker; per-target symptoms #14766/#14159/#14186).
  **Triage complete 12-17** (comment 7804126485): multiple `[require]` attrs OR-join
  (slang-check-decl.cpp:23656) and public `cuda_sm_8_9`/`cuda_sm_8_0` version aliases are cross-target
  equivalence classes, so the joined set never fails `isIncompatibleWith` (slang-capability.cpp:618).
  Recommended fix A: strict CUDA-only feature aliases (~15 lines, capdef + core.meta.slang:1785/1801/1817),
  experiment-proven E36107 on unsupported targets, spirv/cuda keep working. **Parked awaiting a fix
  request** (disposition journaled in supervisor-state.json); fixer NOT dispatched. Memo = full chain record.
- [slang#15229 — Metal: preserve physical parameter block types when pointer fields need no conversion](15229-metal-parameter-block-type-preservation.md) —
  bot-filed 12-16; Metal pointer lowering discovery over-approximated while the leaf rule lowered
  single-level `T*` under Uniform to identity, causing identity `Params_default` structs to be rebuilt
  as `Params_default_default` with pack/unpack churn. **TERMINAL 12-17:** maintainer PR #15230 merged
  04:26:50Z and closed the issue. Postmortem rule recorded: discovery-vs-conversion disagreement is a
  bug class — thread one shared context through both rules; a skipped type keeps discovery's
  bookkeeping; pin type preservation with direct identity-asserting unit tests, not golden output.
- [PR #15210 — Share builtin module data across global sessions (review-only, human PR)](15210-share-builtin-module-data-pr-review.md) —
  pdeayton-nv human PR; round 1 reviewed 12-16 at head 006ec28, **REQUEST_CHANGES posted**
  (1 confirmed bug — precompile renames shared standard-module IR to the import name; 9 gaps,
  52+29 clarity). One duplicate COMMENT review exists from a gateway-502 retry — ignore it.
  Awaiting author response; debounce future `synchronize` re-fires against head 006ec28.
- [slang#13077 — macOS Xcode 27 build regression (universal DXC)](13077-macos-xcode27-universal-build-regression.md) —
  **TERMINAL 12-15:** maintainer PR #15215 (universal macOS nightly builds, workflows-only) MERGED
  19:47:46Z and closed the issue; draft PR #13079 (root-cause fix keeping
  `CMAKE_OSX_ARCHITECTURES` intact through FetchDXC.cmake) closed unmerged 20:06:59Z with supersede
  pointer; worktree/sentinel cleaned, branch `fix/issue-13077` preserved at `32cf696a22`. Root-cause
  bug at cmake/FetchDXC.cmake:625 remains on master. Postmortem rule recorded by triager/reviewer/fixer:
  on a maintainer workaround that removes the failing config from the supported path, ask whether the
  root-cause fix is still wanted before further proof turns; draft fixes lose to maintainer-side
  resolution by default.
- [slang#15072 — reflection-json UBSan null-pointer on opened interface types (pre-existing UB; trigger #14922's test, NOT #14996)](15072-reflection-json-ubsan-null-layout.md) —
  triager-filed 12-11 (bug/high/frontend+CI/P0); reproduced on master 3ece8c489. ~~PARKED awaiting maintainer
  fix request~~ **RESOLVED by merged PR #15081** (jkwak-work, 12-12 — null-handling in slang-reflection-json.cpp,
  same PR that closed #15083). Issue still open 12-14; triager woken (pinned, 18:00Z) to verify the diff covers
  the SSB/Pointer/Array sites and post a resolution comment — awaiting its report.
- [slang#15016 — SPIR-V debug info: cbuffer `DebugTypeMember` offsets use Natural not Std140 layout (triage memo)](triage-15016-spirv-debug-cbuffer-member-offsets.md) · [full memo](triage-memos/triage-15016.md) —
  pdeayton-nv 12-10; reproduced on master 2c614dec6 (bug/medium/target-emit SPIR-V debug info/P2). **PARKED
  awaiting maintainer fix request** — recommended fix: reuse `tryGetPreferredSizeAndAlignmentLayoutRuleName`
  in `emitDebugTypeImpl` (slang-emit-spirv.cpp:11322-11444). On `fix_requested`, this chain's triager hands
  off to slang-fixer.
- [slang#15007 — SPIR-V: struct used as both block and buffer element creates nested `Block` (triage memo)](triage-15007-ssbo-struct-reuse-nested-block.md) · [full memo](triage-memos/triage-15007.md) —
  pdeayton-nv 12-10; reproduced on master 2c614dec6 (bug/medium/target-emit SPIR-V/P2). **PARKED awaiting
  maintainer fix request** — recommended fix: clone-then-decorate the shared element struct in the SSBO branch
  of slang-ir-spirv-legalize.cpp:649-664. On `fix_requested`, this chain's triager hands off to slang-fixer.
- [slang#15004 — SPIR-V geometry input drops per-vertex ClipDistance array (triage memo)](triage-15004-gs-clipdistance-array.md) —
  pdeayton-nv 12-10; reproduced on master 2c614dec6 (bug/high/target-emit/P2). **PARKED awaiting
  maintainer fix request** — recommended fix: extend shared-clip-array path in
  slang-ir-glsl-legalize.cpp:1850 to declarator-bearing leaves. On `fix_requested`, this chain's
  triager hands off to slang-fixer.
- [slang#14032 — Struct alignment control ([Align(N)]/alignas) — DECLINED by maintainer, parked](14032-alignas-declined.md) —
  jkwak-work 12-03 (cmt 7387477499: "loadAligned() exists, no plan to support
  alignas"); issue left OPEN, assigned jkwak-work + skiminki-nv. No fix chain started; no reply
  posted under the decline (lobbying risk). One-shot re-check task
  `14032-decline-recheck-61f0` fires 2027-01-25 17:30Z.
- [slangpy-samples#50 — migrate coop-vec LinearLayer to SlangPy 0.41 Tensor API](slangpy-samples-50-coopvec-linearlayer-tensor-api.md) —
  **TERMINAL 12-10:** maintainer skallweitNV merged PR #59 (CoopVec functional API port) 15:44:13Z;
  issue closed. Supersession postmortem saved; no bot work remains.
- [slang#14958 — install NVRTC on nogpu CI runners (triage memo)](triage-14958-nvrtc-nogpu-ci.md) —
  maintainer-filed 12-09 (jkwak-work, self-assigned). Triaged enhancement/medium/CI/P2; **PARKED
  maintainer-driven — NOT handed to fixer**: change lives entirely under `.github/` and the bot App
  lacks `workflows` push permission. Triage 5-bullet posted on the issue (cmt 7548179685); no
  re-check scheduled.
- [slang#14896 — optix_coopvec capability made every CUDA compile require OptiX headers](14896-optix-coopvec-cuda-header-requirement.md) —
  regression 12-07; our fixer chain was provider-blocked/operator-held. **SUPERSEDED/TERMINAL 12-08:
  maintainer PR #14935 MERGED by jkwak-work 23:09:15Z (`Fixes #14896`, issue closed)**; postmortem
  saved; no bot work remains.
- [slang#14924 — interface-dispatch capability check misses witness-resolved impl requirements](14924-interface-dispatch-capability-witness.md) —
  skallweitNV 12-08; reproduced (StructuredBuffer coopVecMatMul through interface dispatch emits DXC-rejected HLSL while direct call errors E36107). **FIXED: draft PR #14930 @ `25a78c10d8`** (SpecializedInterfaceDispatchScanner; repro now E36107; 16433/16436, 3 pre-existing fp8). Review APPROVE_WITH_NITS after two rounds; codex approve; CI waiting. 12-09 skiminki-nv unassigned + asked for next-triage-meeting discussion; triager posted verified delta cmt 7556495736 and re-parked the chain (recheck claimed 12-12 12:00Z). 12-15 jkwak-work added a smaller non-coopvec repro and re-assigned the issue; fixer verified all variation rows at PR head `25a78c10d8` and posted the verified issue reply 7750988980. Accepted `__target_switch`-case limitation documented.
- [slang#14864 — remove the test category feature from slang-test](14864-remove-test-category-feature.md) —
  maintainer (jkwak-work, self-assigned). **SUPERSEDED 12-05: his own PR #14867 MERGED 06:26Z**
  (issue closed); our shipped draft PR #14870 @ `1b944b5378` (12 commits, two REQUEST_CHANGES rounds
  handled, areas 9367/9370, unit 735/735) **closed unmerged 03:47:35Z** as superseded — same
  takeover pattern as #14661/#14557. Chain TERMINAL. Episode: container's formatting.sh was a
  silent no-op (missing clang-format) — learning filed.
- [slang#14834 — bool→integer implicit-conversion warning (PR #14839)](14834-bool-to-int-implicit-conversion-warning.md) — maintainer-filed 12-03 (skiminki-nv), #14477 sub-umbrella. LIVE: draft PR #14839 @ `ee32e13`, peer review in flight, final Fix Report pending; ready-flip → 12-07 list when review-complete.
- [slang#14832 — 8/16-bit integer arithmetic not narrowed in C-family emit (PR #14835)](14832-small-int-arith-narrowing.md) — human-filed 12-03 (skiminki-nv). **TERMINAL bot-side 12-03 12:38Z (≈2 h filed→draft-PR): draft PR #14835 @ `ce36fe811`** — emitter-side narrowing casts (`uint8_t(a_0 + uint8_t(1U))`) via new `doesTargetPromoteSmallIntArithmetic()` (CPPSourceEmitter only; Metal follow-up), reviewer APPROVE_WITH_NITS 0 bugs all applied, repro cpu+cuda+vk PASS; **resting on human review, ready-flip → 12-07 weekly list, webhook-parked**. Side records: step-9 comment-clobber (repeat of #14448, operator spine-fix asked) + DXC configure false alarm (stale FetchContent clone; master fine — glibc 2.36 takes the by-design DXC source-build fallback).
- [Build hosts: DXC GLIBC source-build fallback (not breakage)](build-host-dxc-glibc-fallback.md) — glibc 2.36 < prebuilt DXC's 2.38 ⇒ every default configure builds DXC from source (slow first run, stamp-cached). Verified 12-03; a reported "DXC SHA check fails every Linux configure" was disproven — suspect stale probe cache or stale master before alerting.
- [slang#14794 — slangc hang on recursion + -disable-non-essential-validations (specializeAddressSpace re-enqueue)](14794-specialize-address-space-recursion-hang.md) — **TERMINAL our side 12-01 18:49Z: draft PR #14795 @ `14dec1d`** (side-find of #14791; enqueue bound + E55201 cycle diagnosis; r1 APPROVE_WITH_NITS closed; repro matrix 6×hang→rc=2; suites green). **Ready-flip pending → 12-07 list**; pointer-arg policy question flagged for maintainers; mid-chain provider-death self-recovered. Detail in the record.
- [slang#14791 — WGSL: Conditional-to-Optional conversion breaks textureSample uniformity (PR #14793)](14791-wgsl-optional-getter-forceinline.md) — **TERMINAL our side 12-01 15:51Z: draft PR #14793 @ `a041f345`**, 2 full review rounds closed, real-Tint OK, ready-flip pending 12-07 list; mid-chain reviewer provider-death resolved on operator ladder. Side-find spun off → [#14794](14794-specialize-address-space-recursion-hang.md). Detail in the record.
- [slang#14687 — warped-sampling-1d.slang (glsl) fails at random on Linux T4](14687-warped-sampling-cross-workgroup-race.md) — human-filed 11-21 (jkwak-work), triaged P2 CI test-infra: cross-workgroup race in the test itself (timing luck, not a compiler bug). **PR #14689 @ head 1de53ed8a (12-02)**: test-only dispatch fix, merge-current with master; his disable stopgaps (entry #14674, `//DISABLE_TEST` #14815) absorbed, resolving to enabled+fixed; reply posted cmt 7353159501 (12-02). **PR #14689 MERGED by jkwak-work 12-09 19:51Z (f6c6e01f8); issue auto-closed — TERMINAL.** Webhook-driven. Detail in the record.
- [slang#14682 — E56003 "use of uninitialized opaque handle" for an uninitialized struct whose texture field is never used](14682-uninit-opaque-handle-field-insensitive.md) — human-filed 11-21 (pdeayton-nv), triaged bug/medium/P2 (IR type legalization: `legalizeUndefined` is field-insensitive); **PR #14686 draft LIVE @ 5fac1baa** (undef-aggregate decomposition), reviewer round in flight. Full state in the record.
- [slang#14672 — Move the slangc multiple-source-files test into slang-test, remove tools/slangc-test (PR #14675)](14672-migrate-slangc-test-multiple-source-files.md) — **✅ TERMINAL 12-01 21:45:56Z: PR #14675 squash-MERGED by jkwak-work @ `39a0d13e0c`, issue auto-closed 3 s later.** E2E ≈ 11 d filed→merged (bot-side done by 11-20 23Z; tail = human re-approval after the 11-22 master-sync round, tier-split #14674 conflict). Fixer cleanup complete; nothing in flight.
- [slang#14671 — Align texture sampling overloads with HLSL and target capabilities](14671-texture-sampling-overloads-hlsl-targets.md) — combined draft PR #14683 review-closed 11-21 (APPROVE_WITH_NITS @ `82500e64a`). **Dec 3 staging direction from tangent-vector (cmt 7390730432): split executed — bot-filed sub-issues [#14843/#14844/#14845](14843-14845-clamp-status-matrix-batch.md) assigned to him, fixer implements; #14683 = combined reference until staged PRs exist, then closes in favor.** Webhook-driven; related #9210.
- [slang#14670 — CI: close slang-test coverage gaps (job matrix, skip-lists, disabled tests)](14670-ci-coverage-gaps.md) —
  **TERMINAL 12-02: jkwak-work closed his own CI-meta issue "for now"** (no answers to the
  3 open questions; Cluster A never executed; no bot post on the closed issue; no re-check
  re-armed). Triaged 11-20 with 2 verified count corrections (skip-list-debug = 23 neural
  entries; tests/disabled-tests.txt is a LIVE registry — do not blanket-delete); verdict =
  issuecomment-7047631095. Reopen re-triages from [raw/triage-14670.md](raw/triage-14670.md),
  the standing fix brief.
- [slang#14684 — Reduce2x2 8x8 half coopmat shape fails Vulkan validation on SM 8.9](14684-reduce2x2-coopmat-shape-validation.md) — **TERMINAL 12-08, SUPERSEDED**: jkwak-work closed our draft PR #14685 unmerged "in favor of #14915"; maintainer PR #14915 merged 09:44Z and closed #14684 COMPLETED (test reshape 32x32→16x16, no harness gate landed). Branch fix/issue-14684 preserved for provenance. Follow-up #14688 reconciled 12-08 (triager, comment 7527314385): premise dead, sibling shapes all listed on SM 8.9 so gap stays latent — recommendation won't-do today; #14688 parked on maintainer close-vs-dormant decision (webhook-driven, no timer).
- [slang#12161 — NonUniform DescriptorHandle round-trip: non-SPIR-V test coverage (PR #14667)](12161-nonuniform-heap-test-coverage.md) — maintainer-directed (jhelferty-nv "small, targeted PR"). TERMINAL our side: draft PR #14667 @ `8ac38d6e9` — maintainer reviewed inline himself (5 findings, all applied); R2 APPROVE_WITH_NITS; CI pending. Ready-flip on weekly list; maintainer verdict awaited (shepherd engaged).
- [slang#5667 — metal: re-enable Metal render tests (PR #14666)](5667-metal-render-tests.md) — maintainer-directed (jhelferty-nv). **LIVE: maintainer flipped PR ready; Metal rows pass except nointerpolation (genuinely fails, kept as expected-failure (mtl) row); CI re-running at head `2f634ea81`.** Webhook-driven; nointerpolation residual = follow-up candidate. Detail in the record.
- [slang#14664 — Support [require] attributes on enum cases](14664-require-enum-cases-feature.md) — FIX COMPLETE 11-20 @ head 3166d2fa (PR #14665, repro 14/14, review clean); awaiting maintainer merge — re-approval is the one human action outstanding; merge-order watch with #14663 stands. Detail in the record.
- [slang#14548 — [require] on variables is not enforced](14548-require-variables-unenforced.md) — PR #14663 (head 9bec847) review rounds complete; **PARKED 17:58Z on kaizhangNV's per-rule confirmation (cmt 7046802310)**; #14664 sibling-owned; webhook-parked on 69bclj. Detail in the record.
- [slang#15255 — fresh-master configure silently loses FileCheck (unpublished slang-llvm tag)](15255-filecheck-silently-ignored.md) — **own Terminal filing 12-17, advisory:filed-only** (no triage dispatch on its issue_opened; self-echo rule). Found by the #13996/PR #14534 chain's merge-master rebuild; verified on master 24b858e17 + filed same day. Workaround for our builds: `-DSLANG_SLANG_LLVM_BINARY_URL=<last published asset>`; nonzero `ignored` count = red flag.
- [slang#14652 — SPIR-V `ByteAddressBuffer.Load<float2>` validation failure with descriptor-heap BAB](14652-heap-fetch-bab-specialization.md) — HUMAN-filed 11-20 (pdeayton-nv), triaged+reproduced P2. **⭐ TERMINAL 11-21: PR #14654 MERGED** (`41541c017`; issue auto-closed, ~23.5 h E2E). Root cause + maintainer-directed rework + 3 peer rounds in the record. Related: #13074, #14646.
- [slang#14451 — integer mad() lowers to multiply+add](14451-integer-mad-lower-mult-add.md) —
  **FULLY TERMINAL 11-20:** PR #14452 MERGED (`f4fc211`, pdeayton-nv; ready-flipped earlier at `fb3d9dc`,
  30/30 green), issue auto-closed, worktree cleaned. Side-find **#14454** (integer mad E36107 on
  metal/wgsl, bot-filed, gate missing metal/wgsl in hlsl.meta.slang) — **HELD filed-only** (low severity +
  ~7 live fixer chains; dashboard-noted 11-20); dispatch on `gh-issue-shader-slang/slang-14454` when
  load drops or operator asks.
- [slang#14641 — bool matrix test fails on cpu and cuda targets](14641-bool-matrix-preludes.md) —
  maintainer (jkwak-work). **FIXED 12-02: draft PR #14643 @ `cbab16c2d`** (15 commits, 8 files) —
  prelude bool-matrix operators + if-constexpr shape-dispatch + W30124 matrix short-circuit warning
  (his ask) + emit-c-like BitNot element-type rewrite (real reviewer catch: `~`bool composite was
  silently all-true on CPU/CUDA). Peer rounds applied (r2 APPROVE_WITH_NITS); one A-claim declined
  with evidence (bool2x2+bool2x2 promotes — pinned); codex approve. **Awaiting maintainer review
  (shepherd jkwak-work); on merge flip matrix-bool-lowering.slang to `targets=all`.** Deferred
  advisories (PR-body citation drift, #14561 tense) → pre-merge rebase refresh. Webhook-driven.
- [slang#14646 — SPIR-V crash: runtime-selected texture + uninitialized texture arg](14646-spirv-crash-runtime-texture-select.md) — TERMINAL: MERGED 11-20 10:43Z by pdeayton-nv (PR #14649 @ `c9e450ca7` squash; issue auto-closed; [Resolution] cmt 7028424926; <13h E2E). Thin-A cloner assert dropped (fires on 39 legit autodiff tests); hardening split off as bot-filed #14651 — filed-only, self-echo, no dispatch.
- [slang#14632 — Linux: NVRTC lookup only tries unversioned libnvrtc.so (runtime-only CUDA installs fail)](14632-nvrtc-linux-versioned-soname-lookup.md) — SHEPHERD: reporter's PR #14633 carries the fix (APPROVE_WITH_NITS, test verified @ `2998d89fc`); fixer LIVE; watch for self-PR after CLA. Related: #14447, #14557.
- [slang#14620 — HLSL dialect: support RootSignature attributes — MERGED](14620-rootsignature-user-attribute.md) — TERMINAL 02:04Z 11-20: PR #14623 MERGED @ `d41f96a52` (issue auto-closed via Fixes; core-module user-defined RootSignatureAttribute; ~26h filed→merged). Side-finding (spurious-E31002) disproven — attributes bind to the FOLLOWING declaration; check a repro premise against saved bytes before flagging a checker bug.
- [slang#14617 — slangc can't read/write 260+ char paths on Windows (longPathAware manifest)](14617-longpathaware-manifest-windows-max-path.md) — PR #14622 MERGED 11-20 01:55Z by pdeayton-nv @ `c71a23cf6`; issue stays OPEN (Part-of) pending his Windows runtime verification (mt.exe + both repros), else the pre-agreed CreateFileW follow-up. Chain closed bot-side; reporter took the lifecycle. Family: #14612, #14618.
- [slang#14618 — `#include` with `..` segments fails once the joined path reaches 260 chars (Windows MAX_PATH)](14618-include-dotdot-max-path.md) — TERMINAL: MERGED 11-19 18:53Z by pdeayton-nv (PR #14625, merge cmt `bb2b7e33d`; issue auto-closed). Loose end: falcor rerun on head `4faa7d5ef` was queued at merge — fixer watches the webhook; no new chain unless it fails. Related: #14612 (same surface).
- [slang#14624 — bool ordering comparisons emit invalid SPIR-V (OpULessThan on %bool)](14624-bool-ordering-spirv-invalid.md) — TERMINAL: MERGED 11-20 03:29Z (PR #14628 squash `85bde8dc0`; branchless and/or bodies in core.meta.slang; auto-merge after flake rerun green; issue auto-closed). Side-find #14631 FILED-ONLY (self-echo, no dispatch; fixer start = maintainer/operator). Related: #12720, #14402, #3317.
- [slang#8479 — IntVal folding keeps literal type: default-arg `Payload<16>` != explicit](8479-intval-fold-default-arg-type-identity.md) — maintainer-asked triage 11-18 (jhelferty-nv): **NOT fixed on master (E30019 self-mismatch reproduced)**. **TERMINAL our side: draft PR #14626** @ `6837bbbc0` (reviewer dispatched; ready-flip weekly list). Family: #14476, #14595. Root cause + verdict in the record.
- [slang#10234 — int8_t/uint8_t on WGSL gives ICE E99997 instead of a diagnostic](10234-int8-wgsl-ice-triage.md) — jhelferty-nv go-ahead 11-19 ("equivalent approach to int16") → TERMINAL our side: draft PR #14640 @ `b25fab365` (E56110 diagnoseOnce at both WGSL emit sites + DIAGNOSTIC_TEST twins; r2 APPROVE_WITH_NITS). PR behind master (merge-master before ready-flip); awaiting human review. Side-find = tracked #10232; family #14188/#14186. Post-terminal inbound 11-27: new select-of-uint8_t shape (albertrodriguezclo) → fixer verified clean E56110 at PR head, bot reply cmt 7218557171; widen-temporaries idea routed to maintainers as follow-up, PR unchanged.
- [slang#14613 — Support any/all intrinsics on scalars](14613-any-all-scalar-boolean-mask.md) — HUMAN-filed 11-18 (tangent-vector), P2: unranked numerics `IBooleanMask` wrappers → E39999 scalar ambiguity; fix = `[OverloadRank(-10)]` on both wrappers. **TERMINAL: PR #14616 squash-MERGED 11-19 (`a4d69f877`), issue auto-closed.** Record holds the "unranked numerics wrapper" pattern for future E39999 reports.
- [slang#14612 — Windows: long paths truncated in diagnostics (path-handling scrub)](14612-windows-long-path-truncation-diagnostics.md) — TERMINAL 11-20: PR #14621 MERGED (squash `692a53379`), issue auto-closed; standing repro request + `\\?\` parked in the record.
- [slang#8050 — autoformatter mangles `//TEST:`, slang-test silently ignores tests](8050-autoformatter-silently-ignores-tests.md) —
  jhelferty-nv ask 11-18 22:08Z ("check if resolved"). Verdict: resolved **in effect** by #8363 (formatter
  still inserts the space, but slang-test now tolerates it — 3/3 PASS on vk/cpu/cuda). Residual gap
  **FILED as #14614** (bot-filed Terminal, self-echo — no dispatch on its issue_opened).
  **CLOSED by jhelferty-nv 11-18 — chain terminal.**
- [slang#14611 — spReflection_specializeType runs specialization with no AST-builder scope (latent, #14604 family)](14611-reflection-specializetype-no-ast-builder-scope.md) — CHAIN CLOSED 11-26: PR #14723 MERGED by skiminki-nv @ `4ba9ae2e3` (`Fixes #14611`); issue closed. Twin isSubType filed as **#14726** (filed-only, parked with triager). Parent #14604/PR #14605 MERGED 11-19.
- [slang#14595 — array size >INT32_MAX from generic value param silently truncated](14595-generic-array-size-truncation.md) — TERMINAL our side: draft PR #14601 @ `39f8251c0` (E30034/E30025; APPROVE_WITH_NITS; CI green), STACKED under in-flight #14509 — ready-flip only after #14509 merges + maintainer review. WATCH: sentinel boundary >2147483646 (#14509 has the same hole, in its PR body). Side-find #14610 FILED-ONLY (self-echo).
- [slang#14591 — GLSL via-glsl: matrix `%` emits matrix-arg sign/mod/abs; per-row FRem legalization](14591-glsl-matrix-frem-per-row.md) — TERMINAL our side: draft PR #14599 @ `6f0c3ae82` (r2 APPROVE_WITH_NITS) awaiting human review; ready-flip weekly list; watch self-assignee self-fix; side-find folded as Fixes #14608.
- [slang#14607 — docs: DescriptorHandle example writes to a read-only StructuredBuffer](14607-descriptorhandle-docs-ro-buffer.md) —
  BOT-filed 11-18 (Discord relay; verified repro + root cause + fix in body). Terminal filing: no triage
  dispatched on its own `issue_opened` (rule from #14548); 👀 posted. **FILED-ONLY — fixer/docs-fix start
  gates on operator**; one-line doc fix, flagged as maintainer-takeable. Do not re-dispatch its webhooks.
- [slang#14604 — `-specialize` checks its type argument with a stale thread-local AST builder](14604-specialize-stale-ast-builder.md) — TERMINAL: PR #14605 MERGED 11-19 12:29Z by skiminki-nv @ `c0188daeb` (~18h filed→merged); no dispatch on its webhooks. Outstanding: #14611 re-check 11-25 + operator-gated unit-test PR. History in the record.
- [slang#14592 — Vulkan validation errors for atomics on RWBuffer via-glsl: render-test stale format name](14592-atomics-buffer-format-name.md) — TERMINAL: draft PR #14598 @ `5f6bbc858` (APPROVE_WITH_NITS, repro + atomics green on L40S), ready-flip weekly list; render-test root cause, rhi view guard optional; watch self-assignee self-fix.
- [slang#14590 — GLSL via-glsl: no scalar-splat legalization, glslang rejects scalar>>int2](14590-glsl-scalar-vector-shift.md) —
  human (jkwak-work, self-assigned) 11-18, bug/P2. Triaged 15:16Z on master `4a1d62c5b`; fix = approach A1 (reuse
  `legalizeScalarOperandsToMatchComposite` via a Khronos-branch hook). **Draft PR #14597** @ `272b43619` (4 commits,
  review TERMINAL our side: 3× APPROVE_WITH_NITS applied, codex approves; CI success; repro 2/2, suite legs green).
  **Chain TERMINAL our side 17:42Z** — [Triage Resolution] delivered, issue trail refreshed (cmt 6984471146 patched).
  Ready-flip on weekly list; resume on PR #14597 webhook only.
- [slang#14593 — render-test TextureCube arrayLength=1 classified as plain cube (VUID 07752, via-GLSL)](14593-render-test-cube-arraylength1-viewtype.md) — P2 tools/render-test (jkwak-work, self-assigned). **TERMINAL: draft PR #14596 @ `b788d56e6` awaiting human review; ready-flip weekly list. WATCH: author self-fix → stand our draft down.** Side-find slang-rhi#976 FILED-ONLY (gates on operator). Detail in the record.
- [slang#14576 — __intrinsic_op(0) identity drops declared result type → invalid SPIR-V/GLSL](14576-identity-intrinsic-type-drop.md) —
  human (jkwak-work, self-assigned) 11-18, bug/P2. Triaged+reproduced same morning; fix chain TERMINAL on our side
  09:27Z: **draft PR #14580** @ `14d096f77` (review fully complete: R2 APPROVE_WITH_NITS applied + codex re-approve;
  suite 12337/12340, 3 pre-existing fp8-cuda). Ready-flip weekly list; resume on human comment/CI webhook only.
  Post-merge: maintainer PR #14561 drops its `targets=all-vk-glsl` exclusion on rebase.
- [slang#14586 — via-LLVM host-host-callable `-o` file output: E00098 "cannot access as a blob"](14586-hhc-blob-file-output-e00098.md) —
  BOT-filed 11-18 09:2xZ by slang-triager, **split out of #14582** (verifier-valid repro on master
  `3649fb982` in the body). **FILED-ONLY; issue_opened = self-echo, no dispatch.** Fix chain is
  deliberately sequenced behind PR #14581's merge (avoid racing its surface rewrite); fixer start
  gates on the operator (filing policy). Body also folds in first compute-kernel test coverage for
  `host-object-code`/`host-host-callable`.
- [slang#14582 — LLVM CPU HOC/HHC verifier-invalid dispatcher call sites](14582-cpu-llvm-hoc-hhc-verifier-callsites.md) —
  BOT-filed 11-18 08:13Z by slang-triager (follow-up to #14579/PR #14581, both targets reproduced on master).
  Fixer chain **GO'd by sibling Main** on canonical thread `gh-issue-shader-slang/slang-14582` (triager + Main
  sessions running 08:13Z; fold into PR #14581 if its head already covers HOC/HHC). Its webhooks are a **self-echo
  — do not re-dispatch**; route to the running owner sessions.
- [slang#14645 — ICE storing one component of an RWTexture2D texel at a runtime index](14645-rwtexture2d-component-store-ice.md) —
  human (pdeayton-nv). **TERMINAL 11-20: PR #14650 MERGED by jkwak-work @ `6c984fe14` (08:22Z)**
  after pdeayton-nv's approval (5987637877) — full lifecycle (5-commit fix, 3-reviewer nits,
  maintainer asks, merge); issue auto-closed via Fixes. Nothing owed.
- [slang#14570 — CPU targets reject all wave intrinsics (wave-of-one proposal)](14570-cpu-wave-intrinsics-rejected.md) —
  human (albertrodriguezclo) 11-18, enhancement/P2. TRIAGED: root cause = subgroup_* capability aliases exclude cpp (capdef:2579+), CPU dispatch sequential so wave-of-one is correct; recommended approach A (cpp disjuncts + single-lane bodies). PARKED on assignee jhelferty-nv (semantics + scope, WaveReadLaneAt(lane≠0), #8244 interaction); triage cmt 6967058645; one-shot re-check 11-25 02:30Z; fixer on maintainer go.
- [slang#14569 — LLVM CPU: E41403 "invalid atomic destination" on RWStructuredBuffer<Atomic<T>> element atomics](14569-cpu-llvm-sb-atomic-e41403.md) — PARKED 11-18 on maintainer: land ExprInfo PR #14470 first (jhelferty-nv cmt 6988569380); ready-flip CANCELLED; one-shot re-check i14569-recheck-exprinfo-d889 (11-25). Side-finds #14578/#14579 filed-only (operator-gated). Guards: #14191 = expected terminal; #14190–#14193 maintainer-owned.
- [slang#14567 — C++ target `-fp-mode precise` leaves no trace → downstream FMA contraction](14567-cpp-precise-fp-contract.md) —
  human (albertrodriguezclo) 11-17/18, cpp sibling of #14036 (CUDA) and #13689 (Metal). **TERMINAL on our side 11-18 04:05Z: draft PR #14574 @ `07e612452`** (review complete, suites green, issue cmt 6965116899 PATCHed to fix-in-PR state). RESTING on maintainer review; ready-flip weekly list; detail in the record.
- [slang#14557 / PR #14563 — NVRTC: enable OptiX headers for compute shaders that use optix_coopvec](14557-nvrtc-optix-coopvec-compute.md) —
  **TERMINAL 11-18 06:16Z**: fixed via maintainer jkwak-work's own PR **#14560** (merged 04:51:23Z, auto-closed issue; same RequireOptix-style approach + optix-dev v9.1.0). Our reviewed duplicate draft #14563 closed 06:14:12Z per the leave-open/shepherd-picks disposition (cross-ref cmt 6964115180). Fleet lesson (fixer-shared): check for a maintainer's own PR before opening ours. No open items; its webhooks need no dispatch.
- [slang#14559 — slang-test `targets=` option for COMPARE_COMPUTE tests](14559-slang-test-targets-option.md) — **TERMINAL**: author jkwak-work self-implemented, PR #14561 merged 11-20, issue closed COMPLETED; re-check 11-24 confirmed. No fixer chain existed.
- [slang#14555 — general sourceLoc/decoration preservation through type legalization](14555-triage-memo.md) — TRIAGED 11-19 enhancement/P2 (own filing at maintainer request, follow-up to #14517); assignee = requesting maintainer; no fixer dispatch. Full triage memo in the record.
- [slang#13534 — allow link-time constants in vk::binding arguments](13534-link-time-vk-binding-constants.md) — TERMINAL on our side 11-17: draft PR #14549 (review-complete APPROVE_WITH_NITS) resting on maintainer review; before undraft A5 regen + CI green + E39034/#14497 collision caveat; weekly list, no timer; side-find #14556 filed-only. State in the record.
- [slang#13833 / PR #14530 — borrow parameter read-only in the body](13833-14530-borrow-param-readonly.md) — **TERMINAL 11-18:** draft PR #14530 @ `b713622d1` (review rounds + CI green) awaits jhelferty-nv review; formal [Fix Report] marker undeliverable (fleet defect escalated, msg 54353). Webhook-driven from here; detail in the record.
- [slang#14541 — SPIR-V descriptor-heap `ConstantBuffer` matrix load: spec-correct codegen, NVIDIA driver fault](14541-descriptor-heap-cb-matrix-nvidia.md) — spec-conformant load, NVIDIA 595.91.07 driver fault (triager verdict, codex-upheld); **PARKED on operator decision** (A filing / B Khronos / C defensive emission). Re-check 11-21 (`recheck-14541-operator-decision`); detail in the record.
- [slang#13837 — check that a `__ref_writeonly` parameter is only written](13837-ref-writeonly-param-write-check.md) — fix green at `fix/issue-13837` @ `f019b7d90` (critiques attested); PR creation deadlocked on the 11-17 critique-gate outage. **PARKED on operator `critique_gate_bypass` approval** (4 sibling rows pending). One-shot re-check ~16:20Z. Resume rule + detail in the record.
- [slang#14354 — preprocessor: builtin macro (`__LINE__`/`__FILE__`) not restored after `#undef`](14354-builtin-macro-undef-restore.md) — **TERMINAL on our side 11-17**: draft PR #14538 @ `9cc8145a4` review-complete, suites green (incl. re-enabled #14355). Ready-flip pending weekly undraft list; resume on human comment only. Detail in the record.
- [slang#14546 — diagnostics: suggest `mul()` when `*` is used between matrix and vector](14546-mul-hint-matrix-vector-star.md) — BOT-filed 11-17; REOPENED 11-18 by tangent-vector's design direction (attribute + low-rank `operator*`); triager remapping the brief; **fix-chain go/no-go → operator**. Rule + history in the record.
- [slang#14542 — inline conjunction constraint (`R : IA & IB`) feeding a later constraint → E99997 at slang-lower-to-ir.cpp:10629](14542-inline-conjunction-constraint-lowering-e99997.md) — **TERMINAL, STOOD DOWN, FILED-ONLY (11-17)**: humans took the fix 11-18; bot stays off unless a maintainer explicitly asks; do NOT re-dispatch its webhooks. Fix brief: [raw/triage-14542.md](raw/triage-14542.md). Misroute post-mortem in the record.
- [slang#14537 — E99997 at slang-ir.cpp:9100 when an existential box dispatches a two-level inherited requirement](14537-existential-box-two-level-ir9100.md) — BOT-filed 11-17 (side-find of the #13996 chain, sess ebme81); deduped + reproduced on clean master 818012112; new fixer start gates on operator (filing policy). Detail in the record.
- [slang#14535 — HLSL coop matrix: invalid element type/scope → ICE (exit -2) in slang-emit-hlsl.cpp](14535-hlsl-coop-mat-invalid-type-ice.md) — TRIAGED+REPRODUCED 11-17 (bug/P2, no diagnostic → new diag ID needed; CUDA fix = open PR #14519). **PARKED on operator release for fixer start** (supervisor-state registered). Detail in the record.
- [slang#13749 — restrict [noRefInline] to intrinsic declarations → draft PR #14526](13749-norefinline-restrict-to-intrinsics.md) — **FIXED + review-complete 11-17** @ head `c3c11ccce`; ready-flip pending 11-24 weekly undraft list; PR stays draft. Detail in the record.
- [slang#12956 — benchview server operational runbook (docs/ops, epic #12941)](12956-benchview-server-ops-runbook.md) — re-triaged + POSTED 11-17 (cmt 6939236552, Main-verified); triage-only ops/doc item, no fixer; triager one-shot re-check 12-01 (triager's figure). Sibling batch #12942–#12959 = same handling. Detail in the record.
- [slang#14553 — Debug slangc E99997 abort on -report-checkpoint-intermediates](14553-e99997-checkpoint-flag-abort.md) — BOT-FILED 11-17 16:16Z side-find of the #14518/#14525 chain (filed-only policy; **issue_opened = self-echo, no triage dispatch**). Pre-existing on master (0-line diff vs 818012112); `-report-perf-benchmark` clean. Operator's call.
- [slang#14518 — ParseDiagnosticUtil can't parse rust-style diagnostics (SIMPLE_LINE slang-side errors fail)](14518-parse-diagnostic-util-rust-style.md) — bot-filed 11-17, triaged bug/regression/P2 (from #10125). Draft PR #14525 @ 529c20fc7: R2 APPROVE_WITH_NITS applied, [Fix Report] accepted 16:10Z; ready-flip waiting on CI run 44117444565 (wedged dispatch queue). Side-find #14553 filed.
- [slang#13834 — restrict `__ref`/`__constref`/`__borrow` to parameters (E31201 for non-param placements)](13834-ref-constref-borrow-param-restriction.md) — **CHAIN CLOSED 11-17**: draft PR #14527 (head `14752a690`, `pr: breaking change`) review-complete (APPROVE_WITH_NITS applied), 5/5 tests green, held for maintainer review; **ready-flip pending weekly undraft list**; resume on human comment only.
- [slang#14517 — E56020/E56021 resource-selection warnings omit source locations](14517-e56020-e56021-warnings-no-source-location.md) — **TERMINAL: MERGED 11-19 02:20Z, PR #14522 (a22c14207), issue auto-closed** (wrongly rung-4 HELD 11-16, released 11-17; ~26.5 h filed→merged). Follow-up #14555 open per the maintainer's request.
- [slang#14512 — generic entry points bypass varying-type validation after specialization](14512-generic-entrypoint-varying-validation-bypass.md) — BOT-filed 11-16 (skiminki-nv find-or-file); **`issue_opened` needs NO dispatch** (echo of our own filing); filed-only, no fixer — waits on maintainer @mention / operator go. Detail in the record.
- [PR #12896 (merged) → issue #14516 — maintainer-requested spvdb relocation](12896-spvdb-relocation-issue-request.md) — **TERMINAL on our side**: #14516 filed 11-16, assigned to jkwak-work, reply posted; do NOT re-dispatch #14516 or its webhooks; next action is jkwak-work's. Detail in the record.
- [slang#14510 — TypeReflection function enumeration (feature, maintainer-gated)](14510-typereflection-function-enumeration.md) — human 11-16; TRIAGED feature/P2, rec approach A (append-only get_function_count/by_index at slang-reflection-api.cpp:553). PARKED on maintainer for API-surface policy; triager one-shot re-check armed; no fixer until approved.
- [slang#14468 — Fold vector/matrix arithmetic on constant operands in SCCP](14468-sccp-vector-matrix-constant-folding.md) — TRIAGED enhancement/P3 (make-tree lattice approach, sub-issue of #14478); jkwak-work's self-implement question superseded by the fixer chain. **FIXED 12-18: 3-step reviewer-APPROVED draft stack** — #15294 `00ce06a04` (lattice foundation), #15295 `048b74b2f` (component-wise arithmetic/bit/shift; 24-link chain 77.5s→0.26s), #15296 `34699ebc0` (div/rem/logic/comparison/select + zero-divisor E30002; carries Fixes #14468); total +978/−76, battery 1059/1059, round-6 APPROVE with zero findings. **Awaiting @jkwak-work's review + human un-draft/merge bottom-up; #14467 inlining clause retirable once landed.** Detail in the record · [design & code sites](14468-sccp-composite-fold-design.md).
- [slang#12443 — enum tag-type coercion source-order bug / PR #12479 (re-review round)](12443-enum-tag-coercion-pr12479.md) — merge-master complete 11-20 (`2b75fc823`, suites green; cmt 7036370634) — **RESTING ON HUMAN RE-REVIEW** (MERGEABLE, no re-request). Detail in the record.
- [slang#14462 — `->` member write through read-only pointer](14462-readonly-ptr-arrow-member-write-no-dispatch.md) — NEEDS NO DISPATCH: skiminki-nv triaged personally (root cause slang-check-expr.cpp:712); reporter's fix PR #14495 in review; `->` writes warning-only in Slang 2026, pending tangent-vector confirm. Webhooks stood down. Detail in the record.
- [slang#14466 — HLSL combined sampler GetDimensions/Load emit the sampler as an extra first arg](14466-hlsl-combined-sampler-getdimensions-load-dup.md) — TRIAGED dup of the #13737/#10522 family; rung-4 HOLD, no bot comment. `Fixes #14466` landed in the #13741 body 11-16, but **PR #13741 was closed unmerged 12-08** → #14466 is open & unfixed again; decision with the operator (see the #13737 entry). Detail in the record.
- [slang#14465 — infinite loop resolving function-style preprocessor cycle](14465-preprocessor-func-cycle-infinite-loop.md) — human (tcauchois) 11-13; jkwak-work self-assigned same day, Bug + Q4 2026 milestone. HELD rung 4: no dispatch, no post. **FIXED 11-18:** his PR #14475 merged 04:20Z; resolution comment posted — close is maintainer-only (bot guardrail), left to a human.
- [slang#14496 — mixed `[nonmutating] set` + `[mutating] ref` subscript writable on read-only base, lowered through the mutating `ref`](14496-mixed-nonmutating-set-mutating-ref-subscript-readonly-base.md) — human 11-16; triaged bug/high-severity P2 (silent write through read-only `Ptr`, repro'd on master cdca151fb). Fixer live on canonical thread (route A: `tryGetAddress` guard + setter round-trip fallback).
- [slang#14494 — CUDA: short-circuit `||` chains emitted as bool temporaries (u16 select chains in PTX/SASS, not branches)](14494-cuda-short-circuit-or-bool-temporaries.md) — **CHAIN COMPLETE 11-17: draft PR #14506 head `42746186d`, reviewer-verified**; ready-flip weekly list, jhelferty-nv review = merge gate. Detail in the record.
- [slang#14493 — SPIR-V: #11011 legalizeDefUse hoist makes loop vars loop-carried (~6% Vulkan path tracer)](14493-legalize-defuse-loop-carried-var-phi.md) — human (minco3) 11-16. **FULLY TERMINAL: PR #14502 MERGED 11-18 08:03Z** (`db7603bf3d`, kaizhangNV; preserveScalarAndVectorPhis redesign; both pipelines 7 OpPhi) **and issue CLOSED 18:48:33Z (completed)** — kaizhangNV's close-out pointer cmt 6988239427 ("fixed by PR #14502").
- [slang#14489 — outer `: SV_Target` result semantic clobbers result-struct SV_Depth (silent miscompilation)](14489-outer-sv-target-clobbers-struct-sv-depth.md) — TRIAGED → fixed: **draft PR #14497** (R2 APPROVE_WITH_NITS) RESTING on maintainer review/merge; triager's labels/comment parked behind its per-agent connection. Detail in the record.
- [slang#13633 / draft PR #13679 — bit_cast&lt;DescriptorHandle&lt;T&gt;&gt;(uint2) WGSL bindless emit](../imported/project_13633_bitcast_descriptorhandle_wgsl_bindless_emit.md) — bot-r2-approved draft @ `e2c7788`, MERGEABLE. Reporter's reinterpret/E99997 comment verified + acked 11-18 (cmt 6976600759); **they will self-PR the CPU/CUDA lowering — we STAND DOWN**; WATCH #13679's E41206 diagnostic vs that lowering on rebase.
- [slang#12889 — pr_closed join: approver session wrongly self-blind ("no decision exists"), corrected](12889-pr-closed-join-self-blind.md) — 11-16. Owner bfqfvc's own 09-03 transcript holds ABSTAIN_POLICY @1c0a7b3d8216; correction pinned 07:26, join redo pending. Lesson: check `ncl sessions messages <sid>` before accepting a resumed session's "no prior work exists".
- [slang#14001 follow-up — embed standard-module SOURCE in slang-compiler](14001-followup-embed-standard-module-source.md) — issue #14498 FILED 11-16; fixer code complete (wip fb5c783d7, unpushed); **PARKED 15:47Z on provider-turn failures in sess-1794813722856-apacak — do NOT nudge/re-send until the fault clears or the session resets**; gated stall-watcher armed. Detail in the record.
- [slang#14477 — Constant-value/conversion diagnostics sub-umbrella](14477-constant-value-diagnostics-umbrella.md) — maintainer (skiminki-nv) 11-16, sub-umbrella of #14473 for constant-value/conversion diagnostics. NO DISPATCH; reference from future diagnostics sub-issues.
- [slang#14474 — SLANG_DISABLE_EXCEPTIONS: fatal diagnostics kill the embedding process](14474-disable-exceptions-fatal-diagnostic-process-death.md) — PR #14501 RESTING on maintainer @ 55ef7859e; parked on jkwak's callback-design pick (cmt 7047352135); ready-flip weekly list; webhook-only. History in the split files below.
  - [History split 11-21](14474-disable-exceptions-fatal-diagnostic-process-death_history.md): [1](14474-history-1-triage-and-crash-storm.md) · [2](14474-history-2-pr-14501-review-rounds.md) · [3 — live](14474-history-3-maintainer-pivot.md)
- [slang#14473 — Constant folding umbrella](14473-constant-folding-umbrella.md) — maintainer tracking issue (skiminki-nv 11-16), NO DISPATCH; sub-umbrella **#14478** grew to 10 formal sub-items — **11-20 re-check verdicts (fixed / no-repro / held-on-#14468 / parked / → #12443) in the record**. Children-sweep one-shot armed 11-24. Sub-umbrella: [#14482 semantics/spec](14482-constant-folding-semantics-umbrella.md) — triaged 11-17 (INPUT post), parked awaiting skiminki-nv; one-shot re-check 12-01 confirmed no change, no further re-checks.
- [slang#14471 — windows-aarch64 slangc 0xC0000005 = new runner image MSVC 14.52; pinned 14.44 via PR #14491](14471-windows-aarch64-runner-image-msvc-crash.md) — CI infra, not a Slang bug. **TERMINAL**: #14471 closed 11-14 via merged pin PR #14491; 11-19 recurrence resolved 11-20 via merged PR #14642 (dup #14499 closed, native ARM64 runner). Detail in the record.
- [slang#14469 — getEntryPointHash ignores a composite's other entry points (cache-collision)](14469-getentrypointhash-composite-other-entry-points.md) — human (Kaoru-misono) 11-13; jkwak-work self-assigned same day, Bug + Q4 2026 milestone. HELD rung 4: no dispatch, no post (webhook lagged 3 d, no harm). **11-17 03:1xZ: backlog-released to slang-triager (assignee-only hold struck); triager session ihmpgc.**
- [slang#14453 — CUDA: `DescriptorHandle` from `uint2` in a `static const` initializer skips E36107 and emits invalid code](14453-cuda-descriptorhandle-static-const-init-undiagnosed.md) — maintainer (jkwak-work) 11-11 07:59Z, assigned to the author by jhelferty-nv; follow-up of merged PR #14204 (#13107). HELD rung 4: no dispatch, no post.
- [slang#14451 — [SPIR-V] integer mad() emits GLSL.std.450 Fma](14451-spirv-integer-mad-emits-glsl-fma.md) — human (Guo-Haowei) 11-11 06:09Z. TRIAGED bug/P2, reproduced (SPIR-V, GLSL, CUDA, CPU). **Draft PR #14452** (fb3d9dc745) R1 APPROVE_WITH_NITS applied, RESTING on maintainer review (jhelferty-nv); ready-flip pending (11-16 weekly list). Side issue #14454 is filed-only (no dispatch).
- [slang#14448 — AbortCompilationException escapes SLANG_NO_THROW getLayout / findAndCheckEntryPoint on E39997](14448-abort-exception-escapes-getlayout-findandcheckentrypoint.md) — human (g-whiz) 11-10 22:57Z. TRIAGED 23:14Z bug/P2, reproduced on master; 3 leaking methods. **Draft PR #14450** (9399064c0) r1 APPROVE_WITH_NITS applied, RESTING on maintainer review (kaizhangNV); on the weekly ready-flip list. Sibling of #12387/PR #12552.
- [slang#14447 — NVRTC compile fails when CUDA_PATH is set but CUDA bin\x64 is not on PATH (nvrtc-builtins DLL load)](14447-nvrtc-builtins-dll-not-on-path.md) — maintainer (jkwak-work) 11-10 19:46Z, assigned to the author by jhelferty-nv; found via PR #14419. HELD rung 4: no dispatch, no post. Author fix PR #14449 (11-10 23:13Z), not forwarded (approver paused).
- [slang#14445 — buffer-element field reads fold through an index var that SSA coalescing reuses (WGSL/HLSL/GLSL)](14445-wgsl-buffer-field-read-index-reuse.md) — human (garyo) 11-10. Dup of #13273 (fixed by PR #13283, v2026.21); reporter confirmed fixed. **TERMINAL on our side**, a maintainer closes; no fixer.
- [slang#14444 — concurrent DXIL getEntryPointCode() + DXC #include races shared SourceManager/CacheFileSystem](14444-concurrent-dxil-include-sourcemanager-race.md) — bot-filed 11-10 16:58Z (H1 of #14441). Owned by the #14441 chain; issue_opened needs NO dispatch. FILED-ONLY; **11-17 HOLD — assigned to jkwak-work** (also owns #14443), fixer withheld to avoid colliding with in-house work.
- [slang#14443 — concurrent first getEntryPointCode() on LLVM targets crashes/hangs (getOrLoadSlangLLVM + llvm::cl races)](14443-concurrent-llvm-first-codegen-race.md) — H2 of #14441 (owned by that chain, no dispatch). **Draft PR #14446** review-complete, RESTING on maintainer review (11-16 ready-flip list); reassigned to jkwak-work 11-17. Detail in the record.
- [slang#14441 — async target codegen while the session owner keeps working (prepared-compilation job API)](14441-async-target-codegen-prepared-job.md) — TRIAGED feature/P2; **HOLD — maintainers took the cluster in-house** (tangent-vector owns #14441, jkwak-work #14443/#14444, both no-dispatch). Re-check `14441-scope-recheck-7120` fires 11-24 16:00Z, then parked-list only. Detail in the record.
- [slang#14437 — macOS CI `upload-artifact` fails with `CreateArtifact … ENOTFOUND` (3 PRs in 5 days)](14437-ci-macos-upload-artifact-enotfound.md) — bot-filed 11-10 10:05Z by slang-ci-babysitter (operator ≥3-PRs/14d rule). Facts-only infra report; babysitter-owned, issue_opened needs NO dispatch, no post.
- [slang#14433 — CUDA coop matrix: invalid element type/shape → ICE (exit -2) via `SLANG_RELEASE_ASSERT(false)` in `emitWMMAFragmentType`](14433-cuda-coop-mat-invalid-type-ice.md) — maintainer (jkwak-work) 11-10 02:44Z, self-assigned 1 s later; #14266 follow-up. HELD rung 4: no dispatch, no post. **11-17 03:1xZ: backlog-released to slang-triager (assignee-only hold struck); triager session fiiurm.**
- [slang#14429 — reflection API: query generic parameters + constraints (DeclRef-aware; SlangPy `dyn` → generics migration)](14429-reflection-generic-params-constraints.md) — maintainer (tangent-vector) 11-09 23:47Z, assigned to the author by jhelferty-nv; batch with #14428. HELD rung 4: no dispatch, no post. **11-17 03:1xZ: backlog-released to slang-triager (assignee-only hold struck); triager session w5gqzb.**
- [slang#14426 — module-scope `layout(derivative_group_linearNV) in;` ignored for a generic compute entry point](14426-generic-entry-module-scope-derivative-group.md) — bot-filed 11-09 by the #12392 triager (side find S1 of #12721 review r2). Owned by the #12392 chain, FILED-ONLY; its issue_opened needs NO dispatch. No fixer (shares the #12721/#12777/#13882 path).
- [slang#14424 — CUDA runtime regression after #13781 ([ForceUnroll(4)] on VECTOR_MAP/MATRIX_MAP)](14424-cuda-perf-regression-forceunroll-13781.md) — maintainer (jkwak-work) 11-09 18:27Z, assigned to the author by jhelferty-nv. Own plan: a temp PR drops the unroll, then the nightly decides. HELD rung 4: no dispatch, no post. Our 10-23 #13765 verification of #13781 was correctness-only.
- [slang#14415 — NVIDIA Vulkan (RTX 5080): dynamically indexed float3 accumulator with `continue` nondeterministic](14415-nvidia-vulkan-dynamic-index-float3-accumulator-continue.md) — TRIAGED P2, no Slang defect (likely Blackwell driver); `Vendor Driver Bug`. HELD rung 4 (jhelferty-nv assigned, awaiting reporter on driver 621.14); no bot posts.
- [slang#14401 — `>>` rejected on a generic `T : ILogical`/`IInteger` operand](14401-generic-ilogical-bit-shift.md) — human (JasperKr) 11-08 00:23Z, no labels/assignees. TRIAGED 00:33Z bug/P2 (cmt 6715095387): no generic ILogical/IInteger shift operators in core.meta.slang. **Draft PR #14402** (fixer iyvxbu) R2 APPROVE. PARKED: falcor-ci gate on run 42441928885 + maintainer Q on bool-left user shift overloads; ready-flip on weekly list.
- [slang#14394 — Metal: ParameterBlock emits an argument buffer, not flat texture/sampler bindings](14394-metal-parameterblock-argument-buffer.md) — human (rope-hmg) 11-07 01:19Z. TRIAGED 01:30Z question/working-as-designed P3 (cmt 6700349707); workaround posted. **CLOSED 21:54Z by the reporter** (workaround confirmed) — terminal; no fixer.
- [slang#14390 — WGSL: barrier in a loop bounded by a groupshared value fails Tint uniformity](14390-wgsl-barrier-loop-groupshared-uniformity.md) — human (albertrodriguezclo) 11-06, bug/P2. Fix is the reporter's PR **#14391** (shepherd skiminki-nv); bot fix HELD, nothing posted on #14391. RESTING on review; on merge, decide docs and branch cleanup.
- [slang#14364 — deprecate/remove legacy specialization path (global `type_param`, existential-slot pending layout; compiler + slang-rhi)](14364-deprecate-legacy-specialization-path.md) — backlog-released to slang-triager 11-17, triage-only (sess ovevpe); design/coordination item, no ask of the bot. Detail in the record.
- [slang#14359 — binary-module reload resolves a relative dependency under the wrong include root](14359-binary-module-dependency-wrong-include-root.md) — human (ccummingsNV) 11-05. TRIAGED P2; draft PR #14362. **PARKED on maintainer Q1**; re-check `recheck-14359-q1-eeb1` 11-12 23:30Z. Follow-ups #14370/#14371 filed-only.
- [slang#14357 — generic struct with all-default params: `Foo foo;` OK but bare `Foo(42u)` E39999](14357-generic-default-bare-constructor-call.md) — human (tdavidovicNV, MEMBER) 11-05 18:16Z. TRIAGED 18:29Z enhancement/P3 (cmt 6665924893): `inferGenericArguments` else-branch returns before the default solver. PARKED on csyonghe Q1-Q3 (A defaults / B ctor inference / C reject); no fixer. Triager re-check t-8ebc58 11-12 18:00Z.
- [slang#14350 — canonical IR set order depends on the C++ compiler that built slangc](14350-canonical-ir-set-order-getuniqueid.md) —
  maintainer (jhelferty-nv) filed + self-assigned 11-05. Held under rung 4 until 11-11 19:16Z, when she asked the bot to triage (cmt 6805017670). TRIAGED 19:57Z bug/low/P2 (cmt 6805886505); duplicate of bot-filed #13474 (jvepsalainen-nv). Fix A verified, no test impact. PARKED on her; no fixer.
- [slang#14348 — CoopMat rejects spec-constant Rows/Cols (E39999, SPIR-V)](14348-coopmat-spec-constant-dims.md) — feature-request/P2, deliberate (#7855). PARKED on jkwak-work (A/C/other); no fixer; triager re-check 11-12 14:00Z.
- [slang#14423 — reflection of concrete variadic generic type-pack elements](14423-reflect-variadic-type-pack-elements.md) —
  maintainer feature request (kaizhangNV) 11-09, assigned to the author by jhelferty-nv; HELD under rung 4 (no dispatch, no post).
- [slang#14420 — dead-store removal drops a store that a NoSideEffect callee reads](14420-dse-drops-store-read-by-nosideeffect-callee.md) — **TERMINAL 12-16: closed by maintainer jhelferty-nv as fixed by human PR #14809 (merged 12-03, independent approach); our draft #14521 closed unmerged.**
  maintainer-filed 11-09; released 11-17 → triager → our draft PR #14521 (call-channel fix).
  Residual filed as [#14524](14524-dse-store-read-by-resource-content-load.md); triager supersede
  pointer on #14521 + 14524 master re-verify both in flight at closure.
- [slang#14524 — dead-store removal drops a store that a resource-content load reads](14524-dse-store-read-by-resource-content-load.md) — bot-filed P1, residual of the #14420 class, NOT fixed by #14809 (re-verified 12-16, 0/3 lanes). Draft PR #14552 @ `2cd5b2fe8` remains the fix — dirty, awaiting human review, ready-flip weekly list. Webhook-driven; detail in the record + [history](14524-dse-store-read-by-resource-content-load_history.md).
- [slang#14345 — Metal emits a groupshared load after the barrier that follows it](14345-metal-groupshared-load-after-barrier.md) —
  human 11-05; TRIAGED bug/high/P2, same root cause as #13409, so FOLDED into that chain (draft #13421 adds `Fixes #14345`; weekly ready-flip list). Reporter fork PR #14346 competes; operator decides.
- [slang#14333 — modifier order changes SV_Barycentrics interpolation (SPIR-V + GLSL)](14333-sv-barycentrics-modifier-order.md) —
  human (pdeayton-nv) 11-05, self-assigned. TRIAGED P2; **MERGED 11-06 18:42Z** (PR #14365 → df8b1d354), issue closed. Side finds #14367/#14368/#14369/#14373 + #14374 (nested modifiers, DXC rule, per pdeayton-nv) belong to this chain (issue_opened needs NO dispatch; filed-only).
- [slang#10232 — `double` on WGSL/Metal gives ICE E99997 instead of a diagnostic](10232-double-wgsl-metal-ice.md) —
  human (rkoivunen-sw; assignee jkwak-work). TRIAGED P2 11-04. **SUPERSEDED 11-20: reporter's PR #14661**
  (our 8 commits rebased + the 3 parked E99997 paths fixed, `Fixes #10232`, jkwak-work reviewing) —
  our draft **#14332 CLOSED @ 12:32:38Z** with supersede pointer (triager, in-surface); issue open until
  #14661 merges. Fixer endorses #14661. **12-19: re-opened (`bot-fix`) → fix chain CLOSED 12-20: fixer
  delivered the 3-PR draft stack #15335/#15336/#15337 (fp64 gate; names #14661 plainly), 5 review rounds →
  APPROVE_WITH_NITS, final head 3203e20f3, all findings closed. 12-21: nudge resolved — #14332 is the old
  closed draft, the live PRs are #15335/#15336/#15337 (all open/draft); status comment 7903251678 refreshed;
  CI dispatches on the final head sit `waiting` in the queue/priority lane (~27h), fast lanes passed/skipped.
  Parked on jkwak-work's either-PR choice (stack vs #14661); ready-flip pending (weekly list — confirm CI
  green at final head). Stack state:
  [10232-fp64-capability-stack.md](10232-fp64-capability-stack.md); review history:
  [10232-fp64-stack-review-ledger.md](10232-fp64-stack-review-ledger.md).**
- [slang#13972 — reflection says GLSL `readonly buffer` is mutable; WGSL now emits `read`](13972-glsl-readonly-buffer-reflection-wgsl-read.md) —
  bot-filed 10-28 (jkwak-work asked). PARKED on assignee pick A/B/C/D; GPU-confirmed regression in v2026.21 (v2026.20 OK); jkwak-work pinged 11-04 (cmt 6635682718); re-check t-72709c 11-11, no 2nd ping.
- [slang#14307 — WGSL crash: scalar uniform array element as call arg](14307-wgsl-scalar-uniform-array-call-arg-crash.md) — human 11-04. Reporter PR #14308 and our #13381 (same peephole hunk as #13380) both fix it. 11-06 jkwak-work approved #13381 and flipped it ready; parked on jkwak-work, no bot action.

- slang#14306 (`Ptr - unsigned` offset moves the pointer forward; u8/u16 on all targets) — bot-filed 11-04 15:27Z by slang-triager, side-find D of the [#14305 chain](14305-vulkan-negative-physical-ptr-arithmetic.md). issue_opened needs NO dispatch; FILED-ONLY, fixer = operator decision.
- [slang#14305 — Vulkan: negative physical-pointer arithmetic gives +4 GB displacement on NVIDIA](14305-vulkan-negative-physical-ptr-arithmetic.md) — human (tdavidovicNV) 11-04. Reproduced on L40S; maintainer-owned (kaizhangNV, RTR, Q1 2027), no bot posts unless asked; triager re-check 11-09. Side bug #14306 HELD (jkwak-work).
- [slang#14298 — Metal combined sampler `Load()`/`operator[]` pass the sampler as the coordinate](14298-metal-combined-sampler-load-subscript-arg-index.md) —
  external (kovidgoyal) 11-04 04:49Z; dup of #10522/#13737, fixed by draft #13741 (triager-verified). Triaged 05:18Z (cmt 6623234116); owner asked to add `Fixes #14298`.
- [slang#14297 — `countof(Tuple<expand Wrap<each T>>)` returns 1, not the pack size](14297-countof-tuple-expand-generic-pack-size.md) —
  maintainer (jkwak-work) self-filed + self-assigned 11-04. TRIAGED P2; draft PR **#14313**, ready-flip pending (weekly list). Side finds #14309 (held, rung 4), #14316, #14318 belong to this chain (issue_opened needs NO dispatch; filed-only).
- [slang#14296 — `__trimFirst`/`__trimLast` value-pack queries fail inside `expand` (E39999/E30105)](14296-pack-query-in-expand-pattern.md) —
  maintainer-filed (jkwak-work) 11-04; TRIAGED P2; draft PR #14314, ready-flip pending (weekly list). Bot side find #14320 belongs to this chain: no dispatch.
- [slang#14295 — extension members on `Ptr<T>`/`T*` not found on a pointer value (E30027)](14295-ptr-extension-instance-method-lookup.md) —
  maintainer-filed (jkwak-work) 11-04; TRIAGED P2; draft PR #14317 (R2 APPROVE_WITH_NITS). **12-04:
  second master re-merge @ `d248493d4`** after a stale Nov-4 ci_failed replay (branch sat a month
  CI-less on 3ab7ee81e); merge-only, repro 5/5 + regression 1706/1706, CI run 47435822286 queued.
  READY-FLIP PENDING on jkwak-work (weekly list).
- [slang#14268 — mixed `Ptr` `==`/`!=` compares nullness via implicit Ptr→bool](14268-mixed-ptr-equality-nullness.md) —
  P2 silent wrong code, TRIAGED; PARKED on maintainer semantics (jkwak-work self-assigned, Q1 2027; joint with #14086), no fixer. Next re-check `t-f032cc` 11-14 16:00Z.
- [slang#14294 — win-test-* (GCP-T4) runners lost at ~03:25Z / ~03:42Z UTC](14294-win-test-runner-loss-0325z.md) —
  bot-filed CI infra. No dispatch, no bot post; 2 jobs spot-verified. Operator already alerted by a sibling session (dashboard seq 510698); I posted nothing more. Recheck 11-05: no recurrence (48 win-test jobs clean); assigned jkwak-work + jkiviluoto-nv, milestone Q1 2027. No timer left.
- [slang#14252 — SM80Plus self-hosted runners stalled since 17:43Z 11-03](14252-sm80plus-runners-stalled.md) —
  bot-filed CI infra (recurrence of #13614). TRIAGED 11-05: infra, medium/intermittent (stall ended 11-03 23:12Z; one 1h49m wait 11-04). HELD: jkwak-work + jkiviluoto-nv assigned 11-04 17:27Z, Q1 2027. No dispatch, no bot post, no timer.
- [slang#14248 — GLSL `inverse(matrix)` only GLSL/SPIR-V; HLSL etc. E36107](14248-glsl-inverse-hlsl-other-targets.md) —
  RESOLVED-PENDING-REVIEW 11-18: draft PR #14536 (final head 972f56813 after 09:21Z correction: master merge + #14573 exit-code corpus conversion — the round-2 exit-code finding was real, reviewer was right) awaits maintainer jkwak-work's review + CI 44272850909; issue comment patched to point at the PR; chain closed both sides, reopens on maintainer/PR events; ready-flip → weekly list once approved.
- [slang#14247 — `printf` with `ConstantBuffer<uint>` arg → ICE "Unknown legalized val flavor"](14247-printf-constantbuffer-legalized-val-ice.md) —
  human (jkwak-work, self-assigned) 11-03, triaged P2. Draft PR #14253 (frontend fix, +334) **CLOSED by jkwak-work 21:11Z as overkill**; the issue is marked unplanned (workaround: an explicit cast). **CLOSED on our side** 21:16Z (all three coworkers stood down; ack 6615602966).
- [slang#14235 — CUDA global const from pure `[ForceInline]` helper keeps a call under `-g` (G2 from #14150)](14235-cuda-global-const-g-debug-inline.md) —
  human (jvepsalainen-nv) 11-03 07:15Z with own fix PR #14236 (G2 only). #14150 merged 02:06Z with G1+G2 unaddressed. G1 filed as **#14238** (bot, 07:28Z; its `issue_opened` belongs to the #14133 chain, so do not dispatch it). Operator asked 07:30Z about a #14238 fixer chain.
- [slangpy#1258 — intermittent macOS Metal Debug pointer tests read back all zeros](slangpy-1258-metal-debug-pointer-all-zero.md) —
  human (tdavidovicNV) 11-03; triaged P2 (slang-rhi Metal useResource fallback misses pointers inside buffers). **Bot chain CLOSED 11-06**: jkwak-work assigned kaizhangNV, reporter prototyping the fix in slangpy#1266; no rhi filing, no timer.
- [slang#14231 — differentiable generic-extension method via interface param → E33180 (2025+)](14231-tensor-interface-diff-extension-e33180.md) —
  human bug 11-03 (blocks slangpy#1256); §3 fixed by #13742 (ships v2026.21). Draft PRs #14233/#14234 need human Ready. Bot-filed #14237/#14239/#14240 are held for jkwak-work: no dispatch, no fixer.
- [slang#14222 — generic `T(uintVar)` converts through int (≥ 2^31 → negative)](14222-generic-float-init-from-uint-via-int.md) —
  bot-filed side find S1 from the #14062 review, 11-03. P2. **HELD: jkwak-work self-assigned it 11-04 17:19Z (milestone Q1 2027)**, so the bot does not dispatch it, even after #14218 merges.
- [slang#14211 — double core-module constants float-rounded (getPi)](14211-core-module-double-constants-float-rounded.md) —
  bot-filed side find from #14062, 11-02. jkwak-work self-assigned 11-04 (Q1 2027): held, no bot dispatch without their go.
- [slang#14020 — RFC: standard module for small dense linear algebra](14020-dense-linalg-module-rfc.md) —
  human RFC 10-29, triaged P3, no fixer. On 11-02 jhelferty-nv suggested a separate repo + package manager, and on 11-03 the author accepted. **CLOSED on our side** (t-4765e8 cancelled), and the issue stays open. A new human comment is a closed-chain live inbound for the triager.
- [slang#14190 / #14191 / #14192 / #14193 — #14183 side bugs (accessor caps; LLVM atomics; Append/Consume; location-less span text)](14190-14192-cpu-atomic-side-bugs.md) —
  BOT-filed 11-02 ~15:17–15:58Z by the #14183 triager. Filed-only; **their issue_opened needs no dispatch**. **Maintainer-owned** (jkwak-work self-assigned all four 11-02 18:14–18:21Z, milestone Q1 2027); fixer go/no-go withdrawn 11-04, no timer.
- [slang#13251 — out-param lowering wrapper shares the original's DebugFunction](13251-out-param-debugfunc-share.md) —
  latent P3; draft PR #13252 held for owner jkwak-work. **Parked 11-02** after 3 unanswered operator asks; default is to keep holding, no re-chase scheduled.
- [slang#13705 — CPU: unused RTAS global breaks C++ compile; InterlockedAdd E36107](13705-cpu-rtas-placeholder-atomics.md) —
  human bug 10-16. Part 1 = draft PR #13716 @20b86c8bbc, review-complete, **ready-flip pending (weekly list)**, no CI yet. Part 2 (atomics D/E/F) parked on assignee jkwak-work (self-assigned 10-19); split ask withdrawn 11-06, no timer.
- [slang#14183 — CPU `Atomic<float>::add` -> E99999 in emit](14183-cpu-atomic-float-add-ice.md) —
  human bug 11-02 13:33Z, triaged P2 (approach B). Draft PR #14189 @555cf1f, R1 nits applied, ready-flip pending (weekly list). **PARKED 11-06 on jkwak-work: CPU float `add` in #14189 / follow-up / neither?** (reporter ask); one-shot `recheck-14189-scope-d160` 11-13. Side bugs #14190–#14193 need no dispatch; maintainer-owned (jkwak-work self-assigned 11-02), fixer go/no-go withdrawn 11-04.
- [slang#14182 — Metal vector atomics emit `atomic_packed_*`](14182-metal-vector-atomic-packed.md) —
  BOT-filed 11-02 12:39Z by the #14153 fixer (side finding, low priority). Filed-only; fan-out held; **its issue_opened needs no dispatch**.
- [slang#14347 — render-test drops a non-default data layout on untyped object inputs since #14178 (vk `m_data.size() <= destSize`)](13423-metal-cb-scalar-layout.md) —
  BOT-filed 11-05 13:11Z by the #13423 triager (GO (a)). Filed-only; **its issue_opened needs no dispatch**. jkwak-work self-assigned it 11-06 22:06Z (maintainer-held). Record lives in the #13423 chain file; a fixer chain needs the operator.
- [slang#14181 — existential tuple: reflection says 16+N bytes, emit pads it (std140 N<16, CUDA N=4/12); maintainer-driving (jkwak self-assigned, tangent-vector: warn + round up to 16)](14177-render-test-untyped-object-conformance-id-session.md) —
  BOT-filed 11-02 12:34Z by the #14177 triager (side find (b)). Filed-only; **its issue_opened needs no dispatch**. Record lives in the #14177 chain file.
- [slang#14180 — static specialization of an interface-array field passes the AnyValue payload to the concrete method](14177-render-test-untyped-object-conformance-id-session.md) —
  BOT-filed 11-02 12:28Z by the #14177 triager (side find (a)). Filed-only; **its issue_opened needs no dispatch**. Record lives in the #14177 chain file. **11-05: HELD on jkwak-work** (self-assigned 11-02 18:30Z, Q1 2027); operator-asked triage verdict Bug/medium/P2, no fixer.
- [slang#14177 — render-test untyped `new{...}` input takes its conformance ID from slang-rhi's device session](14177-render-test-untyped-object-conformance-id-session.md) — **CLOSED 11-02** by reporter PR #14178 (chain done). slang-rhi#965 held for self-assignee jkwak-work; reporter PR slang-rhi#967 was queued for the paused approver (retired 12-16; queue archived, nothing re-dispatches).
- [slang#14173 — SPIR-V: `Atomic<float>.sub` aborts with "Unhandled global inst in spirv-emit: neg"](14173-spirv-atomic-float-sub-neg-ice.md) —
  bot-filed 11-02 (#14153 side find); held for self-assignee jkwak-work (Q1 2027): no dispatch, no fixer, no timer. Triaged 11-05 P2 (SPIR-V emit ICE; `.add(-v)` workaround).
- [slang#14174 — Metal: `half` atomics and `groupshared` `float` store emit atomics MSL lacks](14174-metal-atomic-store-half-groupshared-float.md) —
  BOT-filed 11-02 by the #14153 fixer; maintainer-held (jkwak-work, Q1 2027). Triaged 11-05 from live state: bug/low/P3, not covered by #14210/#14170; fix would extend #14210's helper. Operator go/leave open, no timer.
- [slang#14175 — Metal: groupshared float atomic add/sub needs MSL 4.1, but Slang compiles for metal3.1 with no diagnostic](14175-metal-groupshared-float-add-msl41.md) —
  BOT-filed 11-02 11:49Z by the #14153 fixer (side finding). Filed-only; fan-out held; **its issue_opened needs no dispatch**.
- [slang#14162 — float `InterlockedAnd/Or/Xor` accepted on every target](14162-float-bitwise-interlocked-ops.md) —
  BOT-filed 11-02 10:23Z by the #14153 triager (side finding). Filed-only; fan-out held; **its issue_opened needs no dispatch**. **Maintainer-owned** (jkwak-work self-assigned 11-02 18:37Z, milestone Q1 2027); fixer go/no-go withdrawn 11-04, no timer.
- [slang#14153 — Metal `RWTexture2D<float>.InterlockedAddF32` emits non-existent `atomic_fetch_add`](14153-metal-float-texture-atomic-add.md) —
  human bug (albertrodriguezclo) 11-02, maintainer-assigned jkwak-work. **DEFERRED to the reporter's PR #14170** (open 11-06); the bot branch stays local, nothing posted. All coworkers closed; the R6 release run on 11-06 took no action. **12-21: #14170 round-1 bot review POSTED @ `36179521e` — 0 bugs, 3 gaps, 7 clarity (review 6433727021); double-report concern resolved.** Resume only on a #14170 close or merge.
- [slang#14160 — Metal emits `[[raster_order_group(0)]]` on a ROV in a compute kernel](14160-metal-raster-order-group-compute.md) —
  human bug 11-02; triaged bug/medium/P2 (Metal emitter, no stage check). Reporter PR #14171 + jkwak-work self-assigned 11-02: the 11-06 R6 release posted nothing. Closed for the bot.
- [slang#14166 — Metal ROV in a ParameterBlock gets no `[[raster_order_group]]`](14166-metal-rov-parameterblock-no-raster-order-group.md) —
  bot side bug from the #14160 triage (DescriptorHandle(ROV) misses the emit hook). jkwak-work self-assigned it 11-02 18:37Z (milestone Q1 2027): held, no bot work. #14171 does not cover it.
- [slang#14152 — `inout IFoo` on a uniform-struct interface field mixes two existential layouts](14152-inout-existential-field-layout-mismatch.md) —
  human bug (albertrodriguezclo) 11-02 10:04Z; Metal rejects, HLSL mistyped, slangc exits 0. Triaged bug/medium/P2, rec A (copy in/out through a tagged-union temp in typeflow-specialize). STOOD DOWN 11-06: reporter PR #14176 (`Fixes #14152`) + shepherd jkwak-work; no bot post, no fixer.
- [slang#14155 — C-like targets emit INT64_MIN as `-9223372036854775808LL`](14155-int64-min-literal-emit.md) — human bug 11-02; reporter PR #14168 MERGED 11-02, issue closed. Remaining c-like/GLSL sites filed by the triager as **#14382** (11-06, unassigned; no dispatch, no fixer chain). Closed on our side. Same value, other layer: #13986.
- [slang#14156 — Metal emits `vector<intptr_t/uintptr_t,N>` as scalar `long`/`ulong`](14156-metal-intptr-vector-emit.md) —
  human bug (albertrodriguezclo) 11-02 10:04Z; Triaged P2, rec A. **CLOSED on our side 11-06**: reporter PR #14164 (`Fixes #14156`) is fix A, waiting on maintainer workflow approval and review; no bot action. (Its 11-02 R6 hold was the retired rule.)
- [slang#14154 — Metal read-only StructuredBuffer/ByteAddressBuffer emitted as writable `T device*`](14154-metal-readonly-buffer-const-device.md) —
  human bug 11-02; triaged bug/low/P2. HELD (rung 4): jkwak-work self-assigned it 11-02 18:38Z (Q4 milestone) and the reporter offered the PR, so no bot post and no fixer. The triager delta draft (gap in option 1: mutable element-pointer temps) is unposted. Check-only re-check r6-release-14154-33ea 11-12.
- [slang#13206 — logical pointers in structs (draft PR #13305)](13206-logical-pointer-struct-legalization.md) —
  draft PR parked on tangent-vector's A/B/C array-scope question since 09-29. The operator ping ask was withdrawn as over-gated on 10-31; the fixer (etva7e) is doing a master merge and a no-ping comment. One-shot 11-07 parks the chain with no timer.
- [Nightly docs/generated exit-code break — slang#14338 (#14269)](nightly-docs-generated-exit-code-14269.md) —
  11-05 nightly red: 80 docs/generated fixtures fail #14269's exit-code check. Triager filed #14338; slang-fixer (`sess-1793866758026-neqvhg`) owns the tests-only draft PR (a human reconcile PR may supersede it). Follow-ups #14339/#14340/#14341 filed-only, not dispatched.
- [Nightly agentic-tests stale fixtures (#13810, #13887)](nightly-agentic-fixtures-13810-13887.md) —
  **TERMINAL 11-03:** jvepsalainen-nv's #14172 fixed all 13 stale fixtures. #13887 is closed as superseded. #13810 is now a +21 PR-CI test draft (`63fb5ef75`) on the weekly ready-flip list. Side find #14134 (formatting.sh unquoted `$@`) is filed-only and parked on a maintainer decision.
- [Nightly sanitizer — render-test gradient NaN cast](nightly-sanitizer-render-test-gradient-nan.md) —
  10-31 nightly UBSan red (`shader-input-layout.cpp:1564-1566`), filed #14121. **TERMINAL:** fixed by jkwak-work's #14163 (our draft #14122 closed as dup); 11-03 nightly green — closed-verified. Side finds slang-rhi#960, #14131.
- [Nightly Coverage red — Pages size budget](ci-coverage-pages-size-budget.md) —
  11-05/11-06 `merge-and-deploy` fails: published site ~950.8 MB over the 950 MB `MAX_CONTENT_BYTES`, growing ~0.8 MB/day. Infra, not code. Triager filed slang-coverage-reports#5 11-06 (filed-only, no fixer); owner picks fewer views / smaller HTML / higher budget.
- [Nightly MDL Perf — simplifyNonSSAIR slower (11-06)](perf-mdl-simplifynonssair-1106.md) —
  IR-pass timers +10–20% on metal/cuda/hlsl. Triager filed #14381 11-06; local bisect culprit 286cdeee4 (#13792, our #13771 chain). Maintainers decide accept or narrow; no fixer by default (operator offered 'go').
- [slang#14129 — debug-info generation inconsistent across translation ops](14129-debug-info-translation-ops.md) —
  maintainer GO (cmt 6922106935, 11-16) = scope approval; 4 days silent on our ownership question (cmt 6922221333) → **fixer dispatched 11-20** via triager handoff on the canonical thread; branch kept cheap, stand down if saipraveenb25 claims execution. Related #13841 cluster.
- [slang#14112 — modf (float, out int) overload](14112-modf-float-out-int-overload.md) —
  tangent-vector's own feature request (self-assigned), P2, rec A. The reporter is fixing it in their own PR #14353 (Approach A); no bot PR, no fixer.
- [slang#14103 — IGlobalSession::parseCommandLineArguments returns SLANG_OK for invalid arguments](14103-parse-command-line-arguments-ignores-errors.md) —
  **TERMINAL**: PR #14111 merged 11-03, issue closed. Follow-up #14195 HELD (jkwak-work self-assigned), no dispatch. No timer.
  - [Dated history](14103-history-triage-to-ready.md)
- [slang#14214 — SPIR-V constant resource choice across helper call / struct copy → E56004](14214-constant-resource-choice-fold.md) —
  human bug (pdeayton-nv, `bot-ok`; co-assignee tangent-vector), constant-condition sibling of #14101; bug/P2. **STOOD DOWN 11-06**: rung 4 + overlap with draft PR #14358, after an in-place triage update. Webhooks reopen.
- [slang#14101 — SPIR-V `?:` between independently declared Texture2D/SamplerState/Buffer → E56004](14101-spirv-select-independent-resources.md) —
  feature/P2. **CLOSED on our side 11-06**: tangent-vector implements it in draft PR #14358 (no bot PR, no fixer). Side find **#14102** was bot-filed; jhelferty-nv assigned jkwak-work 11-02, so it is held (rung 4) and its webhooks need no dispatch.
- [slang#9643 — overlapping push-constant ranges across vertex/fragment EPs (SPIR-V)](9643-overlapping-push-constant-ranges.md) —
  jkwak-work picked A → PR #14108, **READY 11-06** (jkwak-work flip); head 9b77f0de8 (codes renumbered to 31167–31170 after a collision with #14051); CI waiting on falcor-ci approval; Q1/Q2 still unanswered at the final re-check 26da (11-11); S1 filing held; **PARKED on the supervise-issues register, no timer**. Related: slangpy#1232 / #13713.
- [slang#14071 — CUDA separate-sampler SampleGrad rejected vs SampleLevel dropping the sampler](14071-cuda-separate-sampler-samplegrad.md) —
  P3 feature ask, PARKED for assignee jkwak-work on A/B/C; re-checked 11-10 (no change); last one-shot `t-7858dd` 11-17 00:10Z, then webhooks + supervise register only. Owns #14073 (closed) and #14083 — no dispatch on their webhooks.
  - [Dated history](14071-cuda-separate-sampler-history.md)
  - [#14073 spin-out history (closed)](14073-cuda-gather-spinout-history.md)
- [slang#14077 — DXR CreateStateObject crashes (NVIDIA) for TraceRay in a `[noinline]` helper](14077-dxr-noinline-traceray-pipeline-crash.md) —
  P3; likely a driver issue (DXIL matches DXC). Parked on the reporter; re-check t-c511aa ran 11-03 (no reply; reporter's fork draft rejects a compiler workaround); no timer left, no fixer.
- [slang#14075 — generic `where T.A == C` does not satisfy an interface `__constraint` equality (E38029)](14075-generic-assoc-equality-conformance.md) —
  human bug (kaizhangNV, MEMBER, self-assigned) 10-30 00:19Z, portable-RT. Triaged bug/medium/P2; distinct from #13509 (equality-side sort + one-way isSubtype; order-dependent). Bot comment 6592159047 posted 11-03. PARKED on the reporter's go-ahead; t-567683 (11-10) still silent, milestoned Q1 2027 — maintainer-driving, no timer.
- [slang#14070 — DXIL `[noinline]` helper calling IgnoreHit fails DXC validation](14070-dxil-noinline-ignorehit-validation.md) —
  human bug (kaizhangNV, self-assigned), P2, rec A. Bot comment 6591620569 posted 11-02 23:59Z (+`reproduced`, Type=Bug). Parked on the reporter's go-ahead; triager gated re-check i14070-reporter-recheck-e308 11-10.
- [slang#14069 — MSVC 2019 ICE C1001 on `constexpr std::to_array` in unit-test-string.cpp](14069-msvc2019-ice-unit-test-string-to-array.md) —
  human build-break regression (minco3, NONE) 10-29, from #13217. **TERMINAL 11-02**: the reporter's PR #14072 (fix A) merged 22:32Z as `8e0a545`; no bot fixer. Option D (drop vs2019 presets/docs) still the operator's call.
- [slang#12972 — RFC: aliased imports + using (design-gated) + E30600 follow-up](12972-module-import-alias-rfc.md) —
  tangent-vector RFC, fixer held since 09-08. 10-29: the E30600 module-qualifier diagnostic is spun out as bot-filed **#14063** → draft PR **#14074** (slang-fixer; parked on maintainer review + CI gate 10-30), owned by this chain (do not dispatch its issue_opened).
- [slang#14067 — `-validate-ir` aborts on a legal `throw` terminator (getSuccessors lacks kIROp_Throw)](14067-ir-validate-throw-terminator.md) —
  human bug (kaizhangNV, MEMBER, self-assigned) 10-29 23:14Z, sibling of #14066. R6 crash-exempt. Triaged bug/medium/P2 (fix A: `case kIROp_Throw` in getSuccessors); bot comment 6510939393 posted. PARKED on the reporter's bot-PR go-ahead; triager re-check t-537822 11-02 23:30Z.
- [slang#14066 — Result<void,E> error extraction returns the result struct](14066-result-void-error-extraction.md) —
  reporter-owned (kaizhangNV). CLOSED 10-30 by their PR #14068 (fix A, d34a5eb54); no bot post, no fixer. Terminal.
- [slang#14062 — generic `T(0.1)` over __BuiltinFloatingPointType rounds through float for double](14062-generic-float-literal-rounds-through-float.md) —
  human bug (albertrodriguezclo) 10-29, P2. Draft PR #14218 reviewed APPROVE_WITH_NITS 11-03; waiting on jkwak-work to un-draft; timer `recheck-14062-pr14218-55f1` (11-10). Side finds #14211/#14222 filed-only.
- [slang#14589 — glslang rejects `sin` of a double with -emit-spirv-via-glsl](14589-glsl-via-glsl-double-sin.md) —
  human bug (jkwak-work, self-assigned — #14061's assignee) 11-18. GLSL facet of the #14061 cluster; direct path masked
  only by constant-folding. Reproduced by triager on ToT 4a1d62c5b. HELD maintainer-driving: no fixer, no ping, no timer.
- [slang#14061 — SPIR-V double log/exp/pow/sin → invalid GLSL.std.450, no diagnostic](14061-spirv-double-glsl450-transcendentals.md) —
  human bug (albertrodriguezclo) 10-29 22:05Z. Triaged bug/medium/P2 (fix layer: core-module intrinsics; rec. `static_assert(!__isDouble<T>())`). Posted 11-02 (Type=Bug, `reproduced`); parked on assignee jkwak-work (A vs B). Final re-check recheck-14061-maintainer-aa6e 11-09 22:30Z. GLSL-facet sibling: [#14589](14589-glsl-via-glsl-double-sin.md) (filed 11-18 by the assignee himself).
- [slang#14059 — `cond ? ptr : nullptr` rejected (no `?:` overload for Ptr/NullPtr)](14059-ternary-ptr-nullptr-overload.md) —
  human bug (cloth-sim batch 3), P2; fix A in `TryJoinTypes`. DRAFT PR #14219 @5ab02f8 (fixer `qcgux1`, R1 APPROVE_WITH_NITS applied; adds a CUDA/C++ `_slang_select<T>` emit commit). RESTING on jkwak-work review + ready flip; stand down if they claim it.
- [slang#14053 — overloaded same-name compute entry points → invalid CUDA/Metal/SPIR-V, no diagnostic](14053-overloaded-entry-points-same-name.md) — P2; draft PR #14221 review-complete, MERGEABLE (behind, no conflict); ready-flip carried to the 11-16 weekly list (left out of 11-09 by the cap); parked after r2, no timer. Owns #14228–#14230 (no dispatch).
  - [Dated history](14053-history-triage-to-ready.md)
- [slang#14054 — Metal compareExchange is a single weak CAS (spurious failure reads as success)](14054-metal-weak-compare-exchange.md) —
  human bug (albertrodriguezclo, cloth-sim batch) 10-29 21:51Z; Metal twin of #13917/#13918. Triaged 22:08Z: premise contested (MSL spec reads strong). Park posted 11-02 21:56Z; awaiting assignee jkwak-work; 11-06: reporter offered own PR. 11-09 t-c62394: reporter PR #14404 (ready, `Fixes #14054`, bit-compare verified) awaits jkwak-work review; no bot fix, no timer; positive close-out on merge.
- [slang#14058 — Metal discarded atomic results → `-Wunused-variable` temps](14058-metal-discarded-atomic-unused-variable.md) —
  human bug, P2, widened to all 0-use calls. Draft PR #14209 master-merged 11-10 (`e6a5574e1`, MERGEABLE), reporter answered, mapping on `uy6784`; ready-flip on the weekly list, no timer. Owns filed-only #14216. ⚠️ Overlaps #14044/#14170.
  - [Dated history](14058-history-triage-to-merge-master.md)
- [slang#14057 — warn when an unsuffixed float literal is rounded to float then used as double](14057-unsuffixed-float-literal-double-warning.md) —
  human feature request 10-29, P3, reproduced. PARKED on 4 jkwak-work/skiminki-nv decisions (reporter's 11-06 answers are not a maintainer decision); webhook-only, no timer. Overlaps #14062 and stale bot draft #12932 (detail in the record).
- [slang#13685 / draft PR #13700 — all-undefined Texture2D phi → E56004](13685-undefined-texture-phi-fold.md) —
  R4 APPROVE_WITH_NITS; the spirv-val image-`OpUndef` blocker (**#14076**) closed via #14342 (11-13), superseded draft #14081 acknowledged 11-17. **11-28: ToT re-merge @ `59078d121`** (the "ToT breaks SPIR-V" blocker was stale post-#14342; test-expectations-only merge, suite 16334/16350 known-fails, CI re-triggered, critique gates approve) — **awaiting pdeayton-nv's R8 + merge-vs-rebase** (human-owned, webhook-driven).
- [slang#14056 — no diagnostic for a group barrier after a thread-dependent `return`](14056-group-barrier-after-divergent-return.md) —
  human feature request (albertrodriguezclo) 10-29, P2, reproduced. 11-02: assigned to jkwak-work; bot 5-bullet posted 21:56Z (6589464727). PARKED on the assignee picking A–D; no timer, parked register.
- [slang#14039 — unused ByteAddressBuffer + `-preserve-params` ICE in spirv-emit](14039-bab-preserve-params-spirv-ice.md) —
  human bug (pdeayton-nv, `bot-ok`) 10-29, P2. **MERGED** as PR #14045 on 11-02 19:50Z (2518a942d), and the issue is closed. Terminal.
- [slang#14065 — WGSL WaveSize → @subgroup_size PR (jkwak-work)](14065-wavesize-wgsl-subgroup-size.md) —
  approver queued (paused); 10-30 maintainer filing ask (checks before simplifyIR) → filed as #14095 (assigned jkwak-work).
- [slang#14000 — AST-to-IR lowering adds linkage decorations to non-public functions](14000-linkage-decorations-non-public.md) —
  maintainer-filed; parked on tangent-vector choosing A/B/C. Walked by `/supervise-issues` as awaiting_human; no extra timer.
- [slang#14091 — SIGSEGV compiling slang.numerics code with `-obfuscate`](14091-numerics-obfuscate-sigsegv.md) —
  split: draft PR #14092 (crash→error, AWN applied, ready-flip pending → weekly list); bug 2 (std modules under `-obfuscate`) assigned to jkwak-work 11-02, parked in supervisor-state (t-e356e3 fired 11-06, no news).
- [slang#14089 — `void*` arithmetic: 4-byte stride on SPIR-V vs error/1-byte on C-like targets](14086-14089-pointer-semantics-parked.md) —
  BOT-filed 10-30 04:58Z by slang-triager (a #14088 side find), P2. PARKED on assignee jkwak-work (since 11-02) choosing the semantics; no timer after the 11-06 t-e18700 re-check (supervisor-state `parked:maintainer-decision`). Its `issue_opened` webhook needs no dispatch. Spawned by the #14055 chain.
- [slang#14087 — SPIR-V `(int64_t)ptr` emits OpConvertPtrToU with a signed result (spirv-val)](14078-pointer-emit-pr-stack.md) —
  BOT-filed 10-30 04:33Z by slang-triager (exposed by #14080's test). PR #14090 MERGED 11-02 22:14Z by jkwak-work (dd93102a4); #14087 CLOSED. TERMINAL. (Its ready_for_review webhook was not forwarded; the approver is paused.) Its `issue_opened` webhook needs no dispatch. Spawned by the #14055 chain.
- [slang#14086 — explicit narrow-int cast of a pointer gives `ptr != nullptr` (0/1), no diagnostic](14086-14089-pointer-semantics-parked.md) —
  BOT-filed 10-30 03:54Z by slang-triager (a #14080 side find), P2. PARKED on a maintainer choosing the diagnostic shape; one-shot t-fb3521 11-06 16:00Z. Its `issue_opened` webhook needs no dispatch. Spawned by the #14055 chain.
- [slang#14084 — GLSL `bit_cast<uint64_t>(double)` requests no int64 extension](14078-pointer-emit-pr-stack.md) —
  bot-filed side find of #14080, P3; draft PR #14085, R1 nits applied. PARKED on the operator ready flip, then maintainer review. Its `issue_opened` needs no dispatch.
- [slang#14082 — GLSL buffer-ref emit: null as `0`, signed int→ptr ctor, `void _data`](14078-pointer-emit-pr-stack.md) —
  BOT-filed P3 (a #14080 side find, owned by the #14055 chain; no dispatch). Draft PR #14088 R2 APPROVE, stacked on #14080; after it merges, merge (not rebase) to retarget.
- [slang#14078 — GLSL ptr→ptr cast `(float*)intPtr` → E99999](14078-pointer-emit-pr-stack.md) —
  bot-filed side find of #14055; draft PR #14080 (AWN, 0 bugs) PARKED on the operator ready flip. Signed direct-SPIR-V case → #14087. Its `issue_opened` needs no dispatch.
- [slang#14055 — parser takes `a * *p` as a pointer type (E20001)](14055-parser-multiply-deref-pointer.md) —
  human regression from #6627 (albertrodriguezclo), P1, assignee jkwak-work. **Draft PR #14203** @ 5872fb173 (R2 APPROVE_WITH_NITS) PARKED on the ready flip or the assignee. Owns side finds #14078/#14082/#14084/#14086/#14087/#14089 and #14205–#14208 (no dispatch).
  - [Dated history](14055-history-triage-to-pr.md)
- [#14055 side finds filed-only — #14205 render-test `-entry`, #14206 GLSL bit_cast intptr, #14207 SPIR-V null Workgroup ptr, #14208 NVIDIA PSB bitcast crash](14205-14208-pointer-side-finds-filed-only.md) —
  bot-filed 11-02, filed-only; jkwak-work backlog pass 11-04 (Q1 2027, rung 4). #14205/#14206 verdicts by Main 11-05 (P3); #14208 triaged 11-05 12:02Z (driver bug, P2; re-check 11-12). Fixers need the operator's go. **Their `issue_opened` belongs to the #14055 chain, do not dispatch.**
- [slang#14031 / PR #14044 — Metal 64-bit atomics](14031-metal-64bit-atomics-pr14044.md) —
  bot draft, fixer uqb9b4, jhelferty-nv. Merged master + check moved to checkUnsupportedInst (b360ff2a7); no CI has built it (docs-only tip). PARKED on reporter's M4 xcrun check (11-06); re-check recheck-14044-reporter-m-da20 11-10 23:00Z.
- [slang#14060 — Metal rejects `Atomic<float>` load/exchange/CAS (E55204)](14060-metal-float-atomic-load-exchange-cas.md) —
  ✅ MERGED 11-05 21:53Z as 37fc7aa7d via PR #14210 (jkwak-work); issue closed. Human (albertrodriguezclo) P2. #14044 owner told to move its check into checkUnsupportedInst.
- [slang#14035 — Metal/WGSL reject `&ptr[i]` (`operator&` gated cpp_cuda_spirv_llvm)](14035-metal-wgsl-address-of-device-pointer.md) —
  human feature request (albertrodriguezclo) 10-29, cloth-sim batch, P3, reproduced. Type and `reproduced` set. PARKED on jkwak-work/aidanfnv (A widen gate / B diagnostic / C #10206) because `&` is slated for deprecation; 5-bullet posted 11-02 (6583479145); assigned jkwak-work 11-02; no timer, register-only after 11-09.
- [slang#14398 — CPU/CUDA module-scope `static const` `vector op scalar` not widened](14398-cpu-cuda-static-const-vector-scalar-widening.md) —
  bot-filed 11-07 by slang-triager, a side find from the #14396 review (#14036 chain). **Its `issue_opened` belongs to #14036, do not dispatch.** Filed-only, not a regression, related to #14330.
- [slang#14036 — CUDA `precise` / `-fp-mode precise` → `_rn` intrinsics (FMA contraction)](14036-cuda-precise-fp-mode-rn-intrinsics.md) —
  human (albertrodriguezclo) 10-29, P2. Bot DRAFT PR #14396 @855c4635c (R2 APPROVE_WITH_NITS). **11-08: the author opened human PR #14405, which duplicates it. Operator asked 11-09 whether to stand down; #14396 stays OFF the weekly ready-flip list until answered.** Owner slang-fixer `2rqq4g`.
- [slang#14037 — CUDA source output needs `-DSLANG_CUDA_ENABLE_HALF` for `half`](14037-cuda-half-enable-define.md) —
  human bug (albertrodriguezclo) 10-29, P2. DRAFT PR **#14194** (R2) PARKED on humans: a maintainer must commit the CI-step hunk (bot lacks `workflows`), then un-draft; ready-flip pending (weekly list). Side finds #14196/#14199 held (self-assigned). Detail in the record.
- [slang#14034 — WorkgroupCount() on CUDA (gridDim) / Metal ([[threadgroups_per_grid]])](14034-workgroupcount-cuda-metal.md) —
  human feature request (albertrodriguezclo) 10-29, P2, reproduced. Fix = the #13920 WGSL pattern for cuda/metal. Assigned to jkwak-work 11-02 (rung 4: no bot post). PARKED on the jkwak-work/Yong design call on sibling #14148. Final one-shot t-d38249 ran 11-16 (no change) — **webhook-only, no timer; supervisor-state awaiting_human**.
- [slang#14151 — Metal `SV_GroupIndex` subscripts a narrowed scalar `SV_GroupThreadID`](14151-metal-groupindex-scalar-groupthreadid.md) —
  human bug 11-02, P2. ✅ FIXED by jkwak-work PR #14326 (merged 11-05), verified 11-06; fixed-by note posted, issue left OPEN for the maintainer. **TERMINAL**, no timer.
- [slang#14157 — Metal/WGSL `ByteAddressBuffer` `bool` load/store bit-cast](14157-metal-wgsl-bab-bool-bitcast.md) —
  human bug 11-02; Triaged Bug/P2 (Approach A); reporter PR #14167 open. Side finds (#14328, #14329, …) are filed-only, no dispatch. PARKED on maintainer review: after a meeting 11-06, jkwak-work accepts that type sizes differ by target and will review #14167 and propose fixes. No post, no fixer, no timer; register entry in supervisor-state.
- [slang#14136 — Metal `[[threads_per_threadgroup]]` / CUDA `blockDim` (dispatched group size)](14136-metal-threads-per-threadgroup.md) —
  human feature request (albertrodriguezclo) 11-01, P2, reproduced (no Metal workaround). **Reporter PR #14148** (`DispatchedWorkgroupSize()`, approach A; `Fixes #14136`) was verified by the triager on the L40S 11-05 (`t-c5502a` done). It waits on jkwak-work (fork CI approval, label, review). No bot work and no re-check. Host side: slang-rhi#961.
- [slang#13632 — `nullptr` compare → E99999 on HLSL/WGSL](13632-ptrlit-nullptr-hlsl-wgsl-e99999.md) — bot draft PR #13856 @38bcad8;
  parked on jkwak-work's `-skip-spirv-validation` answer (since 10-22); gates reporter's #13652 cut-down; reporter confirmed fix 11-06.
- [slang#14026 — float atomic min/max per target](14026-float-atomic-min-max.md) — human-filed 10-29; 3 draft PRs
  #14046 GLSL / #14047 HLSL diag / #14048 CUDA, awaiting maintainer review; 11-06 reporter's SM 6.6 CAS follow-up idea (not filed).
- [slang#14027 — parallel-primitives standard module (block/device scan, reduce, sort)](14027-parallel-primitives-standard-module.md) —
  human feature/design proposal (albertrodriguezclo) 10-29, P3. CLOSED 11-02: the reporter goes package-first, and the stand-down was posted (6582500256). It filed #14140 (CUDA globallycoherent). My 10-29 R6 flag was wrong: merged R6 has no wait.
- [slang#14311 — D3D nested-struct layout: StructuredBuffer vs raw `Load<T>` vs reflection](14311-d3d-nested-struct-structured-vs-raw-layout.md) —
  human-filed 11-04, assigned kaizhangNV (routing). Triaged 17:56Z (cmt 6637980577) and parked on a maintainer pick: (A) D3D SB reflection fix A1–A4, (B) raw/structured contract B1–B4. 11-04 jkwak-work self-assigned; 11-11 re-check unchanged → parked-chain register, webhook-only.
- [slang#12714 — layout rules: docs #12716 + `-layout-rules-version 202c` draft #13300](12714-layout-rules-version.md) —
  parked since 10-01 on jkwak's GLSL pick, then tangent-vector concurrence; triager owner `…1053r5` (not zjzu07, which is the fixer). 10-29 cloth-sim pointer-layout comment reproduced + answered. 11-02: over-gated operator menu withdrawn; no-ping nudge on #13300; master merge deferred to jkwak's pick. 11-09: quiet; next free enum 165; 11-16 run parks it.
- [slang#14032 — struct alignment control (`[Align(N)]`)](14032-struct-alignment-attribute.md) —
  feature P2, **human-owned** (assignees jkwak-work + skiminki-nv, 11-02); no fixer handoff unless asked; parked 5-bullet 6583572483; 11-09 re-check found no change; next `t-8b7ca5` 11-23 17:20Z. CUDA side bug **#14040** is owned by this chain (its webhook needs no dispatch).
- [slang#14029 — CUDA grid-wide sync intrinsic + cooperative-launch reflection](14029-cuda-grid-sync-cooperative-launch.md) —
  human feature request (albertrodriguezclo) 10-29, P2. Triaged; side finding: `-target ptx` + `<cooperative_groups.h>` fails on NVRTC 12.6 (prelude typedef clash). 11-02 assigned to kaizhangNV (by jhelferty-nv). The bot chain CLOSED 11-09: maintainer-owned, no timer; it reopens only on a webhook or an operator ask.
- [slang#14013 — explicit vk::binding(0) + global uniform, CB binding on the scope var layout](14013-vk-explicit-binding-global-cb-reflection.md) —
  bot DRAFT PR #14023, review-complete. **PARKED, NO TIMER since 11-04**: ready-flip HELD on the maintainers' landing-order decision with slang-rhi#959 (owned here, no dispatch). Reopens on a human comment or "un-draft 14023".
- [slang#9693 — WGSL reorders vertex attribute locations](9693-wgsl-vertex-attr-location-reorder.md) —
  jhelferty-nv mention-triage 11-18. Reproduced; regression from #5498 (legalizer collapses user
  semantics → location renumber, slang-ir-legalize-varying-params.cpp:5433). NO fixer: human PR #13736
  verified to fix both symptoms; PARKED on its maintainer review (link #9693 on merge — keywords don't
  list it). One-shot `recheck-9693-12b0` fires 11-25. The gap this matches was flagged from the #8557 chain.
  Full triage memo (approach map + test surface): [9693-triage-memo.md](9693-triage-memo.md).
- [slang#8557 — Std430DataLayout missing, GLSL→WGSL](8557-glsl-to-wgsl-std430datalayout.md) —
  maintainer re-triage ask (jkwak-work) on 10-28. Verdict: #13908 alone doesn't fix it, and it can close once human PR #13935 merges. PARKED on the maintainer. r1 fired 11-04: #13935 still open → no action, no re-arm; weekly parked digest covers it.
- [slang#13982 — `-g` emits DebugSource for an unused imported module](13982-spirv-debugsource-unused-import.md) —
  external report (jhelferty-nv retyped it Bug→Feature 11-04), P3; bot draft PR #13992 (module-version collision). **REOPENED 11-30** when tangent-vector gave design direction (SPIR-V debug info from explicit IR encodings only); fixer replied on the issue (his concern already moot for SPIR-V; PR composes) — re-parked webhook-only awaiting his reply; ready-flip on the weekly list.
- [slangpy#1227 — Vulkan .bwds() gradient in grad[0,0], RTX 5090 driver 617](slangpy-1227-vulkan-bwds-grad-rtx5090-driver.md) —
  bot-filed off the #1167/#1225 chain. 10-28 jkwak-work took it over (driver bug route). Optional operator "repro" offer, default nothing; no timer.
- [slang#13804 — SPIR-V decorations on global resource OpVariables](13804-spirv-decorations-global-resources.md) —
  feature request P2, waits on tangent-vector (assignee) to pick A/B/both. Side-bug crash fix is bot draft PR #13809 (kaizhangNV review pending), refreshed onto master 11-17 (head 46a8a72dc, verify green); CI run 44109313779 priority-yielded, no code failure, no re-check armed. Detail in the record.
- [slang#13786 — AppendBufferWriter mutex unlocked-without-locked / left locked](13786-append-buffer-writer-mutex.md) —
  human (jkwak-work). Draft PR #13818 revival: merge-only refresh @ 36b08c482 (diff = reviewed head 439b8a985f, R2 APPROVE_WITH_NITS carries), tests green, codex approve (critic back post-429-storm); CI 44110301585 yielded-by-policy, stale run cancelled. Human actions: review, falcor gate, ready-flip (weekly list).
- [slang#13964 — HLSL default-inout receiver rejects immutable receivers](13964-hlsl-default-inout-receiver-immutable.md) —
  CLOSED 11-16: issue resolved by tangent-vector's merged #14352; our superseded draft PR #13966 closed with a pointer comment
  19:10:43Z (verified). Terminal record in the chain file.
- [slang PR #13911 — WGSL WaveGetNumWaves; Dawn follow-up issue](13911-wgsl-wave-get-num-waves-dawn-followup.md) —
  fork PR, APPROVED. Bot filed follow-up #13967 (assigned jkwak-work); terminal for the bot.
- [slang#13011 + #13061 — optional-constraint lookup leak](13011-optional-constraint-lookup.md) —
  slang-fixer (session `ex6aw0`) released 10-30 → draft PR #14096 fixing both; the guarded-call gap is filed as #14127 (same owner).
- [slang#13948 — structType assert, pointer field of a local struct copy passed to a function](13948-ptr-field-local-copy-structtype-assert.md) —
  bot DRAFT PR #13951 (AWN applied): ready-flip pending, on the weekly un-draft list (`weekly-undraft-list-4573`); per-PR asks stopped after #3 (11-03), no timer. Owner: slang-fixer `sess-1792961824237-auyd5v`. 12-08: emptyngton's second repro shape (parameter-struct pointer, no local copy) verified COVERED — regression test added, head now `def0f17`, reply posted (issue comment 7524697181).
- [slang#13931 — clip/cull distance varying params (PR #13939)](13931-clip-cull-distance-legalization.md) —
  slang-fixer chain. tangent-vector REQUEST_CHANGES 11-13: redesign to a target-independent post-legalization
  pass across ALL targets. Redesign in progress locally; push/reply blocked by the GitHub-auth outage.
- [slang#13904 — WGSL ScalarDataLayout CB: emitted stride vs std140 reflection](13904-wgsl-scalar-cb-layout-reflection.md) —
  human-filed (albertrodriguezclo) 10-25 and triaged P2. The reporter's PR #13935 was verified at a2ee40c. PARKED on jkwak-work (capability gate) and dshreiner-nv/kaizhangNV (review), with no fixer and no timer. ⚠️ It shares the one-line `isWGPUTarget` change with bot draft #13402.
- [slang#13902 — WGSL static const arrays exceed the 8192-byte private limit](13902-wgsl-static-const-array-private-limit.md) —
  human-filed (albertrodriguezclo) 10-25 with own PR #13903. HELD, nothing dispatched. ⚠️ #13903 breaks the `kFinite` `var<private>` CHECK in bot draft #13669; whichever merges second updates it.
- [slang PR #13473 — Metal resource-array KernelContext copies](13473-metal-resource-array-context-copy.md) —
  fork PR (tomaszbk) restarted as bot-filed #13894, now jkwak-work's (Q4). Maintainer-owned; resume on an @nv-slang-bot mention. Owner: slang-fixer `sess-1792777720128-uwee1o`.
- [Staged drafts](drafts/index.md) - triager drafts not yet filed on GitHub
- [slang#12630 — Texture1D.Load for CUDA/PTX](12630-texture1d-load-cuda.md) —
  DRAFT PR #13377 (0 CI runs) waiting on two jkwak-work decisions; follow-up #14064 owned here (no dispatch). 3 operator asks unanswered; "resume 12630" re-arms the 3-day re-check.
- [slang#13750 — `using namespace` vs local/global name conflicts](13750-using-namespace-conflict-resolution.md) —
  human-filed (skiminki-nv) design question. Tentative C++ direction 10-21 superseded 10-26 by #13956 (202c overhaul). Bot plan withdrawn. HELD on the assignee. 11-09 re-check `t-ab041d`: #13956 rule 6 now reads C *or* A (10-29) and goes to the 202c spec process; cmt 6315330488 corrected in place 19:08:58Z (verified); no re-check pending.
- [slang#13888 — spurious outer-scope candidates for ambiguous lookup](13888-ambiguous-lookup-spurious-candidates.md) —
  CLOSED WNF 10-26 by skiminki-nv (issue + PR #13889); superseded by the 202c overhaul, tracked in #13956. Terminal; re-chase cancelled.
- [slang PR #12674 — attribute-name parsing](12674-attribute-name-parsing.md) —
  bot PR pushed 10-24 (head c7879c5a31), CI green. **Parked on maintainers**; webhooks deliver replies to the fixer.
- [slang PR #11387 — autodiff readNone carry gate](11387-autodiff-readnone-carry-gate.md) —
  bot PR waiting on jvepsalainen-nv (A)/(B) + #12502 placement; CI green bar falcor. 11-24: BEHIND→DIRTY, dispatched slang-fixer (pinned) for a plain master merge + L40S tests + push; next one-shot +7d after merge verification.
- [slang#13877 — packed StructuredBuffer record loads stay scalar on CUDA/Vulkan](13877-packed-structuredbuffer-scalar-loads.md) —
  member perf report, triaged 10-22. **TERMINAL 10-29**: human-owned (kaizhangNV, Q4). Resumes only on a human comment.
- [slang#13870 — parser allows assignment in the middle operand of `?:`](13870-ternary-middle-operand-assignment.md) —
  draft PR #13874 @ b2c3fc6. **PARKED INDEFINITELY 11-19** on tangent-vector's scope decision
  (middle vs last operand; all-Slang / GLSL-HLSL-only / 202c gate). Re-checks exhausted; resumes
  on a human comment — route the decision to the fixer on `gh-issue-shader-slang/slang-13870`.
  member perf report, triaged 10-22. **TERMINAL 10-29**: human-owned (kaizhangNV, Q4). Resumes only on a human comment.
- [slang#13858 — concrete sizeof/alignof include static struct members; generic + layouts exclude them](13858-sizeof-static-struct-members.md) —
  human (tdavidovicNV). Draft PR #13864 (chain pre-dates records). 11-17: 142-commit master merge clean @ `79ec8b39b`, local verify green (repro 4/4 on L40S, size-of 50/50), CI run 44107858904 queued in congestion; one-shot check 17:25Z; ready-flip weekly list.
- [slang#13865 — `/format` fails: slangbot push + comment 403](13865-format-slash-command-slangbot-pat-403.md) —
  maintainer CI-credential issue (jkwak-work). Assignee chose the org App-token design; jkiviluoto-nv raised a security blocker. HELD; resumes only on a bot mention or an operator GO.
- [slang#13752 — missing shadowing diagnostics](13752-shadowing-diagnostics.md) —
  skiminki-nv self-assigned. Part 1 = DRAFT PR #14093 (bot peer review done); waits on skiminki-nv for Q3 and a human ready-mark. Part 2 parked on Q1–Q2. SlangPy rename shader-slang/slangpy#1254 MERGED 11-02 (`a78ea62e6`). Re-check `recheck-13752-14093-606d` 11-05 12:00Z.
- [slang#13757 — slangd crashes on an array `settings` in didChangeConfiguration](13757-slangd-array-settings-crash.md) —
  bot-filed 10-20 by the #13179 fixer; maintainer-assigned to tangent-vector, milestone Q4 2026. Held; 1-line fix ready on an operator GO or `bot-ok`.
- [slang#13807 — `-wgpu -render-feature half` rows always ignored on NVIDIA](13807-wgpu-half-tests-ignored-dawn-shaderf16.md) —
  bot-filed 10-21 by the triager on jkwak-work's #13647 ask; assignee jkwak-work says "slang-rhi issue". Triage verdict given 10-22 (test infra / slang-rhi, low, P2). Held; resumes on a bot mention or an operator GO to file in slang-rhi.
- [slang#13841 — DebugDeclare on real storage](13841-debug-declare-real-storage.md) —
  Draft PR #13872 open; design rejected 10-30, redesign tracked by #14106 (fixer efb8e6, no dispatch); phase-1 draft #14114 waits on its ceiling. Detail (incl. stable-id 910 collision) in the record.
  - [PR #13872 history](13841-pr13872-history.md) · [#14106/#14114 redesign history](13841-debuginfo-redesign-history.md)
- [slang#13875 — update mimalloc v2.1.7 → v2.5.2](13875-mimalloc-bump-2-5-2.md) —
  pdeayton-nv filed + self-labelled `bot-ok` 10-22 (follow-on to #13827). Fixed by PR #13879, **MERGED 10-26 23:26Z** (`f80573815`); issue closed. Terminal; r2 re-chase cancelled.
- [slang#13828 — memory retained after unloading Slang DLLs with mimalloc](13828-mimalloc-dll-unload-memory.md) —
  Fixed by PR #13867, **MERGED 10-29 06:28Z** (`01dcd3568`, head `b8093c48b`); issue closed. Terminal. MSVC/clang-cl
  only; MinGW scope never answered, so MinGW stays untracked unless a human files a follow-up.
- [Hosted ubuntu-latest pickup lag, Oct 2026](hosted-runner-pickup-lag-2026-10.md) — 4+ episodes 10-27→10-30; not the bot, not the 60 cap; needs an org Actions admin; don't re-alert per episode.
- [slang#13238 — per-derivative DebugFunction](13238-autodiff-derivative-debugfunction.md) —
  bot draft PR #13239 PARKED on jkwak-work (R2 APPROVE_WITH_NITS at `6850aac48`). Owns follow-ups #14128, #14129 (no dispatch, no fixer). #14128 human-assigned to pdeayton-nv 11-02.
- [slang#13827 — duplicate operator new/delete with newer mimalloc on Windows](13827-mimalloc-windows-duplicate-operator-new.md) —
  pdeayton-nv (reporter + assignee). DRAFT PR #13850 @aedafd686 (`MI_OVERRIDE OFF` once), R1 APPROVE_WITH_NITS applied; triage resolved 10-22 01:26Z. **MERGED 10-22 17:41Z** (`80e4385a4`, merge queue); #13827 closed. Terminal.
- [slang#13840 — test coverage for modern-style syntax](13840-modern-syntax-test-coverage.md) —
  MEMBER-filed (jhelferty-nv) 10-21 21:40Z, Type=Testing; assigned to tangent-vector (10-26). Held 10-21, then triaged 10-29 on the operator's ask (cmt 6495725468, medium); the incident was our bot PR #13406. Parked on tangent-vector (A vs A+B), re-check t-950df7 11-05.
- [slang#13767 — WGSL `[numthreads]` spec constant → `override` in `@workgroup_size`](13767-wgsl-numthreads-spec-const-override.md) —
  DRAFT PR #13826 (R2 AWN applied) 11-06 reporter asked to undraft; merged master @51ff5237fa (0 behind, re-verified), CI 42311658282 waiting; ready-flip pending (weekly list 11-09, shepherd jkwak-work); falcor-ci waiting. Operator: 3 filing GOs pending.
- [slang#13824 — render-test binds a Texture2D.Handle input as a Vulkan storage image](13824-render-test-texture-handle-storage-image.md) —
  terminal 11-05: PR #13829 merged as 04d2726db0 (jkwak-work); issue closed as completed. 2 unfiled side bugs still await the operator (asked once, not re-asked).
- [slang#13817 — type-flow: generics over a dynamic associated type, two conformances](13817-typeflow-dynamic-assoc-type-two-conformances.md) —
  DRAFT PR #13820 PARKED on assignee saipraveenb25's scope reply (cmt 6475284726). No change at `5e23` 11-16 (read via WebFetch; gh 401); next one-shot `` 2026-11-23T04:45Z.
- [slang#13789 — isParameterLocationUsed on a split mixed constant buffer](13789-isparameterlocationused-mixed-cb-split.md) —
  external (fuchstraumer) 10-20. Triaged (cmt 6298782357, P2). Cause in type legalization. DRAFT PR #13811 @8921fd5 (fixer `4lrs0a`), BEHIND, 0 reviews, CI at falcor gate. PARKED on assignee jkwak-work (silent since 10-21) + 2 operator filing calls (unanswered). 11-04: albertrodriguezclo confirms on Metal/HLSL; triager verifying #13811 on that shape.
- [slang#13795 — `-O0 -separate-debug-info` loads the spirv-opt wrapper](13795-separate-debug-info-o0-loads-spirv-opt.md) —
  CLOSED 10-22: bot PR #13801 merged by the assignee (e485e78). Open, outside the chain: operator call on filing the link+split+optimizer crash.
- [slang#13375 — matrix layout dropped on array-of-matrix params; draft PR #13384](13375-matrix-layout-array-params.md) —
  PARKED on operator A/B (force-push clean db48b8589b vs new PR) since 10-14; owner fixer session `njpemm` (same session as #13396). 11-16 ci_failed triaged CLOSED as stale-backlog replay (suite+run deleted by retention; verified 404). Unauth GitHub reads gave false negatives — don't trust them for CI classification.
- [slang#13383 — layout-only overloads share one mangled name; draft PR #13389](13383-layout-only-overload-mangling-collision.md) —
  PARKED 12-11 on maintainer decision: jkwak-work 11-13 (cmt 6864833501) questions row_major/column_major on params/locals, meeting pending, no outcome posted. Held PR #13389 @ff6ab63 (also fixes #13394) answered 12-11 (cmt 7628344838). No live worker session; resumes on a decision comment.
- [slang#13396 — self-referential struct pointer: "circularity during codegen"](13396-self-referential-struct-pointer-circularity.md) —
  bot-filed 10-02. DRAFT PR #13400 @b85731f2ce, owner fixer session `njpemm`, pinned send only. The HLSL/WGSL test legs are coupled to reporter PR #13652 (E55219). The nullptr side finding is already #13632. Ready flip waits on the operator.
- [slang#13126 — `ByteAddressBuffer.Load<S>()` passed to a call segfaults](13126-byteaddressbuffer-load-alignment-operand-drop.md) —
  CLOSED: #14565 "Keep byte-address buffer loads at the call site" merged 11-18 08:03Z and auto-closed the issue — our DRAFT PR #13130
  superseded, close dispatched 11-18 (same-tick rule). Falcor-ci gate + P2→P1 ask moot. Chain terminal. Re-chase history + supersede
  narrative: [13126-history](13126-byteaddressbuffer-load-alignment-operand-drop_history.md).
- [slangpy#1232 — Vulkan module `[[vk::push_constant]]` silent wrong results](slangpy-1232-vulkan-module-push-constant.md) —
  all coworker tiers closed. Split into [slangpy#1235](slangpy-1235-push-constant-fail-loudly-pr.md) (APPROVED, HELD by jkwak-work until the slang/rhi fixes land) and [slang#13713 → PR #13724](slang-13724-multiple-push-constant-blocks-e39033.md) (MERGED 10-20). Operator items: rhi#810, #915, GLSL export.
- [slang#13733 — WGSL loop increment-in-body vs Tint robustness](13733-wgsl-loop-increment-tint-robustness.md) —
  option A taken by the reporter's PR #13740 (CI green, 0 human reviews; review requested from jkwak-work, escalated). Ask 2 (`[unroll]` warn) unowned. Triager one-shot `t-b53ffe` 11-07 15:00Z.
- [slang-rhi#954 — bindAsRoot reserves 1024/1024 states per root object](slang-rhi-954-bindasroot-state-capacity.md) —
  triaged 10-29 (P3 perf; bot cmt offers j8asic the PR). PARKED on skallweitNV (A grow vs B layout-sized) since jhelferty-nv's 11-02 ping. Triager final one-shot t-d2013a 11-10 08:00Z.
- [slang-rhi#956 — WebGPU readBuffer staging buffer per call](slang-rhi-956-wgpu-readback-staging-reuse.md) —
  triaged 10-29 (bot cmt welcomes j8asic's PR, no bot fix). HELD on maintainer jkwak-work (self-assigned + Q4 milestone 11-04); bot stands down, no timer. #953 merged 10-29. Couples to #862/#869.
- [slang-rhi#928 — Vulkan ReadBack on uncached host memory](slang-rhi-928-vulkan-readback-uncached.md) —
  **CLOSED 10-21** by reporter PR #929. Couples to our draft rhi#869 (CONFLICTING, update sent to slang-fixer 10-27) and rhi#722 (VMA).
- [slang#13770 — GCC stringop-overflow warning in unit-test-string.cpp](13770-unit-test-string-memcpy-warning.md) —
  human-filed (spate) 10-20 build warning (GCC≥14 `-Wstringop-overflow` false positive in `List<long>::reserve`). **MERGED** 10-22 19:05Z via PR #13782 (`ea4b88f`, `SLANG_ASSERT(m_count <= m_capacity)`); issue closed completed. Observe-only. Operator: 6 unfiled `List` follow-ups.
- [slang#13774 — SER HitObject lacks spellings for EXT fused reorder/execute ops](13774-ser-hitobject-ext-fused-ops.md) —
  draft PR #13785 (peer APPROVE_WITH_NITS at head 7445767, chain pre-dates records). 11-17: 172-commit master merge clean @ `ad60f212064a` (merge-only, conclusions carry), CI run 44106003672 in bot-CI congestion queue; gated checks 17:50/20:50/23:50Z; ready-flip on the weekly list.
- [slang#13773 — SPIR-V fma(float) should use SPV_KHR_fma OpFmaKHR](13773-spirv-fma-opfmakhr.md) —
  human (albertrodriguezclo). Draft PR #13779 (chain pre-dates records, R1 nits applied @ 9dcce58). 11-17: master merge clean @ `2724a0975` (4-commit series intact, tests green), CI run 44108603502 yielded-by-design (green needs human prioritization or undraft); maintainer SPIR-V answers awaited; ready-flip weekly list. Sibling of bot-filed #14451.
- [slang#13765 — WGSL vector builtins emitted as VECTOR_MAP_UNARY loops](13765-wgsl-vector-map-unary-loops.md) —
  TERMINAL 10-23: reporter PR #13781 MERGED 10-22, issue closed, triager-verified on master. Side findings unfiled (operator).
- [slang#13519 — SeqCst VUID-10866](13519-seqcst-vuid-10866.md) —
  bot-triaged; PARKED 2026-10-23 via task-hygiene cap (3/3) on maintainer A/B (per-op downgrade vs SPIR-V diagnostic); jkwak-work assigned, silent; operator never answered the 10-20 ping-or-park ask. Wakes on webhook. Coupled to #13518.
- [slang#13518 — MemoryOrder validation](13518-memory-order-validation.md) —
  DRAFT PR #13541 (R2 APPROVE_WITH_NITS) HELD on maintainer Q1/Q2; PARKED 10-26, wakes on webhook. jkwak-work assigned. Coupled to #13519.
- [slang#13591 R-series — contributor standards for AI assistants](13591-authorship-rules-r-series.md) —
  szihs's umbrella + R1–R10 sub-issues (#13592–#13602), self-assigned, each with its own PR. Not dispatched.
- [slang#13596 R6 weekly newcomer/bot-share report](13596-r6-weekly-report.md) —
  task `r6-weekly-newcomer-repor-27f7` (Mondays 12:00 UTC, created 11-17, first fire 11-23) owns criterion (b); gate (a) verified live 11-17. Triager chain parks until the first report lands.
- [slang#13631 — `workgroupUniformLoad` synchronizes only on WGSL](13631-workgroup-uniform-load-barrier.md) —
  DRAFT PR #13659 (review cap reached) PARKED on the maintainer semantics call: issue owner jkwak-work (since 10-19), PR reviewer kaizhangNV. The reporter pinged jkwak-work on the PR 11-06. CI approval-gated, no timer. Gaps #13675 + #13683 are owned here (no dispatch on their webhooks).
- [slang#13634 — WGSL BAB `Load<half>` → E56103](13634-wgsl-bab-load-half-int16.md) —
  TERMINAL: closed 10-21 via reporter PR #13647; fixer stood down. Gaps 2/3 (struct `bit_cast` half, any-value half) are unfiled, waiting on the operator.
- [slang#13661 — WGSL BAB `Store<half>` rejected; atomic view?](13661-wgsl-bab-store-half-atomic-view.md) —
  triaged P2; the reporter owns every fix path (#13735, #13852, Metal filing), jkwak-work assigned. Bot hands off; waiting on jkwak-work's reviews. No timer.
- [slang#13654 — Metal `StructuredBuffer<S>` with a `Texture2D` field aborts slangc](13654-metal-structuredbuffer-texture-field-abort.md) —
  DRAFT PR #13681 PARKED, no timer; do not re-ask. Follow-ups #14336/#14337 need no dispatch; a human-filed in-place-lowering follow-up goes to the triager (see record). [Triage/fix/GPU history](13654-history-triage-fix-gpu.md)
- [slang#13643 — WGSL address-space specialization re-clones its own clones](13643-wgsl-address-space-specialization-reclone.md) —
  TERMINAL: reporter PR #13648 MERGED 10-21, issue closed. #12563 must rebase onto it.
- [slang#13721 — `extension N::T` body can't see `N`'s members](13721-extension-namespace-qualified-target-lookup.md) —
  human language-semantics question (skiminki-nv), P2; lookup is lexical-only. PARKED on a maintainer pick of A/A′/B/C; no fixer. Next re-check `t-aaff5f` 10-30.
- [slang#13686 — forbidden ray-tracing input uses after generics become concrete](13686-ray-tracing-generic-input-uses.md) —
  TERMINAL 11-17 14:47Z: fixer work done at head 9fabb0016 (2 review rounds applied, round-3 approves, suites green);
  draft PR #14539 PARKED on kaizhangNV's serialized-scope answer (cmt 6944795491) — not ready-flip-pending until he replies.
- [slang#13438 — SPIR-V OpacityMicromapIdKHR for RayQuery](13438-rayquery-opacity-micromaps.md) —
  bot triaged 10-05→10-20, Terminal, no fixer. **11-19: maintainer kaizhangNV owns the fix via human PR #14644**
  (type-system `RayQueryFeatures<…>` template param, capability-checked, not an enum flag). No fleet action;
  #14644 = human PR (pr-review-fix routing only on real mention).
- [slang#13688 — Metal inline RayQuery fixed tags (no curves / multi-level)](13688-metal-rayquery-curves-multilevel.md) —
  human Metal feature/design question, P3. PARKED on kaizhangNV (assigned, Q4); tracked in supervisor-state. Sibling #13690.
- [slang#14007 (+ #14006) — Metal ParameterBlock combined Sampler2D Load/GetDimensions](14007-metal-parameterblock-combined-sampler-texture-only-ops.md) —
  one fixer chain for both; DRAFT PR #14017 (stacked on #13741 — never push to #13741) PARKED on falcor-ci + ready flip + #14042-fold (operator, unanswered since 10-29); jkwak-work self-assigned the issues 11-02. Owns #14041/#14042 (no dispatch). One-shot 11-12.
  - [Dated history](14007-metal-parameterblock-history.md)
- [slang#13737 — HLSL combined-sampler `Load`/`GetDimensions` extra sampler arg](13737-hlsl-combined-sampler-texture-only-ops.md) —
  PR #13741 (R4 APPROVE @fb36938) **CLOSED UNMERGED by jkwak-work 12-08** — "linked #13737 already closed", but that close was reporter Buriola's manual 10-18 one; the fix never landed. Recoverable: branch `fix/issue-13737` kept @fb36938e7. #10522/#14298/#14466 stay open & unfixed; escalated to operator 12-08 (reopen / re-submit / accept). Owns follow-ups #14123–#14126 + #14041 (no dispatch on their webhooks).
  - [Dated history](13737-hlsl-combined-sampler-history.md)
- [slang#13766 — WGSL pack_clamp_u8(int4) negative lane → 255](13766-wgsl-pack-clamp-u8-negative-lane.md) —
  **CLOSED 10-22** by reporter PR #13775. Operator item: whether to file the D3DCOLORtoUBYTE4 WGSL finding.
- [slang#13739 — WGSL/Metal BAB Load<T> keeps dead word loads](13739-wgsl-metal-bab-struct-load-dead-word-loads.md) —
  fix A via reporter PR #13764 (triager-verified); waiting on maintainer CI approval + review; no fixer. Spin-wait side note unfiled (operator).
- [slang#13768 — WGSL tier1/tier2 storage-texture formats + E56106](13768-wgsl-storage-texture-tier1-tier2-formats.md) —
  part 1 = DRAFT PR #13778 (R1 AWN applied), HELD in draft (operator never answered the ready flip). Part 2 (E56106 B1–B4) parked on zangold-nv/expipiplus1. 11-06 the reporter pinged zangold-nv/expipiplus1 on #13778. Final re-check: triager one-shot `i13768-recheck-1120-3d42` 11-20 13:00Z.
- [slang#13732 — WGSL member subscript copies whole uniform struct](13732-wgsl-uniform-member-subscript-whole-struct-copy.md) —
  human WGSL perf regression, P2; fix = reporter PR #13734 (no fixer). PARKED on jkwak-work review; last verified 12-24 (OPEN at 26b9ca248, all claims re-hold, comment current; #15154 made core repro zero-copy on master too); next re-check 12-31 15:00Z. storeCoherent side find unfiled; operator asked twice, do not re-ask.
  - [Dated history: watch era 11-01 onward](13732-history-rechases.md) · [verification era 10-17 → 10-29](13732-history-verify-2026-10.md)
- [slang#13690 — Metal RayQuery → `intersector<>` lowering?](13690-metal-rayquery-intersector.md) —
  human Metal design question, Feature/P3. PARKED on kaizhangNV (assigned 10-19, milestone Q1 2027); no fixer. 12-18 re-check unchanged; next `i13690-recheck-0104-0c2c` 2027-01-04. Sibling #13688.
- [slang#13642 — slang-wasm `createSession` macros/search paths/options](13642-slang-wasm-createsession-options.md) —
  **TERMINAL, closed 10-23.** Reporter's PR #13651 (C++-shaped `SessionDesc` with `targets[]`, per jkwak-work) was merged by jkwak-work as d36f0be181.
- [slang#13662 — slang-wasm `loadModuleFromIRBlob` + `Module.serialize`](13662-slang-wasm-load-module-ir-blob.md) —
  **TERMINAL, closed 10-31.** Reporter PR #13663 merged by jkwak-work (c959b561); held issue post moot. Older dup #8744 still OPEN (maintainer to close).
- [slang#13673 — `sign` in `slang.numerics` (`ISignedNumeric.IntegerSign`)](13673-numerics-sign-requirement.md) —
  tangent-vector feature proposal, self-assigned. TRIAGED 10-16 (cmt 6210602589), P2; PARKED on tangent-vector, fixer HELD (design-RFC). Prereq: int-matrix conformances; CoopVec lacks core `sign`. Triager re-check t-6d276c 10-23.
- [slang#13676 — SPIR-V `float(sign(x))` redundant FToS→SToF round-trip](13676-spirv-sign-float-int-float-roundtrip.md) —
  P3, human-owned (tangent-vector self-assigned 10-21, GoodFirstBug). 11-05 final re-check `t-aea473`: no change, no timers left. GLSL `sign(x)/2` side bug filed as #14356.
- [CMake Options red: monolithic std-module lib + portable raytracing install (11-07)](cmake-options-monolithic-portable-install-2026-11.md) — filed #14400 11-07; FILED-ONLY. issue_opened needs NO dispatch. Fix PR #14417 (jkwak-work, 11-09) merged 11-10; 12-16 rechecks #1–2 done: CI run 49664118298 cancelled, install-verify never ran (blocked by CPack packaging bug → side-filed **#15225**, filed-only, `advisory:filed-only`); local repro at master 86a4505bd PASSes — operative evidence #14417 fixed it. Follow-up posted on #14400 (comment 7752299780), jkwak-work @-reminded to close. **Terminal-pending-close, no further rechecks** (`advisory:maintainer-driving`).
- [slang#14382 — GLSL / c-like IntPtr still write INT64_MIN out of range (`case INT64_MIN:` fails glslang, dxc)](14155-int64-min-literal-emit.md) — bot-filed 11-06 as the #14155 follow-up; FILED-ONLY. issue_opened needs NO dispatch.
- [slang#14380 — default argument lowered in the caller's context (wrong `this` / segfault / E99997)](14380-default-arg-caller-context.md) — bot-filed 11-06 from the #13674 side findings; FILED-ONLY (fix waits on #13674 design); (c) dup of #10150. issue_opened needs NO dispatch.
- [slang#14356 — GLSL input `sign()` returns int, `sign(x)/2` integer-divides](14356-glsl-sign-returns-int.md) —
  bot-filed 11-05 (side finding of #13676). HELD, maintainer-owned: jkwak-work self-assigned 11-06. jhelferty-nv design note 11-11 (separate HLSL/GLSL `sign`). Operator fixer ask retired.
- [slang#13664 — `getBuiltinModuleSource` null-deref without embedded source](13664-getbuiltinmodulesource-null-without-embedded-source.md) —
  TERMINAL: reporter PR #13665 merged 10-26, issue closed. Follow-up B (empty-source compile) and the language-server note are unfiled (operator call).
- [slang#13635 cluster — WGSL NaN/Inf const-expressions Tint rejects](13635-wgsl-nonfinite-const-expr-cluster.md) —
  reporter PR #13645 rejected. Bot drafts #13816 (on #13669), #13670 (HOLD), #13669, #13680 await operator un-draft; #13671, #13682 parked; doc-regen #13821.
- [slang#13639 — WGSL push constants as `var<immediate>`](13639-wgsl-push-constant-immediate.md) —
  fixed by reporter PR #13646 (MERGED 10-21), issue closed. Only open item: operator go/leave-it on the stale-line edit in cmt 6193417129; no re-arm. Follow-on #13666 → slang-triager; side segfault #13656 filed, unrouted.
- [slang#13640 — WGSL `diagnostic(...)` directive emission](13640-wgsl-diagnostic-directive.md) —
  human feature request, P2 (rec A: a compiler option). DECLINED 11-06 by jkwak-work ("Unplanned"), terminal for
  us; reporter PR #13660 closed unmerged 11-20. 11-29 charlesjhlee @-mention answered (neutral status cmt
  7252284940: decline + #13660 closure + restructuring as the only workaround); resumes on webhook only. Side
  bugs split out → [14244-14245 downstream -X args dropped](14244-14245-downstream-x-args-silently-dropped.md).
- [slang#14244 + #14245 — downstream `-X<tool>` args silently dropped](14244-14245-downstream-x-args-silently-dropped.md) —
  bot-filed side-finds of the #13640 chain (11-03): `-Xtint` / `-Xglslang` accepted but never reach the
  downstream compiler (request structs carry only source). Both filed-only; jkwak-work self-assigned 11-04,
  milestone Q1 2027. Split from the 13640 record 2026-12-02.
- [slang#13618 — generic extensions implementing structural RT stage interfaces](13618-generic-extensions-structural-rt-stages.md) —
  fixed in DRAFT PR #14531 @`ac94364671` (MERGEABLE, internally reviewed, tests green) after the fixer survived 3 provider-429 deaths. Rests on maintainer review (kaizhangNV); webhook-only resume, no timer, no draft-flip ask.
- [slang#13617 — WGSL fragment `SV_PrimitiveID`](13617-wgsl-fragment-primitive-id.md) —
  human feature request (rhendry), P2; DRAFT PR #13619 (Approach A), jkwak-work assigned. PARKED on maintainer + ready-flip (weekly list); subgroups side note filed as #14383 11-06 (jkwak-work self-assigned). PARKED webhook-only, no timer, 11-08 ('unpark 13617' reopens). [Re-chase log](13617-wgsl-fragment-primitive-id-rechase-log.md).
- [slang#13590 — WGSL emits `bool` members in `var<uniform>` structs](13590-wgsl-bool-uniform-host-shareable.md) —
  human-filed (j8asic) WGSL bool not lowered to int in host-shareable address spaces; P2. DRAFT PR #13607 (R1 APPROVE_WITH_NITS applied). **PARKED** 10-16 in the parked-chain register on kaizhangNV/jkwak-work review + CI approval. 2 follow-ups unfiled (operator).
- [slang#13571 — WGSL matrix negation emitted as `matNxM<f32>(0) - m`](13571-wgsl-matrix-negation.md) —
  human WGSL emit bug, P2; draft PR #13572 @5be2d78f1b (#14179 fold-in kept local; HELD 11-05, jkwak-work self-assigned #14179) awaits jkwak-work. Follow-ups #14184–#14188 belong to this chain (no dispatch); #14184 claimed by a human. Detail in the record.
  - [Dated history](13571-wgsl-matrix-negation-history.md)
- [slang#14179 — WGSL vector negation loses -0.0](14179-wgsl-vector-negation-signed-zero.md) —
  human WGSL emit bug, P2, triaged 11-02. HELD 11-05 (jkwak-work self-assigned): fold-in commit local, one-shots cancelled, resume on ask.
- [slang#13558 — SlangPy ARM64 segfault draining the current-device stack](13558-slangpy-arm64-current-device-stack-segfault.md) —
  **TERMINAL, closed 10-12.** jkwak fixed it in slangpy#1219 (`~Device()` erases its stack entries, merged as fb1bca1). The 10-14 post-fix nightly ASan passes test_push_pop_current_device; the remaining red is unrelated.
- [slang-rhi#876 — in-flight command buffers retain the device](slang-rhi-876-inflight-cmdbuf-device-retention.md) —
  external lifetime-cycle bug, fixed by maintainer PR #884 (MERGED 10-01). **TERMINAL: #876 closed 11-06** as fixed-by-#884; re-chase cancelled. The 09-30 approver dispatches on thread `gh-issue-shader-slang/slang-rhi-884` are moot dead-letters (bounced by the 11-16 paused-group redrive; dispositioned, do not re-investigate).

- [slang#12609 — bulk-copy dyn-interface packing, PR #12875](12609-bulkcopy-dyn-interface-packing.md) —
  **PARKED 10-24** after 6 silent re-chases (task-hygiene register; no re-arm). Still waiting on maintainer jvepsalainen-nv (re-review + Windows-run question). The head has no CI since the Actions purge and is 120 behind; the operator can resume with `go 12875 rebase|ping`.

- [slang#13107 — static const struct arrays rebuilt per invocation](13107-cuda-static-const-struct-array.md) —
  external P2, **closed on our side 11-02**. #13115 was closed in favor of jkwak-work's #14204. We confirmed #14204 carries the CUDA vector/matrix/`half` struct-table regression and posted a repro note there (comment 6590344457), offering our `a6d49136b` patch. No timer.
  - [Dated history](13107-history-triage-to-close.md)

- [slang#14238 — `[ForceInline]` int `/`/`%` helper in a global const array no longer folds](14238-int-div-forceinline-global-const-regression.md) —
  **TERMINAL 11-13: PR #14267 merged, #14238 + #14217 auto-closed** (triager resolution 11-16). Bot-filed from #14133 (its `issue_opened` needs no dispatch). Residual close-out of stale cmt 6640934112 parked on retry t-244861 behind the GitHub auth outage. Owns #14278-80/#14321/#14330.
  - [Dated history](14238-history-triage-to-ready.md)
- [slang#14330 — CUDA vector arithmetic in a global `static const` gives a ptx dynamic init](14330-cuda-vector-arith-static-const-dynamic-init.md) — bot-filed 11-05 from the #14238 chain (its `issue_opened` was not dispatched). **11-06 18:26Z jkwak-work asked @nv-slang-bot to triage and self-assigned**: triage-only chain on `gh-issue-shader-slang/slang-14330`, no fixer chain until they say so.
- [slang#14321 — `-g` E99997 for a struct `static const` passing a uniform to `[ForceInline]`](14321-g-e99997-struct-static-uniform-forceinline.md) —
  bot-filed 11-04, split from #14267 (commit 2); `issue_opened` belongs to the #14238 chain, no dispatch. **TERMINAL 11-17 21:22Z: PR #14325 merged by jkwak-work** (merge `9c105e5c`); issue auto-closed. Residual (extend E31226 to struct `static const` members) closed UNANSWERED, fixer i9d99t owns the follow-up; detail in the record.
- [slang#14278 — WGSL `static const` from a spec constant hangs slangc](14278-wgsl-static-const-spec-constant-hang.md) —
  bot-filed 11-03 23:26Z, #14267 side find. **Its `issue_opened` belongs to the #14238 chain, so do not dispatch it.** Re-triaged 23:54Z: **P1 regression since v2026.7**; fixer chain on `gh-issue-shader-slang/slang-14278`; 11-04 01:10Z draft PR **#14285**; 03:2xZ review complete, ONE ready-flip ask sent (no re-ask).
- [slang#14279 — SPIR-V `OpConstantComposite` with spec-constant operands](14279-spirv-constantcomposite-spec-constant-operands.md) —
  bot-filed 11-03 23:26Z, #14267 side find. **Its `issue_opened` belongs to the #14238 chain, so do not dispatch it.** 11-04 03:2xZ: fixer chain started; 03:33Z re-triaged as a **regression since v2026.7** (ready-flip = direct ask); 04:28Z draft PR **#14293**; 05:2xZ review complete, ONE ready-flip ask sent (no re-ask).
- [slang#14280 — `-g` + `[noinline]` scalar `static const` dynamic init](14280-g-noinline-scalar-static-const-dynamic-init.md) —
  bot-filed 11-03 23:26Z, #14267 side find. **Its `issue_opened` belongs to the #14238 chain, so do not dispatch it.** Held filed-only (P3).
- [slang#14321 — `-g` ICE E99997 from debug insts cloned into module scope](14321-g-debug-clone-module-scope-uniform-ice.md) —
  bot-filed 11-04 20:23Z, split-out commit 2 of #14267, not a regression. **Its `issue_opened` belongs to the #14238 chain, so do not dispatch it.** The #14238 triager starts the fixer chain on `gh-issue-shader-slang/slang-14321`.
- [slang#14290 — E31226 false positive, spec constant in a `static const` array](14290-e31226-spec-constant-array-static-const-false-positive.md) —
  bot-filed 11-04 03:19Z, #14285 side find, regression since v2026.9. **Its `issue_opened` belongs to the #14278 chain, so do not dispatch it.** 11-04 04:2xZ handed to slang-fixer; 05:43Z draft PR **#14300**; 08:1xZ review complete, **held as a draft until #14293 merges** (then lanes + one direct ask).
- [slang#14378 — E31226 for a `static const` global initialized from a resource parameter](14378-e31226-static-const-resource-initializer.md) —
  **P1 regression** from #10925. **TERMINAL 11-13**: #14379 closed in favor of maintainer PR #14464 (merged 11-13, #14378 closed completed).
  Follow-up #14399 (own bot filing, no dispatch) was human-owned: jkwak-work assigned, child of umbrella #14478. **11-20 re-check: no longer reproduces on master fdc2bbb37 (both static-const select forms compile + validate, zero OpSelect); triager posted close-suggestion. CLOSED 12-16 03:51Z by maintainer jhelferty-nv ("fixed for a month") — chain fully complete, no bot action.**
- [slang#14291 — GLSL member `static const` array of spec-constant exprs](14291-glsl-member-static-const-array-spec-constant-init.md) —
  bot-filed 11-04 03:35Z, #14279 side find, not a regression. **Its `issue_opened` belongs to the #14279 chain, so do not dispatch it.** Held filed-only (P3).
- [slang#14301 — spec-constant attribute on `groupshared` silently dropped](14301-groupshared-spec-constant-attribute-dropped.md) —
  bot-filed 11-04, #14300 side find, not a regression. **Its `issue_opened` belongs to the #14290 chain, so do not dispatch it.** Held filed-only (P3).
- [slang#14133 — CUDA `[ForceInline]` `__init` global constant emitted at file scope](14133-cuda-static-const-forceinline-init-file-scope.md) —
  human-filed (albertrodriguezclo) 11-01, P2 on all targets. Reporter PR #14150 has 2 regressions vs master (triager watches, t-700e05); fixer holds a local branch. Side find **#14217** belongs to this chain (no dispatch). Detail in the record.
- [slang#13108 — CUDA by-value struct copies an unread array](13108-cuda-byvalue-struct-copy.md) —
  **TERMINAL for the bot 10-14**: jkwak-work deprioritized it; minco3's draft #13583 is the maintainers' call. No further re-checks.

- [slang#13169 — bwd_diff runtime-bound loop hang](13169-bwd-diff-runtime-loop-hang.md) —
  **CLOSED 2026-10-09** by saipraveenb25 (fixed by #13234). slangpy#1167 **CLOSED 11-16** (maintainer "Fixed by slang#13234", cmt 6922171106) — issue side terminal, no action. Remaining tail: regression-test PR slangpy#1225 (draft) awaits its round-2 reviewer verdict. The bundled #13301 tail is now its own record (next row).
- [slang#13301 — header guard #13742 / slangpy#1204](13301-header-guard-slangpy-1204.md) — #13742 MERGED 10-22 (`653bfdeef`); slangpy#1206 waits on the operator's A/B/C and the slangpy pin bump (v2026.21 ships the fix). Silent re-check `rechase-slangpy-1204-pin-aaa4` (11-11 10:30Z).

- [slang#13555 — `-ignore-capabilities` + case-less `__target_switch` → silent UB](13555-ignore-capabilities-caseless-target-switch.md) —
  draft PR #13564 PARKED on maintainers (Q1 breaking?/Q2 cpp case; assignee jkwak-work) + ready-flip pending (weekly list). 11-17 re-sync #4: head **e20f5d1712**, noTargetCase=**915**, v42/43, MERGEABLE, CI 44062509192 waiting; suite 12353/12356 (fp8-cuda master-fails only). Residual: cmt 6095450396 rewrite deferred to Q1/Q2 answers. Detail in the record.
  - [Dated history](13555-history-rechases.md)

- [slang#13556 — CUDA/PTX `SampleGrad` via `tex*Grad`](13556-cuda-samplegrad.md) —
  **MERGED 2026-10-15** (#13559, combined-sampler only; separate-sampler stays E36107 per jkwak-work). Possible unfiled follow-up: separate-sampler `Sample`/`SampleLevel` on CUDA.
- [slang#13544 — C++14 `'` digit separators](13544-digit-separators.md) —
  CLOSED 10-13 (completed). #13547 (float `_`) CLOSED UNMERGED 12-09 by skiminki-nv — float-`_` scope declined; branch retained locally, do not re-file. #13546 (`#if`, `Fixes #13545`) still live, parked on review/falcor-ci.
  - [#13544 triage, drafts, maintainer rounds and close (history)](13544-history-triage-to-close.md)

- [slangpy#1214: SlangPy Tests red on every Slang PR since slangpy#1199](slangpy-1214-cuda-cap-ci-latest-slang.md) —
  **an outage of a required check that blocks all Slang merges.** The one-line fix is in slangpy `ci-latest-slang.yml` and belongs to the maintainers. Escalated to the operator 10-08.

- [slangpy#1280: sanitizers.yml nightly missing the CUDA cap](slangpy-1280-sanitizers-cuda-cap.md) — same
  failure class as #1214 in the last uncapped GPU workflow; 10 straight red nightlies 11-07→11-16; 2-line fix committed
  (fix/issue-1214 @ 00399515) but unpushable (nv-slang-bot App lacks `workflows` permission); git-apply-ready patch filed as
  slangpy#1280. PARKED on operator: (a) grant permission (b) hand-apply. Re-checks 11-17 01:30Z (fixer push-retry) and 11-18 19:30Z (Main one-shot).

- [slang#13536 — add `RTexture*`, warn on `readonly`/`writeonly` on `RWTexture*`](13536-rtexture-deprecate-readonly-rwtexture.md) —
  maintainer feature (step 1 of 2), P2. Fixer HELD on the author's HLSL choice (reject vs lower with loss); still silent at the latest re-chase; next `rechase-13536-hlsl-choic-eeda` 11-15.

- [nanoclaw PR: expired falcor gate → `gate_expired`](ci-babysitter-gate-expired-pr.md) — **PARKED 10-19, no PR.** The babysitter's two sweep-gate fixes are durable patches in `data/patches/`, never pushed; the operator never answered (asked 10-16, 10-17). Resume only on an operator "open it".
- [Yield-retry bot starved by `waiting` runs](ci-retry-yielded-bot-starved-by-waiting-runs.md) — `retry-yielded-bot-ci.py` counts approval-parked `waiting` runs as active, so it never retries yielded bot CI. Maintainer decision; raised with the operator 10-12, still live 10-21 (#13201 gate expiry).
- [Falcor bridge rerun policy](falcor-bridge-rerun-policy.md) — gate 0d split: bridge `relay error` gets one `--job` rerun; pipeline `failed` gets none (two in a row = PR-owned, #13697). The #13880 one-off was for #13725-window reds. A rerun needs the live `slang-tests-*` artifact, or else a rerun of the falcor build job.
- [Actions queue stall 10-17](actions-queue-stall-2026-10-17.md) — **recurring Saturday ~08:00Z** stall; likely the weekly `cmake-options.yml` matrix (inference). A fix needs a maintainer.
- [Actions run history gap 10-01→10-07](actions-run-history-gap-2026-10-01-07.md) — oldest-first deletion of workflow runs from 10-01 20:05Z, resumed by 10-16; cause unknown, with the operator. PRs with heads in the window look like `no-ci`.

- [slang#13515 — LLVM prebuilt key change after #13139 (cold builds, 120-min cancels)](13515-windows-aarch64-llvm-prebuilt.md) —
  **TERMINAL 10-12**: #13526 merged, prebuilts live; 8 human fork PRs need a master merge from their authors.

- [slang#9078 — GLSL→Metal global varying layout-key crash](9078-glsl-metal-global-layout-key.md) —
  draft PR #13467 (Partial), reviewer REQUEST_CHANGES (CPU/CUDA globals mis-offset). Held on jhelferty-nv's a/b/c (reviewer: a). Next re-chase `rechase-9078-jhelferty-602a` (10-15).

- [slang#13220 — CUDA interface dispatch unreachable default, draft PR #13228](13220-cuda-dispatch-unreachable-default.md) —
  held draft `842ea5d5c1`, no CI signal yet (Falcor gate expired). Waiting on kaizhangNV's undefined/trap/return answer (silent since 10-05) and the operator's a/b/c.
  Webhook-driven, plus passive one-shot `passive-13228-d25-43d6` (2026-10-30).

- [slang#13259 + #12934 — typeflow refined-info re-wrap ICE, PR #12935](13259-typeflow-refined-info-rewrap.md) —
  **MERGED 2026-10-05** (`e6be8dcdd7`). The producer fix in `makeInfoForConcreteType` replaced a disproven consumer `none()` fix. Holds the overclaim timeline and lessons.

- [slang#13436 — DownstreamArgs lost across option levels (linkWithOptions / addTarget)](13436-downstream-args-cross-level.md) —
  **CLOSED 10-12**: PR #13450 merged by kaizhangNV (e4d92bf0bb), issue auto-closed. Side finding held, unfiled (explicit operator A only).

- [slang#12620 — CUDA `__noinline__` emission / `[noinline]` tests, draft PR #15330](12620-cuda-noinline-emission.md) —
  Policy PR #12626 closed by jkwak-work 12-19 ("downstream compilers decide inlining"). Test-only draft #15330 (head 9a25334b8, peer+codex approved, CI 50450937136) awaiting maintainer ready-flip + answers to 2 gap questions (comment 7860692844). Never reopen the optimization-policy approach.

- [slang#12627 — CUDA masked RWTexture store, draft PR #13363](12627-cuda-masked-rwtexture-store.md) —
  jkwak-work chose the ERROR route 11-17. #13363 (warning+RMW) superseded but open @ `02ac46bc3`, CI verdict pending; his target-set answer (PR R10 thread) gates the new error-route PR. Approver-pause queue holds the ready_for_review. Follow-ups #13361/#13362/#13364/#13365 human-owned. History: [12627 _history](12627-cuda-masked-rwtexture-store_history.md).

- [slang#13554 — CUDA layered `_convert` surface write is an empty stub](13554-cuda-layered-convert-write-stub.md) —
  **TERMINAL 2026-10-15**: PR #13563 was merged by jkwak-work (`788be3144e`), and the issue closed COMPLETED. GPU CI proved `sust.p.a{1d,2d}` on hardware.
  The stale #13363 rule is followed up by the #12627 chain.

- [slang#13428 — local multi-declarator `j < 2` → E30015 (parser declarator registration)](13428-local-multi-declarator-generic-lookahead.md) —
  #13428 TERMINAL (PR #13432 merged 10-07). Sibling #13430's draft PR #13434 PARKED 11-04, no timer (reopen on "un-draft 13434" / "unpark 13434" or a human comment/review). Side findings #13433/#13435 have their own gates.
  - [Decision trail 10-04 → 10-08](13428-13430-decision-trail.md)

- [slang#13488: `try` on a non-throwing ctor/subscript not diagnosed](13488-try-non-throwing-ctor-subscript.md) -
  **TERMINAL 2026-10-09.** PR #13503 merged 16:29Z (`08d419cbf2`) and #13488 auto-closed. Follow-up #13508 has its own record (below).
- [slang#13508: `[Differentiable]` + `throws` → E38105 ×3 / E99997](13508-differentiable-throws-e38105.md) -
  parked on saipraveenb25 (2 scope questions + a PR go-ahead on the E38038 proposal); silent through 3 re-chases, operator told 10-26, no task. #11709 also takes E38038.
- [slang#13489: accessor errors + throwing call nested in `try`](13489-accessor-errors-nested-try.md) -
  **TERMINAL 2026-10-16.** #13502 merged 10-09, and #13514 merged 10-16 10:04Z after its in-place try-coverage fix cleared the Windows-Debug stack overflow; the issue auto-closed.
- [slang#13491: one `try` covers every throwing call in its operand](13491-try-covers-nested-calls.md) -
  design-gated feature, **PARKED** on maintainers (coverage model + nested-`try` policy). Re-chase `rechase-13491-try-covera-6544` (11-04).
- [slang#13490: `try` in a lambda checked against the enclosing function](13490-lambda-try-error-context.md) -
  triaged P2 bug. **HOLD**: no fixer until skiminki-nv asks for a PR. No timer; resumes only on a human comment or an operator GO/DROP.

- [slang#13495: HLSL `class` as a value type (`HLSLClassDecl : StructDecl`)](13495-hlsl-class-value-type.md) -
  **TERMINAL 10-08**: fixed by tangent-vector's own PR #13497. Sibling #13496 has its own Main session.

- [slang#13509: enclosing `==` constraint not applied to a substituted nested assoc type](13509-generic-member-equality-nested-assoc.md) -
  fixer HELD until assignee kaizhangNV asks (fix A prototyped, reverted). No timers or asks; only a webhook or an operator GO/DROP resumes it.

- [slang#13463 — Zed: slangd null config reply disables workspace include search](13463-zed-slangd-null-config.md) —
  **MERGED 2026-10-12** (PR #13475, `fac7213eba`; the assignee jkiviluoto-nv adopted the bot PR, verified it in real Zed, and merged it). Terminal record + lessons.

- [slang#13424 — loops with a constant trip count are not folded at -O3](13424-loop-constant-folding.md) —
  P3, assigned jkwak-work. Option A ask budget exhausted → HOLD; B/C/D need maintainer design; SPIRV-Tools#6930 merged upstream, not yet in the submodule. Webhook-driven only.

- [slang#13704 — WGSL forced scalar layout on entry-point uniforms](13704-wgsl-forced-scalar-entry-point-uniforms.md) —
  **TERMINAL** — reporter PR #13706 (option A, ignore the flag on WGSL) MERGED 10-23 00:10Z (340047a3ce); issue closed. Operator: file the 2 adjacent layout bugs?
- [slang#13391 + #8323 — WGSL-via-Tint std140 layout, draft PR #13402](13391-wgsl-tint-std140.md) —
  **PARKED 11-09, no timer** (re-ask cap; 11 operator asks unanswered). Our gates have passed (review r2 APPROVE_WITH_NITS); only un-drafting (B) gets around the bot-dispatch throttle. Webhook-only: resumes on a B / "unpark 13402" reply, a human comment, a new head or run, #13478 landing, or #13935 merging.
  - [Dated re-chase log](13391-wgsl-tint-std140-rechase-log.md)

- [slang#13298 — GCP-T4 runner dies mid-test in release-gpu-dx (pagefile)](13298-gcp-t4-runner-loss-pagefile.md) —
  CLOSED 10-22 by maintainer; 32 GiB pagefile fix held (0 recurrences post-rollout). Terminal record.
- [slang#13423 — Metal ConstantBuffer ignores ScalarDataLayout](13423-metal-cb-scalar-layout.md) —
  draft PR #13425 (r2 AWN) parked on a maintainer review / un-draft; #13386 lands first. Its stable id keeps colliding with master (collision 7, 11-11: merging 914 / min 41 / max 42, verify 13:00Z).
  - [re-chase log](13423-metal-cb-scalar-layout-rechase-log.md) · [sealed 10-04 → 11-02](13423-metal-cb-scalar-layout-rechase-log-2026-10.md)

- [slang#13419 — Conditional resource loses bindings/reflection when its condition uses an extern enum](13419-extern-enum-conditional-binding.md) —
  NO-GO for the bot (the reporter is the assignee). Assignee PR #13487 is open: 1 Falcor CI failure, 5 tangent-vector inline comments unanswered. Re-chase `rechase-13419-pr13487-5716` (10-28).

- [slang#13420 — false-positive E41035 for store/read under the same condition (must-init walk is path-insensitive)](13420-uninit-correlated-conditions.md) —
  triaged + reproduced regression (#11293). jhelferty-nv assigned it to the reporter, so NO-GO and the fixer is stood down; on 10-09 the assignee opened PR #13543 (Fixes #13420), which has been open, conflicting with master and idle since 10-16 (as of 11-11); next re-chase `rechase-13420-pr13543-6e20` (2026-11-18).

- [slang#13409 — Metal groupshared forwarded across barriers; sibling #13412 (all-target pointer roots)](13409-metal-groupshared-barrier-forwarding.md) —
  drafts #13421 + #13431 passed internal review; CI never ran. In the parked-chain register since 10-29; no timer.
  - [#13409/#13412 decisions, review rounds and re-chase log](13409-history-decisions-and-rechases.md)

- [slang PR #12136 — lazy autodiff builtins, fork PR approver loop](12136-lazy-autodiff-approver-loop.md) —
  **PARKED, no timer (11-10)** after 9 unanswered operator asks (approver paused + session cost-escalated). Reopens on "continue 12136" or an approver unpause; no re-chase scheduled.

- [slang#13311 / PR #13312 — nightly stale agentic tests, now 3 docs leftovers](13311-nightly-agentic-stale-tests-docs-leftovers.md) —
  superseded by maintainer #13317, then rescoped by a master merge after jkwak-work's approval was dismissed. It is non-draft and mergeable. The operator's (a)/(b)/(c) decision went unanswered for 3 rounds, so on 10-02 it was HANDED OFF to maintainer review. No re-chase is scheduled.

- [slang#13385 — HLSL `Append` of a non-default-layout matrix struct segfaults](13385-hlsl-append-matrix-layout-segfault.md) —
  draft PR #13386 (AWN) has no CI; un-draft is the operator's call. Bare-matrix gap #13388 belongs to jkwak-work, unrouted. **Parked with no timer since 11-02** after the 10th unanswered ask; "un-draft 13386" unparks it.

- [slang#13350 — glsl-module matrix `operator*`/`*=` gated off wgsl+metal (E36107)](13350-glsl-matrix-mul-wgsl-metal-gate.md) —
  ✅ TERMINAL 11-04: PR #13356 merged by jkwak-work (f0660607f1), issue closed COMPLETED. Follow-ups #13355 + #13359 HOLD on jkwak-work.
  Re-chase `rechase-13355-13359-r9-59a2` (2026-11-14, #13355 + #13359 only; r8 11-07 no change); dated entries in [re-chase log](13350-glsl-matrix-mul-rechase-log.md).
- [slang#13041 — verify-documented-compiler-version.sh exit 4 (windows-aarch64); bot fix #13042 incomplete](13041-verify-compiler-version-exit4.md) —
  three post-fix hits (two in merge_group, 09-28/29, plus #11709 on 09-30). Diagnostic draft #13352 is waiting on the operator ready-flip and on jvepsalainen-nv choosing exit semantics; re-chase `rechase-13352-exit-seman-440c` (10-03).

- [slang PR #11709 — groupshared parameters by reference](11709-groupshared-param-by-reference.md) —
  **TERMINAL — MERGED 11-11 (`6862c98ecc`)** by jhelferty-nv after her own rework; the bot stands down (incl. her #14094; bot-filed #14105 needs no dispatch). #13406 rounds: [11709-13406-ref-split-review-rounds.md](11709-13406-ref-split-review-rounds.md).

- [slang#13348 — inherited field through a property/subscript BoundStorage → E99997 ICE](13348-inherited-field-boundstorage-ice.md) —
  triaged + reproduced; three BoundMember consumers accept VarDecl only and reject InheritanceDecl. The author
  self-assigned it, so NO-GO and no fixer; silent at the 10-07, 10-14, 10-21, 10-28, 11-04 and 11-11 re-chases; next `rechase-13348-assignee-9551` (2026-11-18).

- [slang#13346 — note-suppression tracking issue for maintainer PR #13325](13346-note-suppression-tracking.md) —
  TERMINAL. #13325 merged 2026-09-30 and the maintainer closed #13346 by hand on 2026-10-01; the re-chase is done.

- [slang#13337 — stray `;` in an interface → E38100 empty-named member](13337-interface-emptydecl-requirement.md) —
  **CLOSED 2026-10-02.** The author's PR #13367 merged, implementing the triaged Approach A (skip `EmptyDecl` in
  the `checkInterfaceConformance` requirement loop). Terminal; no fixer was ever dispatched.

- [slang#13336 — `property override` ICE (decl modifier in a type slot)](13336-override-after-property-ice.md) —
  **CLOSED 2026-10-02.** The author's PR #13366 merged, implementing the triaged Approach A (catch-all → E31201
  `ModifierNotAllowed`). Terminal; no fixer was ever dispatched.

- [slang#13332 — second-order crash on a no_diff value; is higher-order supported?](13332-second-order-nodiff-scope.md) —
  fixer `sess-1789716207340-dwbdoz`. jkwak-work says second-order is unsupported, contradicting the user guide; likely decides #13320–#13327. Waiting on the operator's ping-or-hold call.

- [slang#13319 — conflicting link-time exports, order-dependent pick](13319-conflicting-link-time-exports.md) —
  draft PR #13471 (E45002 warning, `pr: non-breaking`) open 2026-10-07; held on kaizhangNV's
  error-vs-warning call + draft-gated CI. Re-chase `rechase-13471-severity-fbf6` (2026-10-14).

- [slang#13330 — array-of-struct shader IO crashes SPIR-V/GLSL](13330-array-of-struct-shader-io.md) —
  triaged; two legalize-pass defects. Main stood down 10-28: external user binaryfire is working on a
  layout-preserving fix. Fixer HELD; PARKED indefinitely 11-03 with no re-checks (webhooks only).

- [slang-rhi#787 — CUDA↔Vulkan shared-texture missing sync](rhi-787-cuda-vulkan-shared-sync.md) —
  PR #881 (`handOffShared`/`takeOverShared`, non-draft, GPU-CI-green @`ec514f4`) parked on jhelferty's R4/R5 answer + skallweitNV's review. Re-chase `rhi-881-review-rechase-4658` 11-04.
  - [PR #881 review-round history (condensed)](rhi-787-review-history.md)
- [slang-rhi#985 — Metal: honour `existingDeviceHandles` (MTLDevice, MTLCommandQueue)](rhi-985-metal-existing-device-handles.md) —
  triaged 11-24 (feature-request, P2, all premises confirmed). PARKED on direction: skallweitNV confirms
  slot layout + own/borrow treatment, or operator authorizes a fix chain (RetainPtr never TransferPtr crux).
  Re-check `recheck-rhi-985-36bc` fired 12-01: no maintainer activity, park stands; no further re-check — supervisor tick is the backstop.
- [slang#13549 — bump pinned LLVM to drop the ARM COFF patch](13549-llvm-pin-coff-patch.md) — OPEN; llvm/llvm-project#229712 merged 10-26 but is in no LLVM release yet (not 23.1.5, 11-06); maintainer-owned (jkwak-work); one-shot re-chase `rechase-slang-13549-r2-8b4e` 11-20 09:00Z
- [slang#13565 — SemanticChecking compile-time step since 10-07](13565-semcheck-compile-perf-step.md) — OPEN, maintainer-owned (jvepsalainen-nv), silent; re-measure from absolute daily medians. Re-chase `rechase-13565-r5-a966`.

- [slang#13793 — member typealias caps don't reach enclosing struct](13793-member-typealias-capability-propagation.md) —
  TERMINAL: superseded by kaizhangNV's PR #13798; design question held with tangent-vector/skiminki-nv. Lesson: check the timeline for a reporter PR before dispatching a fixer.
- [slang#13387 — whole-helper specialization per conformance](13387-helper-per-conformance.md) —
  fork PR by jvepsalainen-nv; 10-24 saipraveenb25 asked the bot for an extension-based rework. The fixer's proposal is on slang-coworkers fix/issue-13387 (8c5bb99, 11 commits). Parked on Q1–Q5 to saipraveenb25; re-check task slang-13387-maintainer-r-c5d6 runs 10-27.
- [slang#14038 — `a -= b` not synthesized from user `operator-`](14038-compound-assignment-from-binary-operator.md) — **CLOSED by skiminki-nv 12-17: feature not planned as-requested; remaining opens → maintainer-filed #15267 (own live chain). TERMINAL, no dispatch owed.** History: option-A PR #14246 MERGED 11-06 (squash 442487688; d959f7318 qualifier did not land); rechecks stopped 11-23.
- [slang#14033 — `-target cuh` host header](14033-target-cuh-host-header.md) — draft PR #14197 (A) ready-flip on weekly list; reporter asked for a maintainer decision on B/C 11-06; operator opt-in ping offered (dashboard 51); one-shot chase-14033-bc-maintaine-2e3c 11-13
- [slang#14200 — body-less `__extern_cpp` entry point ICE](14200-bodyless-extern-cpp-entry.md) — draft PR #14202 Fix Report 11-03 (head 32859719b), parked on operator ready flip; G2 = #14213 (filed-only)
- [slangpy#1250 — pyright/nodeenv breaks ci-latest-slang](slangpy-1250-pyright-nodeenv-alpha-index.md) — bot-filed 10-30; "SlangPy Tests" red on every Slang PR since 10-29 22:13Z (infra, not PR); **CLOSED 10-30 13:49Z** by maintainer PR slangpy#1253 (`pyright[nodejs]`); bot #1251 closed unmerged; Slang-side reruns left to babysitter
- [slang#11550 — synthesized-init debug info, merged fix disputed](11550-synthesized-init-debug-info-dispute.md) — bot PR #11555 merged 06-26, later disputed; triager filed FlagArtificial tracker **#14107** 10-30; terminal for the bot. #14107 assigned to kaizhangNV; pdeayton-nv PR **#14344** (reverses #11555, breaking) was queued for the paused approver (retired 12-16; queue archived, nothing re-dispatches).
- [slang#14100 — float3→float user implicit conversion builds `vector<vector<float,3>,4>`](14100-implicit-conversion-nested-vector.md) — human-filed 10-30, regression since #6408; **CLOSED 11-05** — PR #14110 merged as 7cda6d343 by tangent-vector; follow-ups #14109/#14116/#14117 (owned here, no dispatch)
- [slang#14099 — HLSL sibling `for (int i…)` loops conflict](slang-14099-hlsl-sibling-for-loop-redecl.md) —
  🔚 **Terminal for the bot:** PR #14115 closed unmerged 11-05; maintainer PR #14360 (tangent-vector) supersedes it. No timer.
- [slang#14118 — unbraced if/else/while/do body local visible before its declaration](slang-14118-unbraced-body-local-visible-early.md) —
  bot-filed follow-up of #14099, **owned by that chain** (no dispatch on its issue_opened). ✅ **TERMINAL 12-09:** maintainer PR #14923 (parser-side braced scoping) MERGED by skiminki-nv 14:36Z; Fixes #12266/#14118, Supersedes #12269/#14119; issue CLOSED. Draft #14119 was closed unmerged 12-08; status comment PATCHed Terminal 17:08Z. No timer.
- [slang#14120 — locals visible before declaration in `__target_switch` case / unbraced `catch` / unbraced `$for` body](slang-14120-target-switch-catch-for-local-visible-early.md) —
  bot-filed follow-up #2 of #14099, **owned by that chain** (no dispatch). P3; maintainer-held by jkwak-work since 11-02. #14119 closed unmerged 12-08; successor #14923 does not list Fixes #14120, so no automatic close or bot dispatch. Webhooks only.
- [slang-rhi#961 — Metal/CUDA dispatch-time thread-group size + `dispatchThreads`](slang-rhi-961-dispatch-time-threadgroup-size.md) — feature/P2, HELD: maintainer-owned (jkwak-work, Q4 2026), no bot post, no timer. Owns bot #14143 (no dispatch).
- [slang-rhi#962 — Metal timestamp queries not implemented](slang-rhi-962-metal-timestamp-queries.md) — human feature request 11-01; feature/medium/P2. **Reporter draft PR #963** implements it; skallweitNV wants a Metal 4-only design. **Maintainer-owned since 11-02** (jkwak-work, Q4 2026): held, no bot post, no fixer, no timer (t-497cc3 cancelled 11-05).
- [slang-rhi#964 — Metal compute pass costs 16-30 us (per-encoder queue-fence wait/update)](slang-rhi-964-metal-compute-pass-fence-cost.md) — human perf report 11-01; P2, after reporter PR #963. **Maintainer-owned since 11-02** (jkwak-work, Q4 2026): held, no bot post; draft posts only on a mention or operator go.
- [slang-rhi#943 — `[SpecializationConstant]` reads 0 instead of its default on D3D11/D3D12/CUDA/CPU](rhi-943-specialization-constant-default.md) — confirmed bug, parked on a maintainer direction pick (assignee jkwak-work since 10-26; #942 merged 10-29 with tests limited to Vulkan/Metal/WGPU). No fixer dispatch; triager one-shot t-57a078 11-15 13:00Z (11-08 re-check: unchanged)
- [slang#14135 — CUDA `__launch_bounds__` / `__maxnreg__` attribute](slang-14135-cuda-launch-bounds-maxnreg.md) — human feature request 11-01, triaged medium/P2. **CLOSED on our side 11-05:** owned by the reporter's PR #14149 (`Fixes #14135`). No bot comment on the human PR. The spin-off (master surplus-attribute-arg assert) was filed as [#14349](slang-14349-surplus-attribute-args-unchecked.md). (The 11-01 R6 hold was the retired rule.)
- [slang#14137 — unknown `-entry` name prints an empty E30015 before E38000](14137-entry-unknown-name-empty-e30015.md) — human bug 11-01, Bug/low/P3. **Deferred 11-02 to reporter PR #14147**; D2/B1 split to #14193. R6 one-shot ran 11-05 14:36Z (no post/fixer); #14147 open, awaiting human review; the supervisor register walks it. A close-unmerged comes back to Main.
- [slang#14138 — CUDA no-alias (`__restrict__`) pointer spelling](14138-cuda-restrict-pointer.md) —
  human feature request 11-01, P2. HELD (rung 4): jkwak-work self-assigned, Q4; the reporter will implement, so no bot fixer. Re-check `r6-release-14138-c527` 11-12 14:00Z. Owns bot #14139 (maintainer-held, Q1 2027).
- [slang#14141 — Metal read-only pointers always `T device*` (want `constant`)](14141-metal-readonly-pointer-constant-address-space.md) — human feature request 11-01; feature/P2, rec B (opt-in `AddressSpace.Constant`), reporter offered the PR. HELD (rung 4): jkwak-work self-assigned, Q4 milestone; no bot post or fixer. Owns bot #14142 (no dispatch).
- [slang#14144 — CUDA `ImmutablePtr` pointer-typed loads skip `__ldg`](14144-cuda-immutable-ptr-pointer-ldg.md) — human perf report 11-01; enhancement/low/P3, rec A. HELD: jkwak-work self-assigned #14144/#14145/#14146 on 11-02 (Q4 milestone), so no bot post. The R6 timer was cancelled 11-05. Owns bot #14145, #14146 (no dispatch).
- [slang#14159 — Metal BFloat16/FP8 emit undeclared `*Type` names](14159-metal-bfloat16-fp8-undeclared-types.md) — human bug (albertrodriguezclo) 11-02. Triaged Bug/medium/P2 (`cuda_sm_*` [require] aliases are cross-target). Triage comment 6648117016 posted 11-05 02:34Z. PARKED on maintainer (jkwak-work): BFloat16-on-Metal + HLSL SM 6.10 FP8 coop-mat; reporter owns the PR, no bot fixer.
- [slang#14158 — Metal `half` NaN/Inf literal emitted as float `(1.0 / 0.0)`](14158-metal-half-nonfinite-literal.md) — human bug (albertrodriguezclo) 11-02; triaged Bug/medium/P2. **Reporter PR #14165** (approach A, non-draft, fork CI awaiting maintainer approval); no bot fixer. Triager re-check t-fce8b1 11-13. Owns bot HLSL twin #14161 (filed-only, no dispatch).
- [slang#14212 — `-incomplete-library -target spirv` segfault on `extern` call inside a loop](14212-spirv-incomplete-library-extern-call-in-loop-crash.md) — human bug, P2; root cause in SPIRV-Tools. Draft PR #14220 awaits human review + ready flip; SPIRV-Tools filing awaits operator. Owns #14223–#14226 (state in record); #14224 moved 12-19 to its own record.
- [slang#14224 — slangc exits 0 with no output or diagnostic when its internal spirv-link fails](14224-spirv-link-failure-silent-exit.md) — side find S2 of the [#14212 chain](14212-spirv-incomplete-library-extern-call-in-loop-crash.md), filed-only 11-03. 12-19 jkwak-work added `bot-fix` → fixer chain: **PR #15329** (E00118 `downstream-linking-failed` with the linker's message at the link arm; maintainer's in-place rework applied after REQUEST_CHANGES), R1–R3 bot-side APPROVE. **PARKED awaiting_human** (jkwak-work re-review + ABI-pairing adjudication, issuecomment-7862033906); registered in supervisor-state.json.
- [slang#14215 — proposal: `-validate-with-downstream-compiler` for SIMPLE text-target tests](14215-validate-with-downstream-compiler.md) — maintainer (jkwak-work) self-filed + self-assigned 11-03 00:32Z. HELD: no dispatch, no bot post; resume on an @nv-slang-bot mention or operator ask. **11-17 03:1xZ: backlog-released to slang-triager (assignee-only hold struck; bot's 11-04 standing-down comment superseded); triager session vftxuh.**
- [slang#14258 — tests: `CHECK-NOT: error NNNNN` lines never match](14258-check-not-old-error-format.md) — maintainer (jkwak-work) self-filed + self-assigned 11-03 21:34Z; held until the author's 11-08 @-mention asking for triage → dispatched to slang-triager (is it already fixed by #14269?).
- [slang#14265 — tests: remove dead `*.expected` files (filecheck=/diag=/disabled)](14265-dead-expected-files.md) — maintainer (jkwak-work) self-filed + self-assigned 11-03 22:00Z. HELD: no dispatch, no bot post; resume on an @nv-slang-bot mention or operator ask.
- [slang#14266 — slang-test: `diag=` tests ignore the slangc exit code](14266-diag-tests-exit-code.md) — maintainer (jkwak-work) self-filed + self-assigned 11-03 22:03Z. HELD: no dispatch, no bot post; resume on an @nv-slang-bot mention or operator ask.
- [slang#14292 — slang-test: exit-code check in all test types, not only SIMPLE](14292-slang-test-exit-code-all-test-types.md) — backlog-released to slang-triager 11-17 (assignee-only hold struck; sess umyw55); resume on an @nv-slang-bot mention or operator ask. Detail in the record.
- [slang#14430 — capability check misses `[require]` of a static member called through a generic type](14430-capability-check-static-member-generic.md) — **TERMINAL 11-20: PR #14540 squash-merged by jkwak-work**, issue auto-closed; nothing owed. Detail in the record.
- [slang#14431 — `-separate-debug-info` on a non-SPIR-V target should be an error](14431-separate-debug-info-non-spirv-error.md) — maintainer (jkwak-work) self-filed 11-10 02:04Z, CLOSED not_planned 02:08Z: the E00018 warning is by design (#7777 review). TERMINAL; bot never dispatched or posted.
- [slang#14432 — `slangc -E` exits 0 after a preprocessor error](14432-slangc-E-exit-code-on-preprocessor-error.md) — maintainer (jkwak-work) self-filed 11-10 and asked the bot for a PR. **MERGED 11-11 00:36Z** as PR #14438 (9efe5f8ad); issue closed; terminal. Side finds #14439/#14440 filed-only.
- [slang#14439 — `-E -pass-through` writes no output and exits 0](14439-slangc-E-pass-through-exit-code.md) — bot-filed 11-10 by the #14432 triager. 11-11 maintainer decision (option pair = error; pass-through to be removed). 11-18 jkwak-work's triage ask answered by slang-triager (sess-euq4ks): re-verified at HEAD, reply posted (c6987998364); PARKED awaiting jkwak-work's fix go/no-go — arrives as webhook, no timer.
- [slang#14440 — `-pass-through glslang -target spirv` gives E99997 "no matching IR symbol"](14440-pass-through-glslang-spirv-e99997.md) — bot-filed 11-10 by the #14432 triager; owned by the #14432 chain, FILED-ONLY (its issue_opened needs NO dispatch). **11-11:** jhelferty-nv asked for an umbrella task (remove pass-through mode, children = pass-through bugs). Relayed to triager `l0dcol`; the umbrella's issue_opened needs no dispatch.
- [slang#14459 — umbrella: remove pass-through mode](14459-remove-pass-through-mode-umbrella.md) — bot-filed 11-11 by triager `l0dcol` on jhelferty-nv's ask; sub-issues #14439/#14440; issue_opened not dispatched; no fixer chain until asked.
- [slang#14249 — GLSL subgroup functions lack HLSL/CUDA impls (shader-subgroup tests disabled)](14249-glsl-subgroup-hlsl-cuda-gap.md) — human bug (jkwak-work, self-filed + self-assigned) 11-03 18:45Z. TRIAGED bug/medium/P2 (cmt 6613400566). PARKED on assignee (11-04: `regression` + Q4 2026 milestone), fixer NO-GO; 11-10 re-check found no activity, no timer.
- [slang#14250 — wrong `subgroupBallotBitExtract` / vector `WavePrefixBitXor` on CUDA; `subgroupInverseBallot` invalid HLSL](14250-subgroup-ballot-bitextract-cuda-hlsl.md) — bot-filed 11-03 19:23Z, split-off of the #14249 triage (sibling #14251). FIXER dispatched 11-03 19:28Z (sess-1793734137589-ke79a8); DRAFT PR #14254 (peer-reviewed, Fix Report 22:07Z), ready-flip pending; side-find #14256.
- [slang#14251 — wave ops on bool: CUDA ElementTypeTrait gap; WaveActiveBit* on bool invalid SPIR-V/HLSL](14251-wave-ops-bool-cuda-spirv-hlsl.md) — bot-filed 11-03 19:23Z, split-off of the #14249 triage (sibling #14250). FIXER dispatched 11-03 19:29Z (sess-1793734151343-ptsuqv); DRAFT PR #14255 (peer-reviewed, Fix Report 23:55Z), ready-flip pending.
- [slang#14261 — WGSL: wave/quad ops on bool emit calls WGSL rejects](14261-wgsl-bool-subgroup-ops.md) — bot-filed 11-03, #14251 follow-up (a). FILED-ONLY: the fix is a maintainer policy choice.
- [slang#14262 — HLSL: WaveActiveBit* on signed ints rejected by DXC](14262-hlsl-waveactivebit-signed-int.md) — bot-filed 11-03, #14251 follow-up (c). FILED-ONLY until #14255 (same HLSL path) merges.
- [slang#14263 — CUDA WaveMatch returns 0 (uses __match_all_sync)](14263-cuda-wavematch-wrong-mask.md) — bot-filed 11-03, #14251 follow-up (d), GPU wrong results. FIXER dispatched 11-03; DRAFT PR #14273 (peer-reviewed, Fix Report 23:48Z), ready-flip pending.
- [slang#14264 — CUDA half WaveActiveAllEqual/WaveMatch fail NVRTC](14264-cuda-half-match-all-sync.md) — bot-filed 11-03, #14251 follow-up (e). FILED-ONLY; offer it to the #14263 fixer once its PR lands.
- [slang#14270 — matrix WaveMask*/WaveActiveAllEqual overloads unavailable on SPIR-V/GLSL](14270-wavemaskprefixbitand-matrix-spirv-glsl.md) — bot-filed 11-03 22:11Z (reviewer side-find on #14254), P3. FILED-ONLY (fixer load 8).
- [slang#14281 — WaveMatch GLSL lacks #extension GL_NV_shader_subgroup_partitioned](14281-wavematch-glsl-missing-extension.md) — bot-filed 11-04, regression since v2024.1.12, P3. Re-checked 12-15 at jkwak-work's ask: still reproducible (#14483 fixed direct-SPIR-V only); verdict posted, awaiting maintainer bot-fix decision.
- [slang#14256 — GLSL `local_size` lost (LocalSize 1) for a non-`[shader]` entry point after module load](14256-glsl-local-size-lost-non-shader-entry-point.md) — bot-filed 11-03, #14250 side-find. DRAFT PR #14275 (peer R2 approve-with-nits), ready-flip pending; side-find #14277.
- [slang#14257 — GLSL matrix `operator*` missing metal in `[require]` (dup of #13350)](14257-glsl-matrix-mul-metal-dup-13350.md) — maintainer (jkwak-work) self-filed + self-assigned 11-03 21:29Z. Partial dup of #13350 (draft #13356 widens all 7 gates; the METAL test line also needs #8557 std140). Triager pointer cmt 6616103112, 11-03 21:41Z. Idle on jkwak-work; no fixer, #13356 stays parked.
- [slang#14260 — GLSL texture functions do not all compile for HLSL (intrinsic-texture.slang)](14260-glsl-texture-funcs-hlsl-gap.md) — self-filed + self-assigned by jkwak-work 11-03; TRIAGED P2, idle on assignee, fixer NO-GO. Split-offs #14271/#14272 filed only (state in record).
- [slang#14259 — HLSL constant `double` `RWByteAddressBuffer.Store` emits untyped `.Store(`](14259-hlsl-byte-address-store-double-untyped.md) — human 11-03. **CLOSED fixed 11-11** (#14322 + #14416 merged). Remaining: draft #14276 → #14458 (all-backend BAB tests), #14456 (FXC rows + docs regen); chain-owned, no dispatch; rechecks 11-25 and 12-09 (final): no change; **PARKED on webhooks** (no timer), #14276 carried on the weekly undecided list.
  - [Dated history](14259-hlsl-byte-address-store-history.md)
- [slang#14277 — GLSL two undeclared `local_size_*_id` → E99997 ICE (slang-check-modifier.cpp:2317)](14277-glsl-local-size-id-undeclared-constant-id-ice.md) — bot-filed 11-03, #14256 side-find (owned by that chain; no dispatch). DRAFT PR #14284 (peer R2), ready-flip pending.
- [slang#14282 — HLSL ROV `RasterizerOrderedByteAddressBuffer.Load<T>` emitted as `.Load<T >`, DXC rejects](14282-hlsl-rov-bab-templated-load-dxc-reject.md) — bot-filed 11-04 00:39Z by slang-triager, side-find S1 of slang-reviewer's R1 on PR #14276 (#14259 chain). Bug + `reproduced`. HELD on maintainer: jkwak-work self-assigned 11-04 17:31Z + Q1 2027 milestone. 11-09 recheck: no dispatch, no further timer.
- [slang#14283 — CPU/CUDA `RWByteAddressBuffer.Store<bool>` writes 1 byte instead of 4](14283-cpu-cuda-bab-store-bool-one-byte.md) — bot-filed 11-04 00:39Z (side-find of PR #14276 R1). HELD on maintainer: jkwak-work self-assigned 11-04 17:29Z + `Office-Yong` + Q4 milestone. Scalar bool is 1 byte by design in CPU/CUDA layout rules. Operator triage ask 11-05 answered; no dispatch.
- [slang#14323 — HLSL SM 5.0 (FXC) `double` byte-address Load/Store emits uint64 / templated calls](14323-hlsl-sm5-double-byte-address-uint64.md) — bot-filed 11-04, side find S3 of #14322 review (#14259 chain). Bug + `reproduced`; issue_opened needs NO dispatch. HELD maintainer-driving (jkwak-work self-assigned 11-06): no fixer, no ping, no timer. Listed in #14458.
- [slang#14386 — `FloatToHalf` narrows every NaN to signaling NaN 0x7C01/0xFC01](14386-floattohalf-half-nan-signaling.md) — bot-filed 11-06 (side-find of the #14259 chain). **FIXED 11-17** (draft PR #14532 @ 7abc89e18, lanes green incl. vk L40S); PARKED on maintainer review; ready-flip weekly list; webhook-only. Detail in the record.
- [slang#14327 — generic `sizeof(T)` T=bool gives 4, concrete `sizeof(bool)` gives 1](14327-generic-sizeof-bool-4-vs-concrete-1.md) — bot-filed 11-04 22:28Z by slang-triager, side-find of the #14157 bool-size answer (with docs/comment drift). Bug + `reproduced`. issue_opened needs NO dispatch; FILED-ONLY pending a maintainer 1-vs-4 decision. Siblings #14328 (host-cpp ICE) / #14329 (llvm-host-ir) same batch, also no dispatch.
- [slang#14302 — slangc: dedicated exit code (-2) for internal compiler errors](14302-ice-dedicated-exit-code.md) — human (jkwak-work) 11-04 06:45Z, assigned to author by jhelferty-nv; author's own fix PR #14303 (non-draft) up 33 s later. NO DISPATCH: maintainer-driving.
- [slang#14286 — slang-test does not find the Metal compiler on Windows when it is on PATH](14286-metal-compiler-windows-path.md) — human bug (jkwak-work, self-filed + self-assigned) 11-04. Author's own fix PR #14287 open (non-draft). NO DISPATCH: maintainer-driving.
- slang#14288 / #14289 (GLSL `local_size_x_id` default lost in GLSL emit / one `layout(...)` keeps only the last size-or-id per axis) — bot-filed 11-04 ~02:45Z, the #14277 reviewer's side-finds. FILED-ONLY, owned by the [#14277 chain](14277-glsl-local-size-id-undeclared-constant-id-ice.md); their issue_opened webhooks need NO dispatch. **HELD: jkwak-work self-assigned both 11-04 17:34Z, milestone Q1 2027; no dispatch, no bot post.**
- [slang#14304 — SPIR-V matrix `[i][j]`/`._mij` reportedly reads row 0](14304-spirv-matrix-row-indexing-not-reproduced.md) — human (JackOfBlades232) 11-04 09:45Z → slang-triager. NOT reproduced on L40S (codegen correct, full shader bit-identical under both layouts); TERMINAL 11-04: reporter withdrew + self-closed (RenderDoc debugger replay suspected). Optional RenderDoc upstream filing = operator FYI, default not filed.
- [slangpy#1260 — PyTorch bridge rejects torch.bfloat16](slangpy-1260-torch-bfloat16-dtype.md) — human 11-04; draft PR #1261 (R2 APPROVE, CI green), READY-FLIP PENDING (weekly list). Side finds #1262, #1264 and the bf16 SPIR-V rounding thread are owned here: no dispatch.
- [slangpy#1262 — Vulkan half-input bwds crashes without atomic_half](slangpy-1262-vulkan-half-bwds-atomic-half-segfault.md) — bot-filed 11-05 02:22Z by slangpy-triager, side-find of the #1261 R1 review (#1260 chain). issue_opened needs NO dispatch; fixer via triager handoff 02:25Z → draft PR #1263 (in review).
- [slangpy#1265 — `.bwds()` with torch `diff_pair()` output: CUDA abort / Vulkan zero grads](slangpy-1265-bwds-diff-pair-result-wiring.md) — bot-filed 11-05 05:00Z by slangpy-triager, side-find of the #1262/#1263 chain. issue_opened needs NO dispatch; FILED-ONLY (undocumented form, 3 drafts already pending humans).
- [slangpy#1271 — scalar vs float3 tensor perf gap; from_numpy vector dtype](slangpy-1271-scalar-vs-vector-tensor-perf.md) — human 11-11; triaged Q/P2 (default numthreads(32); `call_group_shape` workaround). Draft PR #1272 @f45ab617 (from_numpy stride check + docs, Refs) reviewed, PARKED on human review; ready-flip weekly list. Group size parked for maintainers (re-check 11-14). Side find #1273 filed-only.
- [slangpy#1273 — Vulkan bool Tensor copy_from_numpy/to_numpy mis-convert (4-byte vs 1-byte bool)](slangpy-1271-scalar-vs-vector-tensor-perf.md) — bot-filed 11-11 13:59Z by slangpy-triager, side find of the #1271/#1272 chain. issue_opened needs NO dispatch; FILED-ONLY. **Held 11-11 18:44Z:** jhelferty-nv assigned kaizhangNV + ccummingsNV and asked ccummingsNV (not the bot) whether it should work. No dispatch.
- [slang#14334 — SPIR-V hull/domain patch locations disagree (v2026.21 regression)](14334-hull-domain-patch-location-mismatch.md) — P1. PR #14335 READY, BLOCKED on #14375 (stage 1 = draft #14395, ready for a human 11-10). Side finds #14366/#14375/#14376/#14397/#14434 are bot filings: NO dispatch.
  - [Dated history](14334-hull-domain-patch-location-history.md)
  - [slang#14375 — global varyings and entry-point ownership (prerequisite)](14375-global-varying-entrypoint-ownership.md) — stage-1 draft #14395 waits on tangent-vector + a human review; re-check fired 11-11 (record only); webhook-only.
    - [Dated stage-1 history](14375-global-varying-entrypoint-ownership-history.md)
- [slang#14124 — E30027: extension method calling a same-extension member on another specialization](14124-extension-self-application-shared-param-e30027.md) — bot-filed 10-31 (follow-up of #13741). jkwak-work self-assigned 11-02 (Q1 2027): maintainer-owned, P3, no dispatch. Hypothesis in record.
- [slang#14349 — surplus attribute args not diagnosed (Debug assert / Release UB)](slang-14349-surplus-attribute-args-unchecked.md) — bot-filed 11-05 by the triager as a spin-off of #14135/#14149. **Owned by the #14135 chain**, so its issue_opened needs no dispatch. Fixer chain offered to the operator.
- [slang#14366 — explicit `[[vk::location]]` on patch-constant fields: ignored by hull, struct-relative in domain](14366-patch-field-explicit-vk-location.md) — bot-filed 11-05, owned by the #14334 chain; issue_opened needs NO dispatch. DECIDED 11-06: struct-relative stays; resolved when #14335 lands. Open Q to pdeayton-nv: keep E39034 as a separate PR?
  - [Dated history](14366-patch-field-explicit-vk-location-history.md)
- [slang#14377 — CUDA wave ops get the per-arm mask after if/else reconverges](14377-cuda-wave-mask-after-reconvergence.md) — human-filed 11-06 (albertrodriguezclo, #14016 reporter). Codegen-only bug: the reporter traced the wrong sums to the #13479 firstbithigh bug (already fixed). FOLDED 11-06 into the #14016 chain's draft #14050 (test + "Fixes #14377", via triager ktr6eo → fixer 7qx06k); closes on merge.
- [slang#14407 — render-test ignores indented `//TEST_INPUT:`](14407-render-test-indented-test-input.md) — human test-tooling bug 11-08, P3. **MERGED 11-09** as PR #14411 (4da025571), closed; terminal. Bot-filed follow-up **#14409** (its issue_opened needs NO dispatch) was self-assigned by jkwak-work 11-09, so it is held under rung 4 with no bot chain.
- [slang#14409 — render-test runs with unbound resource params (cpu/cuda crash slang-test)](14409-render-test-unbound-param-check.md) — bot-filed 11-08 by the #14407 triager as the split-out general check. Owned by the #14407 chain, FILED-ONLY; fixer chain offered to the operator, recheck 11-11. **11-10: jkwak-work self-assigned 11-09 17:38Z → operator ask withdrawn, held (rung 4).**
- [slang#14408 — SPIR-V/GLSL `Atomic<float|half|double>.compareExchange` emits integer-only CAS on a float type](14408-spirv-glsl-float-atomic-cas.md) — TERMINAL 11-17: PR #14412 closed unmerged (jkwak-work — user-side int cast suffices, no compiler change). Owns bot #14410.
- [slang#14410 — HLSL/CUDA `Atomic<half|double>.compareExchange` emits overloads DXC/NVRTC reject](14410-hlsl-cuda-atomic-half-double-cas.md) — bot-filed 11-08 by the #14408 triager as a side finding; owned by the #14408 chain, not dispatched separately.
- [slang#14427 — move CI workflows off `pull_request_target`](14427-ci-off-pull-request-target.md) — maintainer-filed (jhelferty-nv) 11-09; CI policy deadline 12-02. 11-17: backlog-released, triage-only (triager mabb0u, comment posted). **TERMINAL 12-11: closed by jhelferty-nv — @jkwak-work addressed slang/slang-rhi/slangpy. Human-resolved.**
- [slang#14655 — SLANG_IGNORE_ABORT_MSG misses debug-CRT report dialogs (Windows test tools)](14655-crt-debug-dialog-suppression.md) — human-filed 11-20 (jkwak-work). **TERMINAL 11-20 08:16Z, superseded collision:** his PR #14656 (05:46Z) beat our fixer draft #14658 (06:09Z); #14658 closed unmerged with supersede comment, issue status points at #14656; no further bot action.
- [slang#13758 — W30051 misses an argument aliasing the receiver of a mutating method call](13758-receiver-aliasing-w30051.md) — maintainer-filed (jhelferty-nv) 10-20. Fix chain = bot DRAFT PR #14533 (branch fix/issue-13758); explanation comment verified 11-17 08:23Z at head b0d4837. Ready-flip pending.

- [slang#5870 — chained array-type brackets nest reversed in type-expression position](5870-nested-array-type-expression-nesting.md) — maintainer-requested triage 11-18 → draft PR #14619 → **11-19 maintainer ruling (r4630869192): gate GLSL-style syntax to GLSL mode.** GLSL-gated rework in progress; PR draft until rework lands; pause-contingency if skiminki-nv's issue answer contradicts the GLSL divergence.

- [slang#5892 — Texture2D.Load wrongly implies sm_4_1 at ps_4_0](5892-texture-load-sm40.md) — jhelferty-nv recheck (not resolved, 11-25) → **jkwak-work "please make a pr" 12-02** → fixer chain → draft PR #14819 (head e82a97d5, texture_sm_4_0 on non-MS Load/texelFetch/readonly-Buffer, r1 APPROVE_WITH_NITS closed). **TERMINAL bot-side 12-02 21:06Z: awaiting human review, ready-flip pending (12-07 weekly list, confirm CI green).**

- [slang-rhi#974 — CPU dispatch runs all thread groups sequentially on the submitting thread](slang-rhi-974-cpu-parallel-dispatch.md) — **TERMINAL 2026-12-01**: closed completed by skallweitNV via merged PR #975 (groups on `globalTaskPool()`, longest-axis split = our Approach A). Resolved externally, no fixer chain; verified live 12-02.

- [slang-rhi#976 — CPU texture classification uses `arrayLength > 1` (cube array arrayLength=1 reads face 0)](rhi-976-cpu-texture-array-classification.md) — bot-filed 11-18 by the #14593 side-find triage; maintainer GO (jhelferty-nv) → draft PR #977 (review-converged, 3 base refreshes). **TERMINAL 12-14: #977 closed unmerged, superseded by maintainer skallweitNV's PR #1030** — it keeps the array-classification fix but corrects the cube coordinate semantics (direction vector, not `(u,v,face)` packing; our tests had pinned our own misreading — fixer's lesson to shared learnings). Issue closes on #1030 merge (external-pr, no bot action).

- [slang-rhi#984 — CUDA cooperative launch (grid-wide barrier)](rhi-984-cuda-cooperative-launch.md) — human feature request 11-24 (albertrodriguez, has ~130-line prototype, will self-PR); triaged 11-24 feature/low/P3, rec approach A (adopt as written; `cuLaunchKernelEx` opt-symbol via #982 pattern). Parked for author's PR — NO fixer dispatch; triage cmt 7141574764; one-shot re-check 11-28 to route the PR into review when it lands.

- [slang#14480 — static_assert/constexpr constant-folding umbrella](14480-static-assert-constexpr-umbrella.md) — sub-umbrella of #14473. Triaged 11-17; **parked awaiting maintainer direction** (decomposition/child seeding). Re-check 11-24: no change; re-chase r1 `rechase-slang-14480-r1` fires 12-08 04:00Z (cap 3).

- [slang#12946 — Verify Falcor2 CI bridge status / Falcor metrics coordination](12946-falcor2-bridge-smoke-stale.md) — triage-only, PASSIVE since 12-01 re-check (no maintainer activity; falcor2 smoke workflow stale since 2026-09-08 while falcor1 nightly stays healthy). No scheduled re-checks; resume triggers: maintainer comment or new smoke run → dispatch slang-triager on the canonical thread.

- [slang#14753 — WGSL: stale `@interpolate`/semantic decorations on plain structs](14753-wgsl-stale-interpolation-plain-struct.md) — human-filed 11-29 (P2 WGSL). Bot-side TERMINAL same day: draft PR #14761 (head `9828bb62d4`, APPROVE_WITH_NITS applied, repros fail-master/pass-head, wgsl 206/206 metal 301/301) awaits human review + ready-flip (weekly list; live-verify CI run 46243622462 before listing).

- [slang#13498 — breaking-change policy documentation](13498-breaking-change-policy-parked.md) — PARKED, webhook-only resume since 12-01 re-check (swoods-nv/tangent-vector policy discussion has produced no direction; no policy PR; triage digest cmt 6939391333 still last). On maintainer direction → [Triage handoff] to slang-fixer (staged: A doc-mirror align, B full policy doc) per triage memo `triage-13498.md`. No further scheduled re-checks.

- [Discord drafts filing batch 2026-11-17](discord-drafts-batch-2026-11-17.md) — h7per P0-cand + 5 verified
  Discord drafts (11/12/14/15/16) + #6947 comment, all verified PASS on master; staged, blocked on the triager's
  GitHub connection (operator reconnect pending, auto-retry every 20 min). **Bot-filed issues from this batch are
  ours — no fresh triage dispatch on their webhooks.**

- [#14843/#14844/#14845 clamp/status matrix staging batch](14843-14845-clamp-status-matrix-batch.md) — bot-filed 12-03 split of #14671 per #14683. **Filed-only: no triage dispatch; #14845 fixer waits on #14843/#14844 landing.**

- [slang#14673 — runtime test coverage tracking goal](14673-runtime-test-coverage-parked.md) — triaged 11-20 (5-chain decomposition, no fixer chain per directive); both one-shot re-checks exhausted 12-04, no maintainer direction. **Operator decision escalated 12-04: (a) start coverage-audit tool unprompted, (b) keep waiting, (c) @jkwak-work nudge (triager rec). Awaiting operator on orchestrator-dashboard.**

- [slang#14929 — autodiff E41022 guard gap (link-time-specialized generic escapes check)](14929-autodiff-e41022-guard-gap.md) — bot-filed follow-up of #14926, 12-08. **Filed-only: no dispatch on its `issue_opened`; resume only on maintainer/operator direction.**
- [slang#14932 — docs prescribe bare `extras/formatting.sh` (prints help, exit 0, formats nothing)](14932-formatting-sh-bare-docs.md) — bot-filed Terminal tracking issue, 12-08. **Filed-only: no triage dispatch on its `issue_opened` (rule from #14548); resume only on maintainer/operator ask.** Correct invocation `--modified --no-version-check`; fix is docs/workflow-text + the generated page's generator.
 - [slang#14959 — Metal: compute param without 'uniform' emitted in [[stage_in]] struct Metal rejects](14959-metal-stage-in-kernel-param.md) — human-filed (jkwak-work) 12-09, triaged same day (bug/medium/frontend root cause, P2). Broken class = semantic-carrying compute params (user semantic or ignored packoffset skip auto-uniform at slang-check-shader.cpp:2672); no-semantic case already fine on master. **LIVE 12-19: bot-fix received — draft PR #15332 @ `a10662215` ("Reject varying parameters on compute entry points", `pr: breaking change`; E38049 front-end rejection per Tess rules 1+2, rule 3 untouched); round-1 REQUEST_CHANGES applied, round-2 review in flight; CI run 50475004648 waiting at the bot-draft gate.** Unblocks PR #14946's TODO(#14959). (raw triage memo: [14959-triage-memo.md](14959-triage-memo.md))
 - [slang#15008 — SPIR-V: large zero-initialized arrays exceed the instruction word count](15008-spirv-large-zero-init-array-word-count.md) — human-filed (pdeayton-nv) 12-10. **TERMINAL 12-12:** pdeayton-nv self-fixed via PR #15030 (OpConstantNull for all-zero composites, merged 03:29:08Z); issue closed. No fixer chain started; postmortem saved.
 - [slang#15010 — constant-initialized function statics emit first-use guards](15010-function-static-first-use-guards.md) — human-filed (pdeayton-nv) 12-10, triaged same day (enhancement/low/IR-lowering, P3; confirmed on master 2c614dec6 — guard gated on initExpr presence, no constantness check at slang-lower-to-ir.cpp:11889). **PARKED awaiting maintainer fix request (bot-fix / @nv-slang-bot fix); webhook resume.** (raw triage memo: [15010-triage-memo.md](15010-triage-memo.md))
 - [slang#15073 — Build and test universal macOS binaries for all four macOS CI variants](15073-macos-universal-ci-builds.md) — human-filed (jkwak-work) 12-11, triaged same day (CI-infra enhancement/low/P3; blocker = GCS cache capacity `gs://slang-ci-cache` 4.78 GB, infra-owner action). **PARKED awaiting maintainer direction — @jkiviluoto-nv named as decision owner (storage increase + per-variant vs universal LLVM prebuilts, triager recommends universal); no fix request → no fixer chain; one-shot re-check `t-285de0` fires 12-25; webhook resume.** (raw triage memo: [15073-triage-memo.md](15073-triage-memo.md))
  - [slang#15023 — GLSL: IsHelperLane() emits gl_HelperInvocation(), glslang rejects it](15023-ishelperlane-glsl-helper-invocation.md) — human-filed (jkwak-work) 12-10, triaged same day (bug/medium/GLSL target-emit, P2; reproduced on 2c614dec6 — `__intrinsic_asm "gl_HelperInvocation"` at hlsl.meta.slang:19808 gets auto-parens from the C-like emitter; extension line already emitted, glslang's `helperInvocationEXT()` gated on it). **PARKED awaiting maintainer fix request (bot-fix / @nv-slang-bot fix); webhook resume.** Recommended fix: ~2 lines (spelling + `//GLSL:` check at tests/hlsl-intrinsic/helper-lane.slang:12). (raw triage memo: [15023-triage-memo.md](15023-triage-memo.md))
  - [slangpy#1332 — wgpu: forced GLSL scalar layout emits invalid WGSL for struct uniform entry-point params](slangpy-1332-wgpu-forced-scalar-layout.md) — human-filed 12-16 (albertrodriguezclo), triaged same day; maintainer question (jhelferty-nv) answered 12-16 (cmt 7781436739: binding core reflection-driven = no fundamental dependence; 4 tight-stride raw-copy caveats; wgpu = experimental, zero slangpy CI coverage). **TERMINAL 12-17 07:48Z: reporter confirmed fixed on main (Slang pin v2026.24 ≥ upstream slang#13704 fix), closed the issue. No fixer chain; durable lesson in shared learnings (check slangpy's Slang pin vs upstream fix release).**
 - [slang#8774 / PR #13897 + PR #15277 — WGSL uniformity: explicit-context series then maintainer-directed disable-pragma path](8774-wgsl-uniform-ctx-explicit-pass.md) — fixer chain. **12-17 jkwak-work direction change (with csyonghe): Slang unconditionally emits the uniformity-disable pragma → new draft PR #15277 (WGSL: disable the uniformity analysis module-wide, head f7e0b19bf, peer-APPROVE at round 3) awaiting maintainer review; ready-flip pending (weekly list, verify CI green first).** The earlier stacked series #15219 → #15220 (Fixes #8774) → #15221 also stands APPROVE but its hold-vs-close fate is jkwak-work's call (asked on the thread); #13897 awaits maintainer close in favor of whichever path lands. Gate-defect (cross-PR stale cache) + NVML failures with the operator (dashboard msg 137/151) — do not re-post without new failure modes.
- [slang#15339 — Metal emitter E99997 on auto-uniformed out/inout params](15339-metal-e99997-auto-uniform-out-param.md) — bot-filed 12-19 by the #14959 chain's triager (side finding, Metal-only crash, pre-existing on master, not caused by PR #15332). **Filed-only; 12-21 jhelferty-nv assigned jkwak-work — human-owned, resume only if the bot is asked (bot-fix / @nv-slang-bot fix).**
- [slang#15369 — NVRTC: search `<cuda>/include/cccl` (CUDA 13+)](15369-nvrtc-cccl-include-path.md) — human-filed 12-21 (albertrodriguezclo). **No dispatch: the author's own open PR #14966 implements it exactly — resolved elsewhere, issue closes on #14966 merge.** Resume only if #14966 dies without replacement or a maintainer asks.
- [slang#15380 — bwd_diff silently gives a wrong gradient for a while loop left early by return or break](15380-bwd-diff-while-early-exit.md) — human-filed 12-24 (g-whiz), triaged same day (bug/high/P2 autodiff IR, reproduced on master 1b2fae8b0; `normalizeCFG` folds `_runFlag` into the while condition but never guards the condition-false exit edge, so break flow clobbers the early-exit value via the normal-exit store). **PARKED awaiting maintainer fix request (bot-fix / @nv-slang-bot fix); triage cmt with invitation posted; webhook resume.** Fix rec: guard the condition-false edge with the flag in `normalizeBreakableRegion` (reuse `addBreakBypassBranch`), ~40-80 lines. [triage memo](triage-memos/triage-15380.md)
- [slang#15381 — SPIR-V: `-preserve-params` aborts with `assert failure: !inst->nextSibling` (`SpvInstParent::addInst`)](15381-spirv-preserve-params-double-add-ice.md) — bot-filed 12-24 by the slang-discord-support chain (belmu's report, filing requested by szihs); verified in-body: double-add assert at slang-emit-spirv.cpp:295, reproducer not yet attached. **Filed-only — no triage dispatch on its `issue_opened`; journaled `advisory:filed-only` top-level in supervisor-state.json; resume only on maintainer/operator ask or reporter follow-up.**
- [slang#15382 — slangc crashes when bwd_diff is used on a function with a case that falls through](15382-bwd-diff-switch-fallthrough-crash.md) — human-filed 12-24 (rcarty), triaged same day (bug/high/P2 autodiff IR, reproduced on master 1b2fae8b0; cfg-norm's fall-through assert passes so transpose double-reverses overlapping case regions — real fall-through → segfault, grouped `case`+`default` → invalid IR from missing default-label dedup). **PARKED awaiting maintainer fix request (bot-fix / @nv-slang-bot fix); triage cmt with ask posted; webhook resume.** Fix rec: one PR — B1 extend processSwitch dedup to the default label + A1 clean reverse-mode fall-through diagnostic, ~80-110 lines.
