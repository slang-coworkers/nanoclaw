---
type: triage
---

# Triage: shader-slang/slang#14958 — Install NVRTC on nogpu tier CI runners to validate emitted CUDA code
Date: 2026-12-09 | enhancement (CI/infra) | Severity: medium | Priority: P2 | Component: CI

## What's broken / being requested
The `nogpu` CI tier (GitHub-hosted ubuntu-24.04, ubuntu-24.04-arm, macos-latest, windows-11-vs2026-arm) has no NVRTC. PR #14945 (OPEN, jkwak-work) makes slang-test add `-validate-with-downstream-compiler` to CUDA SIMPLE tests expecting exit 0 — NVRTC compiles the emitted CUDA. Without NVRTC on nogpu runners the option is silently not added, so `-cpu` jobs check only output text; NVRTC-rejectable-but-text-matching CUDA goes unnoticed. Tasks: (1) install CUDA toolkit/NVRTC on nogpu runners, (2) add `nvrtc` to check-supported-apis required backends for nogpu, (3) remove the "no nogpu runner has it" comment.

## Codebase digest (file:line pointers)
- `.github/actions/check-supported-apis/action.yml:124-153` — nogpu branch: requires `genericcpp:cpu` + `llvm:llvm` via API check, then backend list (glslang, spirv-dis, spirv-opt + per-OS additions); the comment to remove is at :136 ("nvrtc ... are on no nogpu runner").
- GPU-tier branches that DO require nvrtc: action.yml:155 (windows GPU), :184 (linux GPU container) — pattern to copy: `check_backend_and_api_support` requires backend+API, but for nogpu just add `nvrtc` to `nogpu_backends` (backend-only check, no CUDA API runtime needed).
- `.github/workflows/ci.yml:609-723` — the nogpu cpu jobs and their GitHub-hosted `runs-on` labels.
- `.github/workflows/ci-slang-test.yml:92-98` — check-supported-apis invocation per job.
- NVRTC detection: `source/compiler-core/slang-nvrtc-compiler.cpp` — runtime dlopen of libnvrtc.so / nvrtc64_*.dll + nvrtc-builtins64; no GPU/driver needed. Slang discovers it via the downstream-compiler path; slang-test prints it in "Supported backends:".
- Dependency: PR #14945 (open) adds the `-validate-with-downstream-compiler` slang-test plumbing; this issue's validation only lights up after that merges.

## Candidate approaches
### Approach A: install NVRTC in-workflow for nogpu jobs (recommended)
- Where: new composite action (e.g. `.github/actions/install-nvrtc/`) invoked from ci-slang-test.yml / common-test-setup for nogpu linux+windows jobs; edit action.yml nogpu branch to add `nvrtc` to nogpu_backends and drop the :136 comment.
- Behaviour delta: -cpu jobs install cuda-nvrtc (apt from NVIDIA network repo on ubuntu x86_64/arm64; on Windows the toolkit or extracted redist) before check-supported-apis; missing NVRTC then fails the job.
- Tradeoffs: adds install time to every -cpu job (measure, per issue Notes); version pinning needed; macOS excluded (CUDA dropped macOS — the macos branch of the action stays nvrtc-free, and macos jobs are not gpu-tier=nogpu).
- Risk: low-moderate; network-repo flakiness on CI, keep install minimal (nvrtc + builtins only, not full toolkit).
### Approach B: dedicated NVRTC-validation job instead of all nogpu tiers
- Where: one linux job on a CUDA container image (like linux-gpu-ci.Dockerfile minus GPU) running CUDA SIMPLE tests with validation.
- Behaviour delta: validation runs once per PR, not on every nogpu job.
- Tradeoffs: much cheaper; but diverges from the issue's stated task (author explicitly wants NVRTC on the nogpu tier so check-supported-apis enforces it everywhere) and leaves per-tier CUDA text-check drift unguarded.
- Risk: low; but may not satisfy the maintainer's intent.

## Recommended path
Approach A, scoped to linux+windows nogpu jobs, NVRTC redist packages only. BUT: this change lives entirely under `.github/` — the bot identity cannot push workflow/action files (no App `workflows` permission), so it is maintainer-driven. jkwak-work self-assigned; the bot chain should not open a PR. Offer analysis support only.

## Sources
- Shared wiki: ci-build-tooling (bot can't push .github/**), slang-backends-cuda-cpp (GPU CI uses CUDA 13.0.1), learning 1787351942939 (nvrtc absent on cpu runners breaks -target ptx diagnostics tests).
- PR #14945 open: "Validate CUDA SIMPLE tests with NVRTC in slang-test by default".
