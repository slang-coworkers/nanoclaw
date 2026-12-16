---
type: triage
title: "Triage: shader-slang/slang#15225 — weekly CMake Options CPack step fails matrix-wide"
description: Evidence dossier for the CPack/generators install-rule failure; mechanism verified in-tree at 0585a5665, CI anchors run 49664118298.
---

# Triage: shader-slang/slang#15225 — Weekly CMake Options: new CPack step fails across the whole matrix

Date: 2026-12-16 | Category: bug | Severity: high | Priority: P1 (whole matrix red, install verification masked) | Component: CI / CMake packaging

## What's broken

#15212 ("Run CPack in the weekly CMake options builds", merged 12-15 18:10Z, 9878bdd7d0) added
"Package Slang with CPack" to weekly-cmake-options-build(-container).yml. First run with the step
(run 49664118298, workflow_dispatch, master 9be4078b0a, 12-15 22:32Z — dispatched for #14400) fails
at that step in EVERY job that builds+packages. NOT a regression: first-ever CPack run in this
workflow; the install rules it trips on are pre-existing and latent (plain `cmake --install` skips
EXCLUDE_FROM_ALL components; CPack packages all components).

## Evidence (verified 01:07–01:10Z)

- 337/337 completed failures all die at "Package Slang with CPack"; 54 green = 12 setup + 42
  SHOULD_BUILD=false build skips; zero jobs completed the CPack step. All 12 legs affected
  (linux/linux-aarch64/macos/windows-vs2022/vs2026/aarch64 × debug/release).
- linux-debug job 152970518405 (MONOLITHIC=ON): `file INSTALL cannot find
  "/__w/slang/slang/build/generators/Debug/bin/slang-core-module-cache": No such file or directory`
  at build/tools/cmake_install.cmake:317, during "Install component: generators".
- Missing artifact varies by leg (rule ordering + what each config built):
  - slang-core-module-cache — jobs 152970518405 (linux-debug), 152970491423 (win-aarch64-rel, .exe)
  - slang-generate-monolithic-standard-module-library(.exe) — 152970492475 (vs2026-rel), 152970528547 (linux-aarch64-debug)
  - libslang-glsl-module-2026.24.1.dylib — 152970541179 (macos-release, SLANG_ENABLE_SLANGC with
    -DSLANG_ENABLE_GFX=OFF), at source/slang-glsl-module/cmake_install.cmake:50, component
    Unspecified — this one would ALSO break a plain `cmake --install` in that config.
- Downstream steps "Install Slang and verify find_package" + "Verify monolithic library import at
  runtime" are skipped in every failing job → the matrix's install verification is inoperative.

## Mechanism (verified in-tree at 0585a5665)

- `generator()` (tools/CMakeLists.txt:19-57): each generator target is EXCLUDE_FROM_ALL (build) +
  unconditional `INSTALL_COMPONENT generators` → `install(TARGETS ... COMPONENT generators
  EXCLUDE_FROM_ALL)` (cmake/SlangTarget.cmake:747-760).
- Default `cmake --build` only builds generators something depends on. `slang-core-module-cache`
  is pulled in only by `generate_core_module_cache`, which exists only
  `if(NOT SLANG_EMBED_CORE_MODULE AND SLANG_LIB_TYPE STREQUAL "SHARED")`
  (source/slang/CMakeLists.txt:420-449). EMBED=ON default → binary never built, rule remains.
- Instructive contrast: the cache-FILE rule (source/slang/CMakeLists.txt:460-465) is inside that
  guard (correctly scoped); the BINARY's rule (generic generator machinery) is not.
- slang-glsl-module (source/slang-glsl-module/CMakeLists.txt:12-29): MODULE, EXCLUDE_FROM_ALL,
  plain `INSTALL` (default component) — unbuilt when nothing depends on it (SLANG_ENABLE_GFX=OFF).
- Windows errno text reads "File exists." instead of "No such file or directory" — cite verbatim,
  do not interpret.

## Candidate approaches (issue body presents both; maintainer's call)

A. Build the artifacts (all-generators before CPack) — rules untouched, larger CI cost.
B. Scope install rules to what each config builds (mirror the :460-465 guard pattern; guard the
   glsl-module install) — smaller packages, rules/build consistent.
Deciding question: are shipped CPack packages meant to contain the generator binaries?

## Related

- #15161 (same family: unconditional install rule → artifact never produced; gfx.slang/slang.slang
  in release legs; fixed by #15206, merged 12-15 15:35Z) — distinct rules/artifacts, cross-ref'd.
- #14400 chain: this failure is why the dispatched run cannot verify #14417; follow-up posted on
  #14400 (comment 7752299780, PATCHed in place 12-16 ~01:20Z).

## Local repro (CONFIRMED 2026-12-16 01:40Z, top-of-tree 0585a5665)

Fresh configure (preset default + `-DSLANG_ENABLE_DXIL=OFF` box-specific; CI flags
`SLANG_SLANG_LLVM_FLAVOR=DISABLE SLANG_USE_SCCACHE=OFF`), full default Release build
(1558/1558 targets), then `cpack --config build/CPackConfig.cmake -C Release -G ZIP`:
fails at "Install component: generators" with BOTH missing binaries —
`slang-generate-monolithic-standard-module-library` (tools/cmake_install.cmake:247) and
`slang-core-module-cache` (:335); Unspecified + debug-info components installed fine.
generators/Release/bin holds only the 7 generators the default build needed. The DEFAULT
build fails — no option-matrix entry required. Tree at /tmp/cpack-repro (logs
/tmp/cpack-repro-{configure,build,cpack}.log).

## Sources

- Local tree 0585a5665 (files cited above); job logs 152970518405/152970491423/152970492475/
  152970528547/152970541179; failed-jobs sweep saved at ~/tmp14400/failed-jobs.jsonl (337 rows).
- PR #15212 files: only the two weekly-cmake-options-build(-container).yml workflows.
