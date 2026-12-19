---
type: triage
---

# Triage: shader-slang/slang#15323 — Require at least one runtime test on new test files
Date: 2026-12-19 | Category: feature-request (process/policy + CI gate) | Severity: low | Priority: P2 | Component: CI

## What's being requested
Maintainer (jkwak-work) wants: (1) LLM/AI instructions updated so new test files under `tests/`
must carry at least one runtime test line `//TEST:COMPARE_COMPUTE(targets=all...)` (or a host-cpp
runtime test); (2) a new CI workflow gate blocking PRs that add test files without such a line,
skippable via a (new) label like `allow-partial-test`. Exception mechanism details deferred to a
team meeting. No fix request (`bot-fix` label / `@nv-slang-bot fix`) present as of triage.

## Verified facts (facts, not hypotheses)
1. **`//TEST:EXECUTE` does not exist.** Command table `tools/slang-test/slang-test-main.cpp:6495-6524`
   has no `EXECUTE`; host-cpp runtime directives are `EXECUTABLE` (→ `runExecutableTest`, :6523) and
   `CPP_COMPILER_EXECUTE` (:6515). The issue's proposed spelling must be corrected.
2. **`targets=` is only legal on `COMPARE_COMPUTE`, `COMPARE_COMPUTE_EX`, `COMPARE_RENDER_COMPUTE`**
   — `isTargetsOptionSupportedByCommand`, `tools/slang-test/test-target-util.cpp:45-49`; error at
   `slang-test-main.cpp:758`. So the literal rule "all new tests must have
   `//TEST:COMPARE_COMPUTE(targets=all`" cannot be satisfied by INTERPRET-only, diagnostic
   (`DIAGNOSTIC_TEST`/SIMPLE diag), reflection, or compile-only tests → the gate needs either a
   runtime-directive *family* or a working exception label.
3. **The subtractive escape hatch already works**: `targets=all-XX-YY` (e.g. `all-vk-cuda`) is
   implemented today — `parseTestTargets`, `test-target-util.cpp:106-183` (subtraction at :148-167).
   Separator is `+` (e.g. `targets=cpu+vk`), NOT commas. Canonical docs: `tools/slang-test/README.md:205-244`.
4. **~60% of existing test files have no runtime directive at all**: 2,366 of 5,957 non-generated
   `.slang` files under `tests/` contain any of COMPARE_COMPUTE / INTERPRET / EXECUTABLE /
   CPP_COMPILER_EXECUTE (rg count, 2026-12-19). A gate matching "new files only" (added in the PR)
   is mandatory; any all-files gate would red-flag ~3,600 existing files.
5. **Bot cannot push `.github/workflows/*`** (no `workflows` permission). Step 1 doc edits
   (CLAUDE.md, AGENTS.md, `.github/copilot-instructions.md`) are pushable; the step-2 workflow file
   is not — the YAML sketch must be applied by a human.
6. Existing CI idioms to copy: label gate `mheap/github-action-required-labels@v5`
   (`.github/workflows/check-pr-label.yml:4,13-19`); changed-file diff `git diff --name-only
   BASE...HEAD` (`.github/workflows/ci.yml:11-40`, also `ci-slang-sanitizer.yml:85-98`);
   content-validation precedent `check-generated-tests.yml`. Rollout pattern: run advisory first,
   then promote into `check-ci`'s `needs` (per DeepWiki; e.g. test-falcor comment in ci.yml).
7. Instruction-doc homes: `CLAUDE.md:308` (`### Testing`) and `:324` ("Writing Tests Without GPU",
   canonical per CLAUDE.md:16), mirrors at `.github/copilot-instructions.md:144` and
   `AGENTS.md:165` (`## Testing Guidelines`). `.claude/agents/test-coverage-reviewer.md` could also
   enforce at review time.
8. Shared-knowledge caveat: on GH-hosted runners, `targets=all` legs beyond cpu/llvm (and dx on
   Windows) are ignored; full leg coverage (incl. metal) only in nightly coverage-macos. Green PR
   CI ≠ all `targets=all` legs pass. GPU-requiring tests are silenced via layered
   `-expected-failure-list` files (`expected-failure-no-gpu.txt` etc.) in ci-slang-test.yml.

## Candidate approaches
### Approach A: Docs-only (step 1 of the issue, standalone)
- Where: `CLAUDE.md:324` block + mirrors (copilot-instructions.md:144, AGENTS.md:165).
- Behaviour delta: LLM-authored PRs and human readers see the rule; no enforcement.
- Tradeoffs: zero risk, ~20 lines; matches the maintainer's own "first step".
- Risk: none; but no mechanical enforcement (bots that don't read CLAUDE.md bypass it).

### Approach B: CI gate over PR-added test files (step 2, as requested)
- Where: new `.github/workflows/check-runtime-test.yml` modeled on `ci.yml:11-40` filter job +
  `check-generated-tests.yml` shape; label skip via `check-pr-label.yml` idiom.
- Behaviour delta: PRs that ADD files under `tests/**` (excluding `tests/generated/`, which is
  generator-checked already) fail unless each added file contains a runtime directive line;
  `allow-partial-test` label (or maintainer-decided mechanism) skips the job.
- Tradeoffs: mechanical enforcement, grandfathering by construction (diff-based), cheap (no build,
  ubuntu-latest, seconds); false-positive risk for legitimately compile-only/diagnostic new tests →
  needs the label from day one, advisory-first rollout before adding to `check-ci` `needs`.
- Risk: exception mechanism still undecided in the meeting → gate text/label name may change;
  bot-unpushable workflow file.
- Variant B': keep the YAML a 10-line shim and put the checking logic in a small script
  (e.g. `extras/check-runtime-tests.py`) — testable, and the workflow file diff stays minimal.

### Approach C: Enforce inside slang-test itself (new option, e.g. `-require-runtime-test`)
- Where: `tools/slang-test/` (options.cpp + _gatherTestsForFile).
- Behaviour delta: same rule enforced by the test runner.
- Tradeoffs: heavyweight C++ change, wrong layer (gate concerns PR diffs, not the runner); the
  runner has no notion of "files added by this PR".
- Risk: scope creep. Ruled out by that constraint.

## Recommended path
Mechanism: there is no enforcement point today — nothing tells PR authors (human or LLM) that new
test files must contain a runtime test; the rule exists only in this issue. Fix both named points:
the rule text where LLMs read it (Approach A) and a diff-based CI gate (Approach B, B' shape).
Step 1 is actionable immediately on a fix request (bot-pushable, ~20 lines, corrected spellings:
`EXECUTABLE`/`CPP_COMPILER_EXECUTE` for host-cpp, note that INTERPRET-only or diagnostic tests
use the exception path). Step 2 needs the meeting's exception-mechanism decision; the workflow
YAML sketch goes in the triage comment for a human to apply (bot-unpushable).
Size: Step 1 ≈ 20-30 doc lines (single PR). Step 2 ≈ 40 lines workflow + ~60-line script, one PR,
but human-applied. No stack needed.

## Open decisions for the maintainer (parked)
1. Exception mechanism + label name (`allow-partial-test`?) — explicitly deferred to a meeting.
2. Gate matching: literal `//TEST:COMPARE_COMPUTE(targets=all` prefix only (as the issue's "in
   short words" says) vs the runtime-directive family (COMPARE_COMPUTE/COMPARE_COMPUTE_EX/
   COMPARE_RENDER_COMPUTE with targets=, INTERPRET, EXECUTABLE, CPP_COMPILER_EXECUTE). Family
   recommended — the literal form can't be satisfied by valid host-cpp and INTERPRET tests.
3. Correct `//TEST:EXECUTE` → `EXECUTABLE` / `CPP_COMPILER_EXECUTE` in the rule text.

## Sources
- Local: tools/slang-test/slang-test-main.cpp:6495-6524, 758; test-target-util.cpp:45-49, 106-183;
  README.md:205-244; CLAUDE.md:16,308,324; .github/copilot-instructions.md:144; AGENTS.md:165;
  .github/workflows/{check-pr-label.yml,ci.yml:11-40,check-generated-tests.yml,ci-slang-test.yml}.
- DeepWiki Q&A (2): runtime-vs-compile classification of directives; existing gate/rollout idioms
  (check-ci aggregate, advisory-first; no existing changed-file content gate; no grandfathering
  baseline mechanism).
- Shared wiki: targets=all leg coverage (1795942625003), expected-failure layering (1780769170873,
  1780769333040), workflows-perm trap (1780769333040).
- Related, not duplicate: #14673 (increase runtime coverage of existing tests — sibling effort);
  #11790 (single-feature runtime test ask).
