---
type: triage
title: "Triage: shader-slang/slang#14823 — Update the Tint binary (slang-tint) and publish it for more platforms"
---
# Triage: shader-slang/slang#14823 — Update the Tint binary (slang-tint) and publish it for more platforms
Date: 2026-12-02 | Category: feature-request (infra/tooling) | Severity: medium | Priority: P2 | Component: CI (build/CI infra + external dawn fork; touches WGSL emit surface)

## What's being requested
The `slang-tint` shared library (Dawn/Tint WGSL validator loaded by
`source/compiler-core/slang-tint-compiler.cpp`) is stale (slang-tint-0 release 2024-10-07, branch
base dawn ~2024-09-16; upstream google/dawn is at daily tags like v20261201.210833) and published
for Windows x64 only. Ask: rebase the `slang-tint` branch of shader-slang/dawn, build/publish
assets for Win x64/arm64, Linux x64/aarch64, macOS arm64 (release e.g. `slang-tint-1`), wire
`SLANG_SLANG_TINT_BINARY_URL` per platform, and require `tint` in the `nogpu` CI check.
Filed by jkwak-work (MEMBER); body explicitly asks for a human owner of the cross-repo work.

## Verified state (facts)
- `CMakeLists.txt:532-544` sets `SLANG_SLANG_TINT_BINARY_URL` only for Windows+x86_64; tag
  `slang-tint-0`, asset `slang-tint-windows-x64.zip`. Fetch is `IGNORE_FAILURE`
  (`CMakeLists.txt:716-722`, `cmake/FetchedSharedLibrary.cmake` — silent skip on any failure).
- `source/compiler-core/slang-tint-compiler.cpp:45-83` dlopens the lib and resolves
  `tint_compile`/`tint_free_result` (ABI header `external/slang-tint-headers/slang-tint.h:20-21`).
  No version string exposed (`slang-tint-compiler.cpp:150-155`) — can't pin/diagnose Tint version.
- Missing lib → backend simply unavailable: tests needing tint are SKIPPED, not failed
  (`tools/slang-test/slang-test-main.cpp:8110-8137, 6950-6953`).
- `.github/actions/common-test-setup/action.yml:87-89,147-153`: `nogpu` requires only
  `cpu`+`llvm`; tint required nowhere, so Linux/macOS gaps never fail CI.
- 41 test files target `-target wgsl-spirv(-asm)` (24 tests/wgsl/, 7 metal/, 8 unsized-buffers/,
  cross-compile, bugs) — they only execute on the Windows-x64 leg today. Several rows are
  disabled BECAUSE of the stale Tint (workgroup-uniform-load-atomic, wave-get-num-waves, int64).
- Fork state: `slang-tint` branch tip 9255f960 (2024-10-04, "Add slang-tint") = thin C-API wrapper
  (4 files incl. `src/slang-tint/slang-tint.cpp`) on a ~2024-09-16 dawn base; fork CI builds Dawn
  on 3 OSes but publishes no release assets. Only release ever: slang-tint-0 (1 asset).
- DeepWiki confirms: no documented procedure to build/version/publish slang-tint exists in-repo.

## Candidate approaches
### Approach A: Full refresh (issue's plan) — cross-repo + in-repo
- Where: dawn fork `slang-tint` branch (rebase), new fork release workflow, `CMakeLists.txt:532-544`,
  `.github/actions/common-test-setup/action.yml:147-151`.
- Behaviour delta: tint backend available on all 5 platforms; WGSL validated against current Tint;
  disabled tint-blocked test rows re-enabled; tint becomes a required nogpu backend.
- Tradeoffs: closes the coverage gap and unblocks #13861/#13967-class staleness bugs; risks an
  initial red wave (2 years of Tint strictness changes vs WGSL emit), dawn-rebase effort, and
  CI coupling to release-asset availability (an IGNORE_FAILURE fetch degrades silently to skips).
- Risk: medium — validation diffs are expected and are partially the point; needs a sweep.
### Approach B: In-repo-only alternative validator (naga/wgpu) on non-Windows
- Where: slang-test validation hook (as explored on this fleet: pip webgpu/naga backend=null).
- Behaviour delta: WGSL validated on Linux/macOS, but by naga, not Tint — divergent semantics and
  blind spots (f16, subgroups, uniformity, i64 differ); does not fix Tint staleness on Windows.
- Tradeoffs: no cross-repo work, but validates against the wrong gate (Chrome ships Tint, not naga).
- Risk: medium — false pass/fail signal vs the real-world validator.
### Approach C: Deprecate the tint pass-through (validate WGSL only via wgpu lane)
- Behaviour delta: less coverage, opposite of the issue's goal. Ruled out: WGSL is an active target
  and the single constraint (a human owner for the fork work) is all that blocks Approach A.

## Recommended path
Approach A, decomposed by ownership:
1. Human-owned (the issue's actual ask): owner for dawn-side work — rebase `slang-tint` on recent
   google/dawn, add a multi-platform build+publish workflow (Win x64/arm64, Linux x64/aarch64,
   macOS arm64), cut release `slang-tint-1`. Requires write/release perms on shader-slang/dawn.
2. Bot-actionable once assets exist (needs operator go-ahead for a fixer chain): extend the CMake
   URL ladder (`CMakeLists.txt:532-544`) per platform; add tint to nogpu required backends
   (`action.yml`); re-enable the tint-staleness-disabled test rows; run the full WGSL suite
   (41 files) against the new Tint and fix/record validation diffs.
Not bot-actionable now: CMake URLs without published assets are dead code (IGNORE_FAILURE fetch
silently degrades to skips), and release publishing is outside triage's surface.

## Sources
- Local code digest (CMake/fetch/load/test-gate file:line), see above.
- shader-slang/dawn branch/release/workflow inspection (gh API, 2026-12-02); google/dawn latest tag v20261201.210833.
- DeepWiki: WGSL validation flow (validate-with-downstream-compiler → Tint; absent backend ⇒ warned skip).
- Shared wiki: concepts slang-backends-wgsl-matrix-and-validation.md, slang-tooling-build-runtime-libs.md
  (FetchedSharedLibrary/GitHubRelease.cmake precedent; naga-vs-tint blind spots).
- Related issues: #13861 (staleness symptom: chromium_experimental_resource_table), #13967 (Dawn
  update for -wgpu lane). No duplicate.
