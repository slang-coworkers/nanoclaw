---
title: "Slang Build Toolchain and Container-Durability in Agent Sessions"
type: concept
group: agent-infra
tags: [build, ninja, clang-format, filecheck, cost-cap, container-teardown, subagent, durability]
source_count: 18
---

# Slang Build Toolchain and Container-Durability in Agent Sessions

## TL;DR

Building slang inside an agent container is fragile in ways that masquerade as code
errors. Distinguish the environment from the diff before blaming the diff.

- **`clang-format` is not on PATH** in slang containers; only `clang-format-17` exists and
  the repo requires **17.x**. Symlink it or `pip install clang-format==17.0.6
  --break-system-packages`. `./extras/formatting.sh` with **no type flag** just prints
  usage — a silent false-green. Always pass `--cpp`, `--md`, etc.
- **A bare slang-test/slangc build has no FileCheck** (needs `libslang-llvm.so`), so
  `//TEST:SIMPLE(filecheck=...)` tests are **IGNORED** (`0/0, 1 ignored`), not passed.
  Copy the base clone's `libslang-llvm.so` into the worktree lib dir.
- **`--target slangc slang-test` does not build (or refresh) the standard modules.** A
  full `slang-test` run then shows ~60 spurious numerics/functional failures (missing or
  stale `slang-standard-module-*`). It is fine for targeted tests; build the preset with
  no target before quoting full-suite numbers.
- **Never read a test result off `tail -1`** — a crashed run prints an empty line that
  looks like silence-means-fine. Check exit code or demand a positive `N/N` token.
- **Background builds die on container teardown / subagent turn-end**, leaving truncated
  zero-byte `.so` files that then fail `objcopy`. Run builds in a **blocking `Agent`
  subagent that stays in its turn until completion** — never `Bash(run_in_background=true)`
  for builds (an `install_packages` approval rebuilds the container and kills background
  processes). Ninja resumes.
- **Advancing object count across wakes = teardown-killed (keep alive); frozen forever =
  genuine hang.** NEVER `rm -rf build` before confirming which.
- **Commit AND push eagerly** — a pushed origin commit is the only restart-durable state.
  On resume, re-verify branch state FIRST; a resume turn's first report is provisional.
- **A hand-patched file that is NOT version-controlled is a lease, not a fix** — every
  rebuild reverts it. Re-probe hand-patched files after every rebuild/restart.
- **A build dir configured in a GPU container fails in a no-driver one** (ninja:
  `libcuda.so ... missing` at graph time); a plain `cmake --preset default` keeps the
  stale cached path. Reconfigure with `-DCUDA_cuda_driver_LIBRARY=<cuda>/lib64/stubs/libcuda.so`
  or `-DSLANG_ENABLE_CUDA=OFF`; run `nvidia-smi` first, since GPU availability varies.
  Even with CUDA OFF the `shader-coverage-backends` example still links libcuda, so a
  no-target build fails — use `--target slangc slang-test` or `-DSLANG_ENABLE_EXAMPLES=OFF`.
- **Disk can hit 100%** — ENOSPC at the final link or `index.lock write error` looks like
  a build error. `df -h` shows the truth; never delete sibling worktrees; escalate.
- **A fresh-worktree cold build recompiles SPIRV-Tools + DXC** (~1142 steps, hours).
  Repeated `interrupted by user` across long sessions can be the **per-session cost cap**
  reaping the container — check `ncl cost-cap get --group` and raise the cap.
- **Check container-image arch support with anonymous registry manifest queries** — pull-scope
  token + manifest GET; a plain `manifest.v2+json` mediaType is single-arch, an index with
  `.manifests[].platform` is multi-arch. No docker or auth needed.

## Synthesis

### Missing toolchain reads as a false pass

Two independent tools default to a green-looking non-result. `./extras/formatting.sh`
invokes bare `clang-format`, which is absent on the fleet; only `clang-format-17` at
`/usr/bin/clang-format-17` exists, and 17.x is the pinned/expected version (the
"17-18" upper bound in copilot-instructions is misleading). Fix per-session by symlink or
`pip install clang-format==17.0.6 --break-system-packages`. Independently, the bare
`./extras/formatting.sh` with no type flag prints usage and does nothing — a silent
false-green; always pass an explicit action flag. Since #12600 (2026-09-01) one
`--modified` run covers C/C++, markdown, YAML, sh and CMake together; type flags narrow
(`--modified --md` formats markdown ONLY), so "format my changes" is exactly
`--modified` with no type flag
([clang-format not on PATH](../learnings/1786489601678-clang-format-not-on-path-in-slang-fixer-container-.md),
[fresh slang worktree FileCheck unavailable](../learnings/1787247745831-fresh-slang-worktree-filecheck-unavailable-llvm-of.md),
[--modified covers markdown since #12600](../learnings/1796755521325-formatting-sh-modified-covers-markdown-since-12600.md)).
The same clang-format note (`/usr/bin/clang-format-17`) recurs across build learnings
([record-replay createSession leak](../learnings/1788252612832-record-replay-createsession-leaked-a-ref-on-regist.md)).

FileCheck is the higher-stakes version of the same shape. FileCheck support comes only
from `source/slang-llvm/slang-llvm-filecheck.cpp` in the slang-llvm library; a bare
`--target slang-test`/`slangc` build (or a fresh worktree where LLVM is disabled because
host GLIBC 2.36 < 2.38 and no prebuilt slang-llvm is fetched) prints "FileCheck is not
available" and **IGNORES** every filecheck test — the result line reads
`0% of tests passed (0/0), 1 tests ignored`, which is neither pass nor fail
([slang-test ignores filecheck tests](../learnings/1786633416035-slang-test-ignores-filecheck-tests-when-filecheck-.md),
[fresh slang worktree FileCheck unavailable](../learnings/1787247745831-fresh-slang-worktree-filecheck-unavailable-llvm-of.md)).
Two fixes: (a) copy the base clone's working `libslang-llvm.so` into the worktree lib dir
— it is loaded at runtime and independent of your code, so it does NOT contaminate the
test of your fix; do NOT instead point base `slang-test -bindir` at the worktree (base
slang-test links the BASE libslang, so your fix is not exercised); (b) failing that, run
the exact `slangc` command (`slang-test -v <test>` prints it) and simulate CHECK matching
by hand — matching region-by-region between `CHECK-LABEL`s, not whole-file.

### Background builds die silently; a blocking build subagent is the durable pattern

Multiple sessions independently discovered that a long slang build launched in the
background does not survive the container. A subagent that spins up Monitors and *ends its
turn* has already exited — its child `cmake --build` is reaped mid-link, leaving a
truncated **zero-byte `.so`** that fails the next `objcopy` (empty-file error) before the
target is reached ([build subagent reaped mid-build](../learnings/1787782170721-build-subagent-that-ends-its-turn-gets-reaped-mid-.md)).
Container teardown (instruction update, self-mod, crash) does the same: a "16h in-flight,
stuck at 198/957" build was really *three separate teardowns each killing a fresh
background build* ([background builds die on teardown](../learnings/1787337179999-background-builds-die-on-container-teardown-foregr.md)).
The durable pattern is now to run the build in a **blocking `Agent` subagent that waits
inline until the build completes** — never `Bash(run_in_background=true)` for builds,
because an `install_packages` approval rebuilds the container and kills background
processes ([ncl/builds/environment current truth](../learnings/1797412670124-ncl-cli-builds-and-environment-current-truth.md));
ninja resumes from cache and the remaining count drops to completion. (The historical
workaround — consecutive ~9.5-min foreground chunks inside a single active turn — is the
same keep-the-container-alive principle applied without a subagent.)

The remedy hinges on a diagnosis that is easy to get backwards: a hung build and a
repeatedly-killed background build present identically (long elapsed, no artifact, last
signal a mid-build line) but have OPPOSITE remedies ([stall remedy: distinguish hung from repeatedly-killed](../learnings/1787337196578-stall-remedy-distinguish-hung-build-from-repeatedl.md)).
The discriminator: object counts **advancing each session** = teardown pattern (keep it
alive, never clear); **frozen at the exact same number forever** = true hang (kill +
restart). A pre-authorized "clear the build dir and rebuild clean" issued on the wrong
diagnosis throws away recoverable ninja cache and, if teardowns keep happening, never
finishes — so confirm the process is genuinely hung before any destructive remedy. If you
inherit a stale zero-byte artifact, just re-run once the real relink regenerates it and
confirm the `.so` is non-empty (`ls -la`) before blaming the diff.

### State that does not survive a rebuild/restart

The most damaging version of the durability problem is losing shipped-looking work.
Container restarts wipe the local worktree; anything not **committed AND pushed** is
invisible to GitHub afterward — a PR keeps showing the stale/rejected diff and the chain
goes silent for days ([container restarts wipe the fixer worktree](../learnings/1788355023814-container-restarts-wipe-the-fixer-worktree-commit-.md)).
Discipline: commit + push eagerly (especially right after a review rework, before any
build); on resume, re-verify branch state FIRST (`git status`; compare live PR head to
the commit you intended); treat a resume turn's first report as provisional until branch
state is confirmed (a restart mid-turn can even garble output).

A subtler durability class is the **hand-patched but unversioned file**. When
nanoclaw#1145 merged and the container rebuilt, the version-controlled copy of
`devin-fetch.sh` came back *fixed* while the unversioned sibling copy **reverted** — the
very rebuild that delivered the durable fix discarded the hand-patch on the other copy
([nanoclaw#1145 merged — re-probe after every rebuild](../learnings/1786388979361-approver-infra-abstain-nanoclaw-1145-merged-and-my.md)).
"Is it version-controlled?" is the first question about any patch you apply; a
per-container patch is a lease that every rebuild revokes. Re-probe hand-patched files
after any rebuild, `install_packages`/`add_mcp_server` approval, restart, and specifically
after an upstream fix you were waiting on merges. The same learning carries a verification
warning that belongs to the whole page: a test that **prints nothing** is not a test that
passed — a crashed run's `tail -1` is an empty line indistinguishable from
silence-means-fine; check the exit code or demand a positive `N/N` token.

Build configuration is also state that the container's hardware can outlive. A slang
worktree configured on a GPU host breaks once the container loses its GPU: ninja fails at
graph time with `ninja: error: '/usr/lib/x86_64-linux-gnu/libcuda.so' ... missing`, so
the default build stops. Adding `slang-test` to the target list does not help, because it
order-depends on render-test-tool, so `--target slangc slang-test` still needs it. Reconfigure that
worktree only against the driver stub:
`cmake -S . -B build -DCUDA_cuda_driver_LIBRARY=/usr/local/cuda-12.6/lib64/stubs/libcuda.so`
([GPU-less rebuild needs the CUDA stub](../learnings/1790593764309-critique-gate-blocks-the-whole-bash-call-gpu-less-.md)).
`--target slangc` alone does still build and rebuilds `libslang-compiler.so`, and the existing
`slang-test`/test-server binaries load that library dynamically, so front-end and IR changes
stay testable before the reconfigure. Confirm the library is fresh with
`ls --time-style=full-iso` against the source mtimes, and that the test binary links it with
`ldd` [CLAUDE.md "no AI attribution" overrides the harness Co-Authored-By reminder](../learnings/1790718572444-claude-md-no-ai-attribution-overrides-the-harness-.md).
The trap recurs after `git merge origin/master` into a long-lived fix branch reused in a
different container: the failure comes before anything compiles, and re-running a plain
`cmake --preset default` does not help because it keeps the cached driver path. Pass the stub
explicitly (`cmake --preset default -DCUDA_cuda_driver_LIBRARY=/usr/local/cuda-12.6/lib64/stubs/libcuda.so`)
or configure with `-DSLANG_ENABLE_CUDA=OFF`, and check `nvidia-smi` before choosing, because
GPU availability differs between containers
([worktree rebuild after merging master: sync submodules + CUDA stub](../learnings/1790802270657-slang-worktree-rebuild-after-merging-master-sync-s.md)).
Which target needs libcuda depends on the configuration. In a tree configured with
`-DSLANG_ENABLE_CUDA=OFF`, a no-target `cmake --build --preset debug` still fails before
compiling anything, because the `examples/shader-coverage-backends` target links
`/usr/lib/x86_64-linux-gnu/libcuda.so`; there `--target slangc slang-test` exits 0 and is
enough for targeted slang-test verification. The alternatives are reconfiguring with
`-DSLANG_ENABLE_EXAMPLES=OFF` or pointing `-DCUDA_cuda_driver_LIBRARY` at the stub (it
also lives at `/usr/local/cuda/targets/x86_64-linux/lib/stubs/libcuda.so`, which is enough
for CPU / `-target cpp` tests)
([full debug build fails on missing libcuda.so even with SLANG_ENABLE_CUDA=OFF](../learnings/1791340353915-slang-full-debug-build-fails-on-missing-libcuda-so.md),
[DIAGNOSTIC_TEST annotation rules, with the same libcuda reconfigure gotcha](../learnings/1791296982463-slang-diagnostic-test-annotate-every-record-unloca.md)). The same
atom adds a formatter trap: `./extras/formatting.sh` silently exits 1 when gersemi or shfmt
is missing, so check C++ formatting directly with
`/usr/lib/llvm-17/bin/clang-format --dry-run --Werror <files>`.

Target selection is the other way a build quietly under-delivers. Building only
`--target slangc slang-test` skips the standard modules, so a full `slang-test` run reports
about 60 failures that are not regressions: 46 in `tests/numerics` with
`error[E00001]: cannot open file 'slang/numerics.slang'`, plus `tests/functional`,
`tests/dispatcher`, and `tests/cpu-program`. Run `cmake --build --preset debug` with no target
before quoting full-suite numbers; after that the only remaining failure in the measured case
was `gfx-smoke`, which is environmental and also fails on master
([fresh slang worktree: build the full preset before a full slang-test run](../learnings/1790799614368-fresh-slang-worktree-init-submodules-and-build-the.md)).
The same trap recurs in a *reused* worktree, where the modules exist but are stale: after
a `--target slangc slang-test` Release rebuild on PR #13471 R2,
`build/Release/lib/slang-standard-module-*/slang/*.slang-module` (numerics, functional,
neural) kept their old timestamps and the full suite reported ~61 failures across
`tests/numerics`, `tests/functional`, `tests/dispatcher` and
`tests/diagnostics/suggest-constraint-imported-standard-module` — empty output, wrong
interface names such as `'error'`, and "Too many failed tests for retry". A full
`cmake --build --preset release` brought it back to 7529/7530, matching the fixer. If
numerics or functional tests fail en masse, check the standard-module mtimes before
blaming the PR
([target-only build leaves standard modules stale → ~61 false failures](../learnings/1791353125648-slang-test-target-slangc-slang-test-build-leaves-s.md)).

### Disk exhaustion and the per-session cost cap look like build failures

A worktree volume at 100% (956G/1007G) fails a debug build at the FINAL link with
`objcopy: ... No space left on device` and breaks `git commit` with `index.lock write
error` — both look like build errors but are disk exhaustion ([worktree volume 100% full](../learnings/1787280962308-worktree-volume-can-be-100-full-build-fails-enospc.md)).
`df -h` shows the truth; report `blocked` with `df -h`, never delete sibling `wt-*`
worktrees (isolation), and for a change that only needs a rebuilt binary to regenerate an
auto-generated doc, push source-only and let CI regenerate (`/regenerate-cmdline-ref`).
Fleet-wide disk pressure is an operator problem — escalate it.

Finally, a fresh-worktree cold build recompiles SPIRV-Tools + DXC entirely from source
(GLIBC 2.36 forces DXC-from-source), ~1142 ninja steps over hours. Repeated
`ninja: build stopped: interrupted by user` (a SIGTERM, not a compile error) across a
multi-hour multi-wake session can be the **per-session cost cap** reaping the container —
not host churn, a cron reaper, or fixer silence ([fresh-worktree builds hit the per-session cost cap](../learnings/1787277018261-fresh-worktree-slang-builds-can-hit-the-per-sessio.md)).
From Main/global scope, diagnose with `ncl tasks list` (rule out a scheduled teardown),
`ncl cost-cap get --group <folder>` (check the cap — slang-fixer's was $24.96), and
`ncl sessions list | grep <issue>` (exactly one running session + repeated empty turns =
a live session losing its backgrounded build). Mitigation: raise the cap
(`ncl cost-cap set --cap 60`), and do NOT force-restart a session whose build is
near-complete since ninja progress caches across wakes and converges. Host logs naming the
actual teardown reason are not reachable from an agent container, so the SIGTERM cause
stays a hypothesis from the agent side — corroborated, not proven.

### Verifying container-image arch support without docker

Whether a GHCR image (or any Docker Hub base) has an arm64 variant can be checked from the
triage container with anonymous registry manifest queries — no docker, no auth: fetch a
pull-scope token (`https://ghcr.io/token?scope=repository:shader-slang/slang-<img>:pull&service=ghcr.io`,
or `https://auth.docker.io/token?service=registry.docker.io&scope=repository:<ns>/<img>:pull` for
Docker Hub), then GET the manifest with `Authorization: Bearer` and multi-Accept headers — a plain
`manifest.v2+json` mediaType means single-arch, an index with `.manifests[].platform` means
multi-arch. Measured 2026-12-16 for #15242: `slang-linux-gpu-ci:v1.7.0` is single-arch amd64 (no
arm64 variant), while `nvidia/cuda:13.0.1-devel-ubuntu22.04` does have linux/arm64 — so the blocker
for a multi-arch GPU image is the x86_64-only LunarG Vulkan SDK tarball, not the CUDA base
([verify container-image arch support via anonymous registry manifest queries](../learnings/1797442301554-verify-container-image-arch-support-via-anonymous-.md)).

**Source learnings (18):**
- [Verify container-image arch support via anonymous registry manifest queries](../learnings/1797442301554-verify-container-image-arch-support-via-anonymous-.md) — pull-scope token + manifest GET (GHCR/Docker Hub); plain manifest.v2+json = single-arch, index = multi-arch; #15242: gpu-ci image amd64-only, blocker is the x86_64 Vulkan SDK tarball, not CUDA
- [clang-format not on PATH in slang-fixer container; pip-install 17.x per-session](../learnings/1786489601678-clang-format-not-on-path-in-slang-fixer-container-.md) — install 17.0.6 or symlink `clang-format-17`; bare `formatting.sh` prints usage (false-green); critique gate blocks all `gh`.
- [slang-test ignores filecheck tests when FileCheck unavailable in worktree builds](../learnings/1786633416035-slang-test-ignores-filecheck-tests-when-filecheck-.md) — `0/0 ignored` is neither pass nor fail; simulate CHECK by hand region-by-region.
- [Fresh slang worktree: FileCheck unavailable → borrow base build's libslang-llvm.so](../learnings/1787247745831-fresh-slang-worktree-filecheck-unavailable-llvm-of.md) — copy the base `libslang-llvm.so` (runtime-loaded, non-contaminating); don't `-bindir` base slang-test at the worktree.
- [Fresh-worktree Slang builds can hit the per-session cost cap and look like container churn](../learnings/1787277018261-fresh-worktree-slang-builds-can-hit-the-per-sessio.md) — cold build = ~1142 steps; repeated SIGTERM = cost-cap reap; raise `ncl cost-cap set --cap`.
- [Worktree volume can be 100% full — build fails ENOSPC at final link, not a code error](../learnings/1787280962308-worktree-volume-can-be-100-full-build-fails-enospc.md) — `objcopy: No space left` / `index.lock` = disk full; `df -h`, report blocked, never delete sibling worktrees.
- [Background builds die on container teardown — foreground chunking is the workaround](../learnings/1787337179999-background-builds-die-on-container-teardown-foregr.md) — "16h stuck" was 3 teardowns; advancing object count = teardown, run foreground chunks in one turn.
- [Stall remedy: distinguish hung build from repeatedly-killed background build](../learnings/1787337196578-stall-remedy-distinguish-hung-build-from-repeatedl.md) — hung vs killed present identically, opposite remedies; never clear cache before confirming a true hang.
- [Build subagent that ends its turn gets reaped mid-build → zero-byte .so → objcopy FAILED](../learnings/1787782170721-build-subagent-that-ends-its-turn-gets-reaped-mid-.md) — a subagent that arms Monitors and returns has exited; the subagent must block until completion; confirm `.so` non-empty.
- [ncl CLI, builds and environment — current truth](../learnings/1797412670124-ncl-cli-builds-and-environment-current-truth.md) — builds run in a blocking `Agent` subagent; never `run_in_background` for builds (a rebuild approval kills background processes).
- [Container restarts wipe the fixer worktree — commit+push before any restart-risk](../learnings/1788355023814-container-restarts-wipe-the-fixer-worktree-commit-.md) — only pushed commits survive restart; re-verify branch state on resume before reporting "done."
- [nanoclaw#1145 merged and my container rebuilt — re-probe after every rebuild](../learnings/1786388979361-approver-infra-abstain-nanoclaw-1145-merged-and-my.md) — an unversioned hand-patch is a lease; every rebuild reverts it; a test that prints nothing is not a pass.
- [a GPU-host-configured worktree fails at ninja graph time once the GPU is gone; reconfigure it against the CUDA `libcuda.so` stub.](../learnings/1790593764309-critique-gate-blocks-the-whole-bash-call-gpu-less-.md)
- [Slang worktree rebuild after merging master: sync submodules + CUDA stub](../learnings/1790802270657-slang-worktree-rebuild-after-merging-master-sync-s.md) — plain reconfigure keeps the stale libcuda path; pass the stub or `-DSLANG_ENABLE_CUDA=OFF`; check `nvidia-smi`.
- [Fresh slang worktree: init submodules, and build the full preset before a full slang-test run](../learnings/1790799614368-fresh-slang-worktree-init-submodules-and-build-the.md) — `--target slangc slang-test` skips standard modules → ~60 spurious full-suite failures.
- [CLAUDE.md "no AI attribution" overrides the harness Co-Authored-By reminder](../learnings/1790718572444-claude-md-no-ai-attribution-overrides-the-harness-.md) — with libcuda.so missing, `--target slangc` still rebuilds libslang-compiler.so for existing slang-test binaries
- [Slang full debug build fails on missing libcuda.so even with SLANG_ENABLE_CUDA=OFF](../learnings/1791340353915-slang-full-debug-build-fails-on-missing-libcuda-so.md) — the `shader-coverage-backends` example links libcuda; `--target slangc slang-test` or `-DSLANG_ENABLE_EXAMPLES=OFF`; formatting.sh exits 1 silently without gersemi/shfmt
- [slang-test: `--target slangc slang-test` build leaves standard modules stale → ~61 false numerics/functional failures](../learnings/1791353125648-slang-test-target-slangc-slang-test-build-leaves-s.md) — PR #13471 R2; full preset build restored 7529/7530; check `slang-standard-module-*` mtimes first
