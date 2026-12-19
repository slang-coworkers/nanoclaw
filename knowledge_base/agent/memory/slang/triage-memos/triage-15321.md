---
type: triage
title: "Triage #15321 — diagnose members/generics a native signature cannot have ([COM]/[DllImport])"
---

# Triage: shader-slang/slang#15321 — Diagnose members and generics that a native signature cannot have (`[COM]` interfaces and `[DllImport]`)
Date: 2026-12-19 | Category: bug | Severity: medium | Priority: P2 | Component: frontend | Duplicate: no

## What's broken / being requested
The front end accepts COM/DllImport declaration shapes that have no native (C++ COM vtable / dll import) representation. Each fails late: 2 internal-error asserts, 1 silent wrong-code (two C++ interfaces sharing one GUID), 1 link error. The issue asks for declaration-site diagnostics defining which members and generics a native signature may have.

## Repro (ALL FOUR VERIFIED on Linux, Debug slangc, master b657bfa72, 2026-12-19)
Command: `slangc <file> -target host-cpp -entry computeMain -stage compute -o out.cpp`
Repro files + emitted C++: `/workspace/agent/scratch/15321/`
- Case 1 property setter in `[COM]` iface → E99997 `slang-ir-lower-dynamic-dispatch-insts.cpp(643): elementType`
- Case 2 generic method in `[COM]` iface → E99997 `slang-ir-specialize.cpp(4239): baseGeneric`
- Case 3 generic `[COM]` iface → exit 0; emitted `IChannel_0`(send int32)/`IChannel_1`(send float) both carry GUID `0x6B1D0F58-C2E4-4039-97F6-E4082B3D0C71`
- Case 4 generic `[DllImport]` → exit 0; `send_0`/`Box_send_0` emitted as body-less C++ decls; only `sendPlain_0` gets `_slang_rt_load_dll_func("sendInt")`

## Codebase digest (file:line at b657bfa72)
- `[COM]` / `[DllImport]` attribute decls: `source/slang/core.meta.slang:5151` / `:5097` (`__attributeTarget(InterfaceDecl)` / `(FuncDecl)` — both match generic forms).
- Attribute validation today is args-only: `validateAttribute` `semantic-checking/slang-check-modifier.cpp:392`, DllImport arm `:1104-1122`, GUID `:1208-1239`. **No genericity or member-shape checks.**
- Existing COM member checks (the natural home for new ones): `SemanticsDeclBasesVisitor::visitInterfaceDecl` `semantic-checking/slang-check-decl.cpp:13265` — associatedtype check `:13331-13339`, inherit-must-be-COM `:13321-13328`.
- COM GUID decoration emitted **per instantiation** in `lower-to-ir/slang-lower-to-ir.cpp:13060-13065` → case 3's shared GUID.
- `lowerComInterfaces` `ir-passes/slang-ir-com-interface.cpp:42-111`, `lowerComMethods` `ir-passes/slang-ir-lower-com-methods.cpp:189` — handle only `IRLookupWitnessMethod` callees and `IRFuncType` requirement entries; everything else silently skipped.

### Per-case mechanism (all verified by repro + subagent IR dumps / backtrace, except where noted)
1. **Setter:** setter `this` is an inout param → IRGen inout materialization (`lower-to-ir.cpp:3990-4072`, `_emitCallToAccessor:4748`) boxes the COM receiver into `Ptr(UntaggedUnionType(...))` → `lowerUntaggedUnionType` → `tryGetSinglePayloadType` `SLANG_RELEASE_ASSERT(elementType)` at `slang-ir-lower-dynamic-dispatch-insts.cpp:633-649`. Getter works (plain `this` flows through `lowerComMethods`).
2. **Generic method:** witness-table entry for `show<T>` is an `IRGeneric`; typeflow `analyzeLookupWitnessMethod` (`slang-ir-typeflow-specialize.cpp:3622-3704`) only handles result types `FuncType`/`WitnessTableType`/`TypeKind` — `Generic` result falls through to an **empty set** (this one step is code-reading inference, rest backtrace-verified) → lookup replaced with `Poison : Generic` → hoisted `specialize(Poison, Int)` → free `specializeGeneric` asserts base is `IRGeneric` at `slang-ir-specialize.cpp:4238-4239`. Without the call, `emitComInterface` (`emission/slang-emit-cpp.cpp:746,800-823`) emits only `IRFuncType` entries → method silently absent from the vtable.
3. **Generic interface:** each `IChannel<T>` instantiation is its own `IRInterfaceType` decorated with the *same* user GUID (`lower-to-ir.cpp:13060-13065`); `emit-cpp.cpp:784-798` prints it → COM identity (`queryInterface`) broken, no error.
4. **Generic DllImport:** `addLinkageDecoration` (`lower-to-ir.cpp:1503-1543`) walks to the outermost `IRGeneric` and attaches `IRDllImportDecoration` to the **wrapper**; `specializeGenericImpl` (`slang-ir-specialize.cpp:4050+`) clones block contents only (no decoration propagation); `generateDllImportFuncs` (`ir-passes/slang-ir-dll-import.cpp:191-207`) visits only top-level `kIROp_Func` with a direct decoration → the specialization has neither body nor decoration → emitted as a body-less C++ function → LNK2019 at `-target executable`.

## Candidate approaches
### A: Front-end declaration diagnostics (RECOMMENDED)
- COM member checks in `visitInterfaceDecl` (`check-decl.cpp:13265`, beside the existing associatedtype check `:13331-13339`): reject (a) property members with setter/ref accessors, (b) `GenericDecl`-wrapped callables (generic methods), (c) `[COM]` on an interface whose parent decl is a `GenericDecl` (generic interface).
- DllImport: reject when the owning `FuncDecl` is generic or sits inside a generic container — in the DllImport arm of `validateAttribute` (`check-modifier.cpp:1104-1122`, owner decl in scope) or the decl checker; fixer's call (DeepWiki leans decl-header checker; attribute arm is where attribute+owner meet).
- New diagnostics in the 311xx COM block of `source/slang/slang-diagnostics.lua` (`:3149-3181`, next free ≈31127) + a DllImport-generic one; ~60-100 changed lines + 4-8 `//TEST:SIMPLE(diag=CHECK)` tests (pattern: `tests/language-feature/dynamic-dispatch/diagnose-com-*.slang`).
- Tradeoffs: fixes the cause at the producer; matches the issue's expected behavior; no backend changes. Risk: rejects previously-accepted code — that code was broken-by-construction (crash/wrong code), so intended.
### B: Support the forms end-to-end (setter → `IDial_level_set_0` vtable method; per-instantiation native symbols for generic imports; per-instantiation GUIDs)
- Tradeoffs: much larger; GUID-per-instantiation is ill-defined (GUID is user-declared, one per `[COM]`); `#15298` conformance recording has nothing for an unconstrained `T`. Risk: high. Not recommended; setter support is the maintainer's named alternate for case 1 only.
### C: Downstream hardening (asserts→diagnostics; decoration propagation in `specializeGenericImpl`; walk `IRGeneric` in `generateDllImportFuncs`)
- Rejected as primary: cases 3/4 are silent wrong code — no downstream pass errors at all; only the front end sees the declaration shape. Would be repair-pass territory (producer-over-repair-pass lesson).

## Recommended path
Mechanism: the front end mints COM/DllImport declarations in shapes the native-ABI passes cannot represent (per-case verification above; case 2's empty-set step is hypothesis-from-code-reading). Fix at the producer: declaration-site diagnostics (Approach A), one PR (~100 changed lines, under the stack threshold).

## Case 5 (added 2026-12-19, maintainer comment 7859224150): static method in a `[COM]` interface — VERIFIED at b657bfa72
- Repro: `/workspace/agent/scratch/15321/case5-com-static-method.slang` → exit 0; vtable entry `virtual ... reset() = 0` (param eaten) + free fn `void ILog_reset_0(int32_t _0);` declared-never-defined. Both halves declaration-level (bogus vtable entry persists with the call removed).
- Mechanism (verified): a static interface method lowers as an ordinary **requirement** — `shouldDeclBeTreatedAsInterfaceRequirement` (`slang-lower-to-ir.cpp:1771-1812`, no static exclusion) with `isEffectivelyStatic` (`check-decl.cpp:1561-1574`) suppressing receiver synthesis → func type `Func(Void, Int)`, no `this`; key gets an unconsumed `StaticRequirementDecoration` (`slang-lower-to-ir.cpp:12986-12989`). `emitComInterface`'s loop (`slang-emit-cpp.cpp:800-823`) assumes param 0 is the receiver (`for (UInt p = 1; ...)` at `:811`) → eats the only real param; `ILog.reset(2)` emits a *direct* call to the body-less requirement func → undefined external.
- Fits the same fix: reject `static` members in `[COM]` interfaces in `visitInterfaceDecl` (`check-decl.cpp:13265`).
- Scope note: the undefined-function half is NOT COM-specific — calling a static method on the *interface type* breaks without `[COM]` (concrete-type calls work). Filed separately as **#15327**.

## Sources
- Repro runs this session: `/workspace/agent/scratch/15321/` (Debug slangc at b657bfa72, mtime 2026-12-19).
- 3 local-code research subagent digests (COM lowering, DllImport, specialize assert — incl. a symbolized backtrace for case 2; artifacts in `/workspace/agent/scratch/com15321/`).
- DeepWiki: decl-shape constraints belong in the decl-level semantic checker, not attribute-arg validation; no documented generic-COM design exists; the passes are concrete-signature-only by construction.
- Related: #15298 (`__INativeMarshal`, conformance recording — unconstrained `T` has no conformance; case 3 can pass managed values to native unconverted).
