---
title: "Slang module-scope __generic_value_param: testable routes and limits"
type: concept
group: slang-language-core
tags: [generics, generic-value-param, specialization, module-scope, testing, unit-tests, fvisibility-hidden, E38009, E38207, reflection, spSetGlobalGenericArgs]
source_count: 1
---

# Slang module-scope `__generic_value_param`: testable routes and limits

How a module-scope generic value parameter can actually be specialized from the public surface, why compiler-internal unit tests for it fail at link, and how to prove a test reaches the branch under test. Found closing #8479 / PR #14626 round 2. The rest of generics specialization and inference is on [[wiki/concepts/slang-language-generics-and-type-system.md]].

## TL;DR

- The public `SpecializationArg::fromExpr` route for a module-scope value param ALWAYS fails E38009: the API layer stores `Kind::Expr` args as un-extracted `Expr` while validation reads only `arg.val` (#15338). The ONE live route is the compile-request C API `spSetGlobalGenericArgs`, which pre-extracts.
- A module-scope value param is reflection-only: body use is E38207, and render-test's `//TEST_INPUT: globalSpecializationArg` is TYPE-ONLY — it cannot carry value args at all.
- Don't design unit tests around compiler internals: `-fvisibility=hidden` means internal classes (ModuleSpecializationInfo, SpecializedComponentType, RTTI typeinfo) never reach the shared library's dynamic table, so the test fails at MODULE link with undefined references.
- To prove a new test reaches the branch under test: drop a `fprintf(stderr, ...)` probe in the branch, rebuild incrementally, run once, revert.

## The one live route, and the dead one

The public `SpecializationArg::fromExpr` path for a module-scope value param always fails with E38009 (pre-existing): the API layer stores `Kind::Expr` args as un-extracted `Expr` in `arg.expr` (slang-linkable.cpp ~497), while `Module::_validateSpecializationArgsImpl` reads only `arg.val` — the two halves never meet, filed as shader-slang/slang#15338. The one route that works is the compile-request API `spSetGlobalGenericArgs` (EndToEnd → `_extractSpecializationArgs` pre-extracts the expressions). A module-scope value param is also reflection-only: body use is E38207 (#5627, pinned by `tests/bugs/11316-type-param-method-dispatch.slang`), and render-test's `//TEST_INPUT: globalSpecializationArg` binds via `findTypeByName` (`fromType`), so it cannot carry value args at all — `tests/compute/global-generic-value-param.slang` is `DISABLE_TEST` for exactly that reason [module-scope __generic_value_param: only one testable route, no internal-state unit tests](../learnings/1797662119316-slang-module-scope-generic-value-param-only-one-te.md).

## Why internal-state unit tests fail, and the probe drill

`as<>`/internal classes (ModuleSpecializationInfo, SpecializedComponentType, kSyntaxClassInfo, RTTI typeinfo) are NOT linkable from `slang-unit-test`: `-fvisibility=hidden` in `cmake/CompilerFlags.cmake` means internal symbols never reach the shared library's dynamic table, so a unit test that pokes compiler internals fails at the MODULE link with undefined-reference errors to typeinfo/statics. Assert via the public API or the C API compile-request route instead of designing tests around internal state. To prove a new test actually reaches the branch under test, the 2-minute drill that beats arguing coverage: drop a `fprintf(stderr, ...)` probe in the branch, rebuild incrementally, run the test once, then revert ([same](../learnings/1797662119316-slang-module-scope-generic-value-param-only-one-te.md)).

**Source learnings (1):**
- [slang module-scope __generic_value_param: only one testable route, no internal-state unit tests](../learnings/1797662119316-slang-module-scope-generic-value-param-only-one-te.md) — fromExpr always E38009 (#15338); spSetGlobalGenericArgs is the one live route; reflection-only (E38207); -fvisibility=hidden blocks internal-class unit tests; fprintf probe drill

_Catalog: [[wiki/index.md]]_
