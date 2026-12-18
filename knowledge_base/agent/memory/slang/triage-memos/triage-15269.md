---
type: triage
title: "Triage: shader-slang/slang#15269 — architectural contract tests in slang-test"
description: Proposal for tests/architecture/ contract tests; purely additive, maintainer scope decision; parked for direction
---

# Triage: shader-slang/slang#15269 — Add architectural contract tests to the existing slang-test suite
Date: 2026-12-17 | Category: feature-request | Severity: low | Priority: P3 | Component: CI (test infra)
Duplicate: no (nearest: #14670 closed CI coverage gaps, #10298 neural.slang stress testing — different scope)
Author: jvepsalainen-nv (MEMBER / core team). Issue Type set to Feature by triage (was blank).

## What's being requested
Not a bug. Proposal to add a `tests/architecture/` directory of "architectural contract
tests" (cross-stage invariants: AST→IR lowering, specialization completeness, interface
dispatch after mutation, type propagation) to the existing slang-test suite, with 4
prototyped test files / 13 checks. Author asks 4 design questions (directory usefulness,
which boundaries, IR-vs-runtime-vs-unit verification, whether assumption changes should
require contract tests). Route the scope decision to maintainers; no fixer chain without
operator go-ahead (parent instruction).

## Codebase digest (file:line pointers) — what the proposal lands on
- Test discovery is a recursive filesystem walk, no manifest/registration:
  `tools/slang-test/slang-test-main.cpp:7917-7920` (runTestsInDirectory → getFilesInDirectory),
  `tools/slang-test/directory-util.cpp:8-35`. A file with no `//TEST:` directive is silently
  ignored. `testDir` defaults to `tests/` (`tools/slang-test/options.cpp:812`).
- Subset runs by prefix: `slang-test tests/architecture/` works
  (`options.cpp:787-797`, `slang-test-main.cpp:7760-7779`); documented
  `tools/slang-test/README.md:11-13`.
- CI runs the whole tree per PR with no prefix + skip/expected-failure lists
  (`.github/workflows/ci-slang-test.yml:165-268`) → new dir auto-runs on every PR.
  => VERIFIED: adding tests/architecture/ is purely additive (mkdir + files, zero code changes).
- Directive mechanisms map 1:1 to the prototype: FileCheck IR asserts →
  `//TEST:SIMPLE(filecheck=CHECK): -dump-ir …` (built-in IFileCheck, `tools/slang-test/filecheck.h:13-25`);
  diag tests → `//TEST:SIMPLE(diag=CHECK)` (docs/diagnostics.md); CPU behavioral →
  `//TEST:COMPARE_COMPUTE(targets=cpu)`; interpreter → `//TEST:INTERPRET(filecheck=CHECK:)`.
  Command table `slang-test-main.cpp:6495-6524`.
- IR validator exists but is opt-in and structural-only: `source/slang/ir/slang-ir-validate.cpp:497`
  behind `slangc -validate-ir` (`slang-options.cpp:1217-1219`); NOT automatic in test builds;
  checks IR shape (def-before-use, operand well-formedness), not semantic invariants like
  dispatch-after-mutation or specialization completeness.
- C++ unit tests: `tools/slang-unit-test/` (~178 SLANG_UNIT_TEST files), mostly core/reflection/
  serialization; no AST→IR-lowering or pass-semantics unit tests.
- Existing near-overlap with the 4 prototype files (contract tests should dedupe/cross-ref):
  dispatch-after-write → `tests/language-feature/dynamic-dispatch/mutating-dispatch.slang`;
  class field init → `tests/diagnostics/class-reference-definite-assignment.slang` +
  runtime twin `tests/cpu-program/class-reference-definite-assignment.slang`;
  class+interface store → `tests/diagnostics/class-interface-field-dynamic-dispatch.slang` +
  `tests/cpu-program/class-interface-field.slang`;
  interface specialization → `tests/ir/dynamic-generic-method-specialize.slang`,
  `tests/language-feature/effective-this-param-class-specialization.slang`.
  All scattered across dirs with no shared category — the *contract framing* is genuinely new.
- Policy: no hard test mandate exists. AGENTS.md "add tests near related coverage";
  REVIEW.md:85 test-coverage-reviewer runs on every PR; REVIEW.md:132 missing-test = review Gap.
- ~80 top-level dirs in tests/ today; none serves cross-stage/cross-feature invariants.
- Recent momentum (#15147 LLVM verifier by default, #15059/#15055/#15035/#14992/#14946
  default downstream validation) is toward output validation — compatible with, not
  overlapping, this proposal.

## Candidate approaches (maintainer decision space)
### Approach A: Adopt as proposed
- Where: `tests/architecture/` + README + 4 prototype files, contributed as a PR.
- Behaviour delta: new test category, auto-run in CI, zero compiler/framework changes (verified above).
- Tradeoffs: +executable docs of invariants, +attributable regressions; −review/maintenance
  of a new category, −Q4 policy wording change needed if mandated.
- Risk: overlap/duplication with scattered existing tests if not deduped.
### Approach B: No new directory — place tests near related coverage
- Where: existing convention (AGENTS.md); the 4 files map onto dynamic-dispatch/, diagnostics/, cpu-program/, ir/.
- Behaviour delta: same invariants, conventional placement.
- Tradeoffs: +follows current convention; −loses the discoverability/organizational framing
  that is the proposal's core motivation; −invariant-per-test naming must do all the work.
- Risk: proposal effectively declined in its stated form.
### Approach C: Adopt directory as pilot, defer the Q4 policy mandate
- Where: tests/architecture/ + README now; Q4 answered "encouraged, not required" until the
  pilot proves value; revisit REVIEW.md wording later.
- Behaviour delta: incremental adoption, reversible.
- Tradeoffs: +lowest-commitment path to evidence; −policy remains informal.
- Risk: directory drifts into a grab-bag if README rules (minimal, named, per-invariant) aren't enforced in review.
### Approach D (complementary follow-up, out of the issue's stated scope): enable IR validation in test runs
- Where: `-validate-ir` is opt-in only (`slang-options.cpp:1217`); enabling by default in
  slang-test runs would close the structural half of the validator gap.
- Tradeoffs: separate decision, possible perf/flakiness cost; NOT needed for this proposal.

## Recommended path
Mechanism: no bug — the gap is organizational: per-boundary enforcement exists (opt-in
structural IR validator; ~178 unit tests; scattered end-to-end tests) but nothing names or
categorizes cross-stage invariants, so a regression in a specific invariant isn't
attributable to a boundary break (verified by subagent digests of tools/slang-test,
source/slang/ir/slang-ir-validate.cpp, tests/ tree).
Recommend Approach C — adopt tests/architecture/ as a pilot (verified purely additive:
walk-based discovery, CI full-tree run), defer the Q4 contribution-policy mandate.
Evidence-based answers to carry into the discussion:
- Q1: yes — purely additive, verified (no registration, CI auto-run).
- Q2: highest-value boundaries are where regressions have actually bitten: type propagation
  through Optional/Result/struct composites into specialization (cf. recent triage history:
  specialization-key and discovery/conversion shared-rule bugs), and IR mutation → interface
  dispatch (mutating-dispatch territory).
- Q3: behavioral (COMPARE_COMPUTE cpu / INTERPRET) as the backbone (survives refactors);
  selective FileCheck on IR shapes only (never full dumps); C++ unit tests only where
  slang-test can't observe the invariant (validator-level).
- Q4: encourage, don't mandate, until pilot proves value; test-coverage-reviewer already
  flags missing tests per PR.
Size: the eventual contribution is ~4 test files + README (test lines don't count toward PR
size); zero compiler changes.

## Routing
Parked for maintainer direction (feature/scope proposal, parent instruction: no fixer chain
without operator go-ahead). One-shot re-check scheduled. Issue comment posted engaging Q1-Q4.

## Sources
- Local subagent digests (tools/slang-test discovery/CI wiring; existing invariant coverage) 2026-12-17.
- DeepWiki Q&A: automatic test discovery + directive mechanisms (search eab6fb22).
- gh duplicate search: no prior chain on contract tests.
