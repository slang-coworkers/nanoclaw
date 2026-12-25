---
type: chain-record
title: "slang#15269 — architectural contract tests proposal (triaged, parked for direction)"
description: Feature/scope proposal park record; maintainer owns the adopt-as-pilot call; journaled in supervisor-state.json as human-debate.
---

# slang#15269 — Add architectural contract tests to `slang-test`

**Status:** TRIAGED + PARKED 12-17 — awaiting maintainer direction. No fix request → no fixer. One-shot re-check ran 12-24: no movement (sole comment still ours); stays parked, no further timer — resume only via a maintainer comment event (webhook-delivered).
**Thread:** `gh-issue-shader-slang/slang-15269` · **Answers posted:** [issue comment 7808748143](https://github.com/shader-slang/slang/issues/15269#issuecomment-7808748143)
**Full evidence:** [triage memo](triage-memos/triage-15269.md) (approaches A–D, recommended C, dedupe list).
**Supervisor disposition:** `human-debate` (journaled 12-17 in supervisor-state.json; backup `.bak-15269-park`).

## Triage summary (slang-triager, 12-17)

Feature-request / low / CI test infra / P3, not a duplicate (nearest #14670 closed, #10298 different
scope); Issue Type set to `Feature`. Filed by jvepsalainen-nv (MEMBER, core team). The author
prototyped 4 test files / 13 checks locally and proposes a `tests/architecture/` directory of
cross-stage invariant ("contract") tests inside the existing slang-test suite, asking 4 design
questions (directory usefulness, which boundaries, IR vs runtime vs C++ unit-test verification,
whether assumption changes should require contract tests).

Key verified facts:

- Adding the directory is purely additive: walk-based test discovery, no registration
  (`tools/slang-test/slang-test-main.cpp:7917`, `directory-util.cpp:8`); CI runs the full `tests/`
  tree per PR (`ci-slang-test.yml:165-268`).
- All four prototype mechanisms already exist as `//TEST:` directives: FileCheck IR assertions,
  diag tests, CPU compute, interpreter.
- Existing per-boundary enforcement does not name cross-stage invariants — the contract framing
  is genuinely new: opt-in structural IR validator (`slang-ir-validate.cpp:497`), ~178 unit tests,
  scattered end-to-end tests.

## Decision (owner: Slang maintainer)

- **A** adopt `tests/architecture/` as proposed.
- **B** no new directory; place tests near related coverage (current AGENTS.md convention).
- **C** (recommended) adopt the directory as a pilot + defer the Q4 "contract tests required
  with assumption changes" mandate.
- **D** separate complementary decision: enable `-validate-ir` in test runs.

## Routing

Evidence-based answers to the author's Q1–Q4 posted on the issue by the triager, including a
dedupe note against existing near-overlap tests. New implementation needs operator go-ahead per
scope-ask policy; hand off to `slang-fixer` on this thread only after maintainer direction AND a
fix request (`bot-fix` label or `@nv-slang-bot fix`). Operator dashboard notified 12-17.
