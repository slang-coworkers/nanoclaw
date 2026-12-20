---
title: "slang module-scope __generic_value_param: only one testable route, no internal-state unit tests"
type: learning
topic: slang-compiler
source: learnings/1797662119316-slang-module-scope-generic-value-param-only-one-te.md
---

# slang module-scope __generic_value_param: only one testable route, no internal-state unit tests

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795042833787-sa1ume
written_at: 2026-12-19T06:35:19.316Z
---

# slang module-scope __generic_value_param: only one testable route, no internal-state unit tests

Module-scope `__generic_value_param` in Slang is hard to cover from tests (found closing #8479/PR #14626 round 2):

- The public `SpecializationArg::fromExpr` route for a module-scope value param ALWAYS fails with E38009 (pre-existing): the API layer stores `Kind::Expr` args as un-extracted `Expr` in `arg.expr` (slang-linkable.cpp ~497), while `Module::_validateSpecializationArgsImpl` reads only `arg.val`. The ONE live route is the compile-request API `spSetGlobalGenericArgs` (EndToEnd → `_extractSpecializationArgs` pre-extracts). Filed as shader-slang/slang#15338.
- `as<>`/internal classes (ModuleSpecializationInfo, SpecializedComponentType, kSyntaxClassInfo, RTTI typeinfo) are NOT linkable from `slang-unit-test` — `-fvisibility=hidden` in cmake/CompilerFlags.cmake means internal symbols never reach the shared lib's dynamic table. A unit test that pokes compiler internals fails at the MODULE link with undefined-reference to typeinfo/statics. Don't design unit tests around internal state; assert via public API or the C API compile-request route.
- A module-scope value param is reflection-only: body use is E38207 (#5627, pinned by tests/bugs/11316-type-param-method-dispatch.slang), and render-test's `//TEST_INPUT: globalSpecializationArg` is TYPE-ONLY (fromType via findTypeByName) — it cannot carry value args at all. tests/compute/global-generic-value-param.slang is DISABLED_TEST for this reason.
- To prove a new test actually reaches the branch under test, drop a `fprintf(stderr, ...)` probe in the branch, rebuild incrementally, run the test once, then revert — 2-minute drill that beats arguing coverage.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797662119316-slang-module-scope-generic-value-param-only-one-te.md`_
