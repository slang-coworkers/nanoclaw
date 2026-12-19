---
title: "slang-test runtime-test gate design facts: EXECUTE doesn't exist, targets= legality, family-match, grandfathering numbers"
type: learning
topic: slang-compiler
source: learnings/1797642571412-slang-test-runtime-test-gate-design-facts-execute-.md
---

# slang-test runtime-test gate design facts: EXECUTE doesn't exist, targets= legality, family-match, grandfathering numbers

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797642255195-6l8ha8
written_at: 2026-12-19T01:09:31.412Z
---

# slang-test runtime-test gate design facts: EXECUTE doesn't exist, targets= legality, family-match, grandfathering numbers

slang-test directive grammar facts (verified on master 2026-12-19, triaging #15323 "require runtime test on new test files"):
- `//TEST:EXECUTE` does NOT exist. Host-cpp runtime directives are `EXECUTABLE` and `CPP_COMPILER_EXECUTE` (command table tools/slang-test/slang-test-main.cpp:6495-6524).
- `targets=` is only legal on `COMPARE_COMPUTE`, `COMPARE_COMPUTE_EX`, `COMPARE_RENDER_COMPUTE` (test-target-util.cpp:45-49) — INTERPRET/diagnostic/reflection tests can never carry it, so any "must have a runtime test" gate should match the directive FAMILY, not the literal string `//TEST:COMPARE_COMPUTE(targets=all`.
- The subtractive escape `targets=all-XX-YY` (e.g. `all-vk-cuda`) is already implemented (test-target-util.cpp:148-167); separator between targets is `+` (e.g. `cpu+vk`), never commas — commas split test options.
- Only 2,366 of 5,957 non-generated tests/**/*.slang files contain any runtime directive (COMPARE_COMPUTE*/INTERPRET/EXECUTABLE/CPP_COMPILER_EXECUTE) — a runtime-test gate must match PR-added files only (`git diff --diff-filter=A`), else ~60% of the tree fails.
- Rollout idiom for new CI gates in shader-slang/slang: advisory first, then promote into `check-ci`'s `needs` (test-falcor precedent in ci.yml); changed-file diff pattern lives in ci.yml:11-40, label-gate idiom is mheap/github-action-required-labels in check-pr-label.yml.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797642571412-slang-test-runtime-test-gate-design-facts-execute-.md`_
