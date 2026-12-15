---
type: triage
---
# Triage: shader-slang/slang#15097 — Upgrade the Vulkan SDK on the Windows self-hosted runners to 1.4.335.0 or newer
Date: 2026-12-12 | CI Improvement / infra (not a compiler bug) | Severity: low | P2 | Component: CI

## What's broken / being requested
Windows self-hosted GCP-T4 runners carry Vulkan SDK 1.4.321.1; its SPIRV-Tools validator
rejects `DebugGlobalVariable` whose variable operand is `OpConstantComposite` (relaxed by
SPIRV-Tools `0dd1386d`, first in v2025.5; SDK >=1.4.335.0 has it). Two glsl debug-info test
lanes are therefore suppressed in `tests/expected-failure-github.txt:22-23`:
- tests/bugs/14321-struct-static-const-force-inline-uniform-arg.slang.4 (glsl)
- tests/llvm/jit-teardown-debug-info.slang (glsl)
Ask: (1) upgrade Windows runners to >=1.4.335.0 (prefer 1.4.350.0 = Linux pin),
(2) remove the two entries, (3) confirm via Windows t4 release jobs (debug layers on).

## Repro
Windows-only, env-specific (old SDK + `VK_LAYER_KHRONOS_validation`): the release T4 jobs run
with `-enable-debug-layers true` (ci-slang-test.yml:169, release config only) and the layer
rejects the module with VUID-VkShaderModuleCreateInfo-pCode-08737. NOT reproducible locally
(Linux container, different SDK); Linux runners on 1.4.350.0 already pass — no `reproduced` label applied.

## Codebase digest (file:line pointers)
- entries added together in a9bedbea0 (#15054, related #15080); their VUID-08737 rationale
  comment was deleted by 7109e585f (#15094), leaving them orphaned — removal PR should restore
  a one-line comment citing #15097 for archaeology.
- Load/mask mechanism: tools/slang-test/options.cpp:605-641 loads the list;
  tools/slang-test/test-reporter.cpp:1080-1085 is the ONLY transform: Fail+listed -> ExpectedFail.
  Pass is never touched; no "unexpected pass" check exists. So removing entries for tests that
  pass is a CI no-op — but removing BEFORE the SDK upgrade unmasks real failures on old runners
  (CI goes red). Strict ordering: upgrade first, then remove.
- No repo mechanism controls the Windows runner SDK: no workflow installs it;
  .github/actions/check-supported-apis/action.yml:167-180 only verifies presence.
  Linux's 1.4.350.0 pin: docker/linux-gpu-ci.Dockerfile:65-82 (Lunarg tarball, sha256-pinned).
- Windows T4 slang-test jobs: ci.yml:826-836, :849-859 (debug/release CL x86_64, GCP-T4).
- These two lines are the ONLY SDK/spirv-val-sensitive entries in any tests/expected-failure-*.txt;
  the wgpu block (lines 16-21) is a different VVL issue blocked on Tint/Dawn (#8145/#8379).

## Candidate approaches
### Approach A: out-of-band runner image upgrade + follow-up 2-line cleanup PR (recommended)
- Where: runner machine state (operator/infra) + tests/expected-failure-github.txt:22-23
- Behaviour delta: runners get SDK 1.4.350.0; the two lanes flip ExpectedFail->Pass; entries deleted.
- Tradeoffs: matches the current ops model (repo is check-only for Windows SDK; precedent #9603,
  #8070 closed after out-of-band upgrades); no workflow changes. Risk: version drift recurs silently.
### Approach B: repo-side pinned Windows SDK install step for T4 jobs
- Where: ci-slang-test.yml or a new action, mirroring docker/linux-gpu-ci.Dockerfile:65-82
- Behaviour delta: jobs install Lunarg Windows SDK 1.4.350.0 every run (or bake into image).
- Tradeoffs: makes the version repo-visible and drift-proof; but deviates from the preinstalled/
  check-only self-hosted model, adds per-run install time, needs idempotence on persistent runners.
- Risk: maintainer may reject as unwanted workflow churn; larger blast radius than the ask needs.
### Approach C: upgrade-only, leave stale entries
- Rejected: stale entries silently mask future regressions (Fail->ExpectedFail never re-fails a
  passing test, but keeps hiding real breaks of these debug-info lanes). Pure maintenance debt.

## Recommended path
A. Operator upgrades the Windows GCP-T4 runner image SDK to 1.4.350.0 (match the Linux pin).
Then one fixer PR: delete tests/expected-failure-github.txt:22-23 (+ one-line comment citing
#15097). Re-prod command: run the Windows t4 release slang-test jobs (debug layers on) and
confirm both lanes pass and nothing NEW fails (a newer validator is also stricter — any new
VUID must first be checked against the embedded spirv-tools via SLANG_RUN_SPIRV_VALIDATION=1
before being called a regression). Size: ~3 changed lines. Sequencing is the whole risk:
never remove the entries before the upgrade lands.

## Sources
- Local: expected-failure-github.txt (23 lines), git a9bedbea0/d06b22278/7109e585f, options.cpp:605,
  test-reporter.cpp:1080, ci.yml:826-870, ci-slang-test.yml:145-169, check-supported-apis:167-180, linux-gpu-ci.Dockerfile:65-82.
- DeepWiki: Windows runner SDK is machine state; repo verifies availability only; no Windows pin.
- Related: #15080 (tracking, 4 of 6 fixed by #15082/#15094), #8145 (closed; wgpu VVL block, separate).
- Shared wiki: spirv-validation concept + expected-failure-list semantics learning (stale entry
  never re-fails a passing test; only masks).
