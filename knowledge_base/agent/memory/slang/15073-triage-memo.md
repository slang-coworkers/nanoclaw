---
type: triage
---
# Triage: shader-slang/slang#15073 — Build and test universal macOS binaries for all four macOS variants
Date: 2026-12-11 | Category: enhancement (CI infrastructure) | Severity: low | Priority: P3 | Component: CI
Labels/Issue Type: author-set (`CI Improvement`, `Test Coverage`, type `Testing`) — do not touch.

## What's being requested
Make all four macOS CI variants build/test a universal binary (`arm64;x86_64`) AND keep `(llvm)` test coverage by adding six more LLVM prebuilt cache variants. The issue self-declares a blocker: LLVM-prebuilt cache storage must be increased first (an infra action, not a repo PR). Until then, keep the interim state.

## Facts (verified 2026-12-11, master 292c93864)
- **"Current state" reconciliation:** master has NO universal macOS CI job. Jobs today: `build-macos-{debug,release}-clang-aarch64` (ci.yml:233-259, macos-latest, arm64, build-llvm default true) and `build-macos-27-release-clang-aarch64` (ci.yml:264-278, xcode-27 runner, arm64, build-llvm:false, artifact suffix `-macos-27`; exists to exercise the macOS-27 DXC source build, cf. #13077). No `debug-macos-27`, no `CMAKE_OSX_ARCHITECTURES` anywhere in CI. The issue's "Current state" describes **open PR #15074** (same author, jkwak-work): adds 2 universal macOS-27 builds (build-llvm:false) + 2 temporary x86_64-only macos-latest builds, all in check-ci, via a new `architectures` input to ci-slang-build.yml. #15073 is the follow-up after #15074 merges.
- **LLVM prebuilt store = GCS bucket, not GitHub's 10 GB actions cache**: `gs://slang-ci-cache/llvm-prebuilts/`, key `llvm-{os}-{compiler}-{platform}-{recipe-hash}[-toolset]` (setup-llvm-from-gcs/action.yml:42,101). Recipe hash = `hashFiles('external/build-llvm.sh','external/llvm-*.patch')` (common-setup/action.yml:134). Any edit to build-llvm.sh moves every key.
- **Live bucket (2026-12-11):** 21 tarballs, 4.78 GB total, 175-250 MB each. macOS has ONLY `llvm-macos-clang-aarch64-*` (3 retained recipe hashes). No macos-x86_64 tarball. So "the cache holds only the {release,debug}-macos-aarch64 variants" = only the macos-latest aarch64 jobs consume prebuilts today; the key format has NO release/debug dimension (six job variants → 3 new keys, not 6 objects).
- **build-llvm.sh** builds host-arch LLVM (llvmorg-21.1.2, targets X86;ARM;AArch64) — no arch selection; accepts extra CMake args verbatim after `--` (external/build-llvm.sh:89-93,156). So per-arch AND universal (`-DCMAKE_OSX_ARCHITECTURES=arm64;x86_64`) prebuilts are both reachable with a small script change. Corroborates the issue's "Problem": a host-arch prebuilt cannot link the x86_64 slice of a universal build.
- **Seeding:** `sccache-populate.yml:53-60` enumerates the 5 prebuilt configs (one macOS: clang/aarch64/macos-latest); adding variants = edit this list. "Upload LLVM to GCS" publishes only on master-ref cold builds (setup-llvm-from-gcs/action.yml:98). Known trap: past reseed runs published only linux tarballs (macOS smoke test fails); probe the bucket before assuming coverage. macOS LLVM cold builds measured 94-99 min vs the 120-min job ceiling → seed via sccache-populate, not CI cold builds.
- **Toolchain skew precedent:** Windows ARM64 uses a `toolset` suffix in the key (common-setup/action.yml:137, sccache-populate.yml:59). Xcode-27 jobs (different toolchain than macos-latest) may need the same treatment, i.e. `macos-27` distinction in the key.
- **Tests:** macOS test jobs are `test-macos-{debug,release}-clang-aarch64` (+ `-rhi`), gpu-tier metal (ci.yml:639-684); `(llvm)` tests run only in nogpu tiers (ci-slang-test.yml:182,199). No test job consumes the `-macos-27` build artifact today (build-only; it only appears in `check-ci.needs`, ci.yml:~988). "Build AND test" therefore needs new test jobs + x86_64-slice test selection (slang-test on a universal binary runs arm64 by default; x86_64 slice needs explicit `arch -x86_64` invocation or similar).
- **Universal DXC prerequisite:** open PR #13079 (fixes #13077) keeps universal `CMAKE_OSX_ARCHITECTURES` intact through FetchDXC.cmake; without it, universal builds with source-built DXC (default ON on macOS, FetchDXC.cmake:137-147,483-505) can break. #15074's jobs hit the same area.
- GitHub no longer offers Intel macOS hosted runners (macos-14+ are arm64) → the x86_64 slice must be cross-compiled from arm64 runners via CMAKE_OSX_ARCHITECTURES. [knowledge, medium confidence — verify at fix time]

## Candidate approaches
### A: The issue's plan — per-variant LLVM prebuilts (3 new keys)
- Where: ci.yml:233-278 + ci-slang-build.yml (architectures input lands via #15074), sccache-populate.yml:53-60 (+3 configs: macos/x86_64, macos-27/x86_64, macos-27/aarch64), external/build-llvm.sh (arch selection), setup-llvm-from-gcs key (macos-27 distinction or toolset suffix).
- Delta: all four jobs universal with build-llvm:true; `(llvm)` coverage on macOS restored.
- Tradeoffs: needs the storage increase first (the issue's blocker); x86_64 prebuilts must be cross-built from arm64 runners; ~0.55-1.1 GB added to the bucket (3 keys × ~180 MB, more if per-config keys).
- Risk: seeding reliability (macOS publish failures before); key design for Xcode-27 toolchain skew.
### B: Universal LLVM prebuilts (2 new keys: macos, macos-27)
- Where: external/build-llvm.sh (pass `-DCMAKE_OSX_ARCHITECTURES=arm64;x86_64` through the existing `--` passthrough or an explicit flag); sccache-populate.yml (+2 configs); same CI job changes as A.
- Delta: universal jobs keep build-llvm:true against a universal LLVM; only 2 new tarballs (~2× size each) ≈ 0.7 GB.
- Tradeoffs: LLVM build time roughly doubles per arch slice — cold macOS builds were already 94-99 min; universal builds may exceed the 120-min ceiling (mitigate: seed via sccache-populate with a longer/uncapped run, thinner LLVM config, or ninja split).
- Risk: build time; one canary reseed run needed. **Mitigates the storage blocker 3×** (2 objects instead of 6).
### C: Keep the #15074 interim state permanently
- Where: none beyond #15074.
- Delta: x86_64 slice tested without LLVM coverage; no storage dependency.
- Tradeoffs: permanent `(llvm)` coverage loss on macOS x86_64; contradicts the issue's goal. Only a fallback if storage can't be raised.

## Recommended path
**Park.** Both preconditions (merge of #15074; storage increase in gs://slang-ci-cache) are human/infra actions — no fix request exists. When unblocked, recommend **B first** (universal prebuilts — smallest storage ask, keeps coverage, small build-llvm.sh change), falling back to A if the universal LLVM build proves too slow. Size of the repo change either way: ~100-200 lines across 4 files → 2-step stack (step 1: build-llvm.sh + sccache-populate keys + seeding; step 2: CI jobs + test consumers + x86_64-slice test invocation). Repro/acceptance: all four macOS jobs produce fat binaries (`lipo -info`/`file` shows arm64+x86_64), `(llvm)` tests green on macOS, bucket holds the new keys.

## Sources
- Local checkout 292c93864 (2026-12-11); live master ci.yml/ci-slang-build.yml via gh api (unchanged since #14865, 2026-12-04).
- Live GCS listing: storage.googleapis.com/storage/v1/b/slang-ci-cache/o?prefix=llvm-prebuilts/ (21 objects, 4.78 GB).
- DeepWiki Q&A: LLVM prebuilt key format + sccache-populate variant-adding mechanics.
- Shared wiki: concepts/slang-tooling-llvm-target-build.md (cold-build times, reseed gaps, key mechanics); learnings/1791548045410 (hashFiles key); 1790377335548 (#13077 CMake list-escape root cause).
- PR #15074 (interim, open), PR #13079 (universal DXC fix, open), issue #13077 (motivation).
