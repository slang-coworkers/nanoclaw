---
name: khr-validation
license: MIT
description: 'How to set up dependencies, build and validate khr job repositories with recorded evidence: the run-check wrapper, the shared build lease, prepared offline dependencies (Vulkan-Docs npm, VVL, CTS), validation profiles and the pinned-header workaround, and focused gtest/ctest rules. Use for every setup, build and check.'
provides: [test.run]
---

# khr validation

Tools are under `/app/skills/khr-validation/scripts/`, which is read-only. If a helper named here isn't installed in this image, record that check as `infrastructure_error` (missing tool) and carry on with the other work.

## Toolchain (once per job, before any check)

The image carries the CPU-only baseline (`apt-packages.txt`): compilers, CMake/Ninja, Python, asciidoctor/AsciiDoc, JRE and jing, xsltproc, `ag`, `rg` (for Vulkan-Docs' `config/CI/check_writing.py`), the Vulkan loader.

The pinned overlay comes from `requirements-toolchain.txt`: clang-format 22.1.x, pyparsing 3.3.2, beautifulsoup4. Install it offline into the job's dependency root, through the wrapper:

```
python3 /app/skills/khr-validation/scripts/run_check.py --job /workspace/agent/jobs/<job> --kind setup \
  --name toolchain --repository /workspace/agent/jobs/<job>/repos/<any> -- \
  python3 /app/skills/khr-validation/scripts/setup_toolchain.py --job /workspace/agent/jobs/<job>
```

- Then put its `bin` first on `PATH`, using the printed `source …/toolchain.env`, in every later command that needs `clang-format` or the pinned Python.
- The overlay installs only from the read-only wheel cache, never from the network. A missing cache or a failed install is `infrastructure_error`.
- `toolchain.json` records the exact tool versions. Cite it when a check depends on a tool version.

## Every setup and check goes through the wrapper

```
python3 /app/skills/khr-validation/scripts/run_check.py \
  --job /workspace/agent/jobs/<job> --kind validation --name xml-consistency \
  --repository /workspace/agent/jobs/<job>/repos/vulkan-docs -- \
  python3 scripts/xml_consistency.py
```

- Use the wrapper for every dependency-setup attempt, generator, build and validation command. Don't run a check directly and then rerun it through the wrapper just to create a record.
- Setup runs use `--kind setup`; real checks use `--kind validation`. `--repository` is the exact affected worktree root.
- Retries of the same logical check reuse the same stable `--name`. Never add `final`, `fixed`, `retry` or `attempt` suffixes.
- While it runs, the wrapper holds `<job>/.khr-validation/activity.lock` (a shared lock), from before any build or GPU lease wait until its record is written. khr-intake's stalled-job watchdog reads that lock: a job with a check in progress is never resumed or given up. Never create, remove or hold that file yourself.
- Copy the printed `checkId` into the matching `tests[]` entry of your report. The finish step reconciles the command, result, failure category and exit code from the wrapper's evidence log, and that log is authoritative.

## Per repository: discover, then validate

1. Discover the current workflow from the pinned checkout: contributor and build docs, CI configuration, dependency manifests and lockfiles. Prefer the commands existing CI uses. A remembered command, or one that worked in another checkout, is only a hint.
2. Reuse a compatible installed tool or package when its imports and version work. Don't reinstall working dependencies just for isolation.
3. If setup is needed, follow the offline invariant: only declared dependencies, one recorded deterministic attempt, under `$KHR_DEPENDENCY_ROOT`, never `sudo`.
4. If package access is denied or no compatible dependency exists, record it as `infrastructure_error`. Don't retry repeatedly or substitute another source, and continue with the other checks.

## Build lease (native compilation)

- Mark every native compilation with `--resource build`. That includes `vvl_offline_deps.py`, CMake, Ninja and Make builds, Vulkan-Loader builds, and configure commands that compile dependencies.
- The lease allows one heavy build at a time across all jobs. A waiting build doesn't use up its command timeout.
- Wait in the same execution session and never launch a duplicate build. Keep downloads, lightweight checks and inference outside the lease.
- Use `$KHR_BUILD_JOBS` for explicit width (`ninja -j $KHR_BUILD_JOBS`), or omit CMake `--parallel` to use `CMAKE_BUILD_PARALLEL_LEVEL`. Never choose your own width.
- Dependency setup and compilation can be silent for many minutes. Allow up to 30 minutes for setup and 30 for compilation unless the command itself errors. Never send Ctrl-C, cancel, or declare a quiet command failed.

## Prepared dependencies

Read `dependency-inventory.json` for every configured repository. "Ready" means the sources were materialized; it says nothing about configuring, building or testing.

- **Vulkan-Docs:** `npm ci --offline --ignore-scripts --no-audit --no-fund` with the prepared cache (`$npm_config_cache`), through the wrapper.
- **Vulkan-ValidationLayers:**
  1. With ready inputs, first run `python3 -B /app/skills/khr-validation/scripts/vvl_offline_deps.py <REPOSITORY> --job /workspace/agent/jobs/<job> --dir $KHR_DEPENDENCY_ROOT/vvl --config debug --generator Ninja`. Use absolute paths, run it through the wrapper with `--resource build`, and allow 30 minutes.
     - It runs the repository's own `scripts/update_deps.py`, but each dependency is checked out from the shared cache at its exact pin and release artifacts come only from verified cached files. It never downloads.
     - Before the native script runs, it checks every pin native will use. If any isn't cached it writes `$KHR_DEPENDENCY_ROOT/vvl/pin-request.json` and stops: hand that file to `khr-deps` (khr-implement step 5), then rerun.
     - It writes `$KHR_DEPENDENCY_ROOT/vvl/khr-offline-deps.json` with the commit or artifact used for every dependency. Cite it in the report as agent-reported provenance.
     - Every run rebuilds each dependency snapshot from the cache, so expect the dependency builds to repeat. Never edit files under `--dir`; change the job repository and rerun instead.
     - The adapter keeps an honest run on the reviewed pins. It isn't what keeps the job offline (the container's network and the read-only cache mount do that), and the repository's own script can still write anywhere you can.
     - Prepared pins cover the linux x86_64 job target only: don't pass `--arch` or an Android toolchain (`--cmake_var`); the adapter refuses them.
     - Keep `--dir` and every `--provider` checkout apart: the adapter refuses a `--dir` that contains the repository or overlaps a provider (snapshots under `--dir` are recreated on every run).
     - Integration: add `--provider <NAME>=<ABS_JOB_REPO>` (for example `Vulkan-Headers=...`) to build against that job repository's committed `HEAD` instead of its pin. Use a separate `--dir` (for example `$KHR_DEPENDENCY_ROOT/vvl-integration`) and report it separately from the pinned baseline.
  2. Then configure with `UPDATE_DEPS=OFF`, `-C $KHR_DEPENDENCY_ROOT/vvl/helper.cmake`, `BUILD_TESTS=ON`, the approved CPU-only flags, and all Linux WSI support disabled.
  3. Never use `UPDATE_DEPS=ON`: it always fetches from GitHub and fails offline. Without ready preparation, record the missing inputs as `infrastructure_error`.
- **VK-GL-CTS:**
  1. Read `README.md` and `external/vulkancts/README.md`.
  2. Commit any change to `external/fetch_sources.py` first; the adapter reads the committed file and refuses an uncommitted edit.
  3. Run `python3 -B /app/skills/khr-validation/scripts/cts_offline_deps.py --job /workspace/agent/jobs/<job> --repository <ABS> --dependency-root $KHR_DEPENDENCY_ROOT/cts` through the wrapper.
     - It never executes `fetch_sources.py`. It reads `PACKAGES` and lays out what that script would: `external/<dir>/src` snapshots at the exact pins, `packages/` archives with their `extracted` marker, the renderdoc header, and libpng's `pnglibconf.h`. Vulkan-ValidationLayers is skipped, as native does without `--include-vvl`.
     - Every reviewed pin is checked first. Missing ones are written to `$KHR_DEPENDENCY_ROOT/cts/pin-request.json` and nothing is changed: hand that file to `khr-deps`, then rerun. An unreviewed or changed declaration is `infrastructure_error`; never download it yourself.
     - Each run recreates the `external/*/src` trees; never edit them. It refuses to replace anything git tracks.
     - Integration: `--provider <dir>=<ABS_JOB_REPO>` (for example `glslang=...`) uses that job repository's committed `HEAD`. Keep the provider outside `external/` and the dependency root, and without git filters. Report it separately from the pinned baseline.
     - It writes `$KHR_DEPENDENCY_ROOT/cts/khr-offline-deps.json` (agent-reported provenance). Cite it in the report.
  4. Configure with `-G Ninja -DCMAKE_BUILD_TYPE=Debug -DDEQP_TARGET=default -DDEQP_DISABLE_VK_VIDEO_TESTS=ON -DSELECTED_BUILD_TARGETS=deqp-vk`, then `cmake --build <build> --target deqp-vk` through the build lease (allow 30 minutes). The check passes only if `<build>/external/vulkancts/modules/vulkan/deqp-vk` exists. Never execute it.

## Validation profiles

- **Freeze committed sources into a separate build tree** with `python3 -B /app/skills/khr-validation/scripts/prepare_profile.py --job /workspace/agent/jobs/<job> --consumer <NAME> --mode pinned-baseline` (or `--mode integration`):
  - Commit consumer and provider edits locally first; it refuses uncommitted ones.
  - It prints `profile.json`. `source` is the consumer at its committed `HEAD`, outside every job repository. Configure and build from `source` into `build`, never inside an editable repository.
  - It reads the dependency declaration from that `HEAD`, so a pin the job changed is used. A pin that isn't cached is written to `pinRequest` and the status is `partial`: hand that file to `khr-deps`, then prepare a new profile.
  - `DEPS`, `.gitmodules` and glslang's `known_good.json` dependencies are placed inside `source`, and the status is `ready`.
  - Validation layers, utility libraries and VK-GL-CTS show `adapter-pending`: run the printed `adapter` command (adding the native options, for example `--config debug --generator Ninja` for VVL) through the wrapper, then build.
  - Pass the printed `profileId` to the wrapper with `--profile`, and report baseline and integration checks separately.
  - Integration uses one committed job `HEAD` per configured provider. It is reviewed per consumer and isn't available for VK-GL-CTS. Disclose `absentProviderRoles`.
- **Pinned-header workaround (temporary, test-only).** Use it only when the configured header branches are incompatible: `--mode pinned-header-workaround --header-patch PROVIDER=<ABS_PATCH>`.
  1. In a separate scratch copy, manually port the intended committed Vulkan-Headers or SPIRV-Headers changes onto each consumer's declared pin.
  2. Store the resulting patch inside the job and pass it as `--header-patch Vulkan-Headers=<ABS_PATCH>` or `SPIRV-Headers=<ABS_PATCH>`. Only regular, non-executable files under `include/` and `registry/` are accepted. The port becomes one test-only commit on the consumer's declared pin, under `header-ports/`; the provider job repository must be committed and descend from its base.
  3. Report these checks separately, with the pin, provider revision, patch hash, any manual conflict resolution and coverage limits.
  4. A pass doesn't prove the configured branches are compatible, and the port commits must never be published.

## Focused tests

- Use the wrapper's `--test-framework gtest` or `ctest` with `--expect-test <NAME>`, and `ctest --no-tests=error`. Check the discovered, run, passed and skipped counts: zero tests, or all tests skipped, can never pass.
- **VVL tests:**
  - Configure a job-local build if none exists; a missing build directory isn't a reason to skip.
  - Build the narrowest applicable targets and run only the focused gtest filter, excluding GPU-AV, WSI, display and CTS tests.
  - Set `VK_DRIVER_FILES` to the absolute path of the *generated* `build/tests/icd/VVL_Test_ICD.json` (never the source template, never any other ICD). Use an approved CPU loader library, and set the Test ICD library path.
  - A missing loader is `infrastructure_error`.
  - If unsure whether a test is CPU-only, don't run it, and say so.
- **A skipped requested test is `skipped`.** First make a reasonable attempt to adjust only unnecessary test prerequisites so it runs under the Test ICD. For example, enable the owning extension without requiring its feature, when the repository's test guidance and nearby tests support that. Never weaken production validation or use a system ICD to avoid a skip.
- **SPIR-V offline anchor checks** report remote document URLs as `skipped`.
- **Toolchain-only profiles** don't imply test coverage.

## GPU profile

The GPU profile runs Vulkan on this host's NVIDIA GPU, headless. It is optional, comes after the CPU checks, and is reported separately: a GPU result never replaces or relabels a CPU-only one.

1. **Probe once per job:** `python3 -B /app/skills/khr-validation/scripts/gpu_profile.py probe --job /workspace/agent/jobs/<job> --loader <DIR>`.
   - `--loader` is a directory with a pinned `libvulkan.so.1`. VVL's dependency step checks Vulkan-Loader out but doesn't build it, so build it once through the wrapper with `--resource build`:
     `cmake -S $KHR_DEPENDENCY_ROOT/vvl/Vulkan-Loader -B $KHR_DEPENDENCY_ROOT/loader-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DVULKAN_HEADERS_INSTALL_DIR=$KHR_DEPENDENCY_ROOT/vvl/Vulkan-Headers/build/install -DBUILD_TESTS=OFF -DBUILD_WSI_XCB_SUPPORT=OFF -DBUILD_WSI_XLIB_SUPPORT=OFF -DBUILD_WSI_WAYLAND_SUPPORT=OFF && cmake --build $KHR_DEPENDENCY_ROOT/loader-build && cmake --install $KHR_DEPENDENCY_ROOT/loader-build --prefix $KHR_DEPENDENCY_ROOT/loader`
     Then pass `--loader $KHR_DEPENDENCY_ROOT/loader/lib`. Without it the image's loader (1.3.239, older than the 1.4 pins) is used and recorded.
   - The probe creates a Vulkan instance with only the NVIDIA driver, implicit layers off, and no display variables. It requires an NVIDIA discrete GPU and nothing else.
   - The toolkit's `/etc/vulkan/icd.d/nvidia_icd.json` names the GLX library, which has not always started Vulkan here, so the profile writes its own headless manifest (`libEGL_nvidia.so.0`, same `api_version`) and uses only that. Without an override, Vulkan here also lists `llvmpipe` (a CPU driver) and the image's other Mesa ICDs, which is why a GPU check must never set up Vulkan itself.
   - It copies the loader it used (pinned, or the image's) into the profile under its hash and writes `$KHR_DEPENDENCY_ROOT/gpu/gpu-identity.json`. Every GPU check re-verifies that copy and runs with it.
   - If it fails, it removes any earlier identity, and every GPU check is `infrastructure_error`: report that and keep the CPU results. Probe again after rebuilding the pinned loader.
2. **Run every GPU check through the wrapper with `--resource gpu`.**
   - The wrapper applies exactly the probed environment and strips every other `VK_*`, `MESA_*`, `LD_PRELOAD` and display variable.
   - It takes the GPU lease, `/workspace/shared/.khr-gpu.lock`, one GPU check at a time across all coworkers. A waiting check doesn't use up its timeout, and the check fails closed if the lock file is missing.
   - It records the device, driver and loader hash with the result.
   - Explicit layers (VVL's own built layer) are passed only as `--gpu-layer-path <DIR inside the job>`.
   - Never set Vulkan loader variables or `--deqp-vk-library-path` yourself, never use another ICD, and never nest a leased check inside another: build first with `--resource build`, then run with `--resource gpu`.
3. **What may run:**
   - **VVL tests on the NVIDIA driver:** the focused gtest filter, now including GPU-AV tests that cover the change, with `--test-framework gtest` and `--gpu-layer-path <build>/layers`. Build them from a validation profile, against the pinned loader.
   - **VK-GL-CTS:** only focused case lists for the change (`--deqp-case=<pattern>` or `--deqp-caselist-file=<file>`) with `--test-framework deqp` and `--expect-test` for the cases that matter. Run from the build's `external/vulkancts/modules/vulkan` directory, writing the log with `--deqp-log-filename=<job evidence dir>/<name>.qpa`. Never the full suite, and never a conformance submission.
     - Running deqp-vk needs its own build for the `vulkan_headless` target (`-DDEQP_TARGET=vulkan_headless`, otherwise the same flags as the CPU compile check), in a separate build directory. The CPU check's `default` target has no Vulkan platform without X11 or Wayland: its deqp-vk stops at once with "Vulkan is not supported", which the wrapper records as `failed`/`no-tests-ran`.
   - **Samples and other headless checks:** only a repository's own headless or offscreen targets (no window, no swapchain), through the wrapper with `--resource gpu`.
4. **Report** GPU checks under their own heading, with the device, driver and loader from the record. `NotSupported` for a feature the GPU lacks is `skipped`, not `failed`. A GPU failure that the CPU checks didn't show is a finding to explain, not to hide.
