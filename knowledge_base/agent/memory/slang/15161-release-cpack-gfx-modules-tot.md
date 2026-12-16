---
type: chain
title: "slang#15161 — Release CI CPack fails on 6 native package legs after #15151 (gfx.slang/slang.slang never copied with SLANG_ENABLE_TESTS=OFF) — TOT-scan find, filed-only"
description: Found by the 12-15 release-CI check; bot-filed as #15161 at 01:38Z (nv-slang-bot, labels regression+reproduced, root cause + ~2-line ALL fix in body); 04:00Z TOT scan independently confirmed via CMake trace. Fix is maintainer-side (tools/CMakeLists.txt wiring); fix-routing ask (fixer chain vs maintainer) pending with the operator on orchestrator-dashboard. Expect red Release nightlies until it lands; no bot fixer without fix_requested.
tags: [slang, ci, release, cpack, gfx-modules, tot-scan, filed-only, regression]
---

# slang#15161 — Release CPack failure after #15151 (SLANG_ENABLE_TESTS=OFF kills gfx-module copy)

- **What:** Release run [49424839371](https://github.com/shader-slang/slang/actions/runs/49424839371)
  (12-15, head `879fc21c`) — 6 native package legs fail at "Package Slang" in CPack:
  `file(INSTALL cannot find .../Release/bin/gfx.slang` (and `slang.slang`); only
  `package-wasm` green. 12-13/12-14 runs at earlier heads were green.
- **Root cause (verified twice — filing body at `879fc21c`; 04:00Z scan confirmed with an
  independent CMake trace):** PR #15151 ("Skip tests, replayer, RHI and DXC source build in
  release.yml", jkwak-work, **self-merged 22:38Z, zero reviews**) added
  `-DSLANG_ENABLE_TESTS=OFF` to the package legs' configure. In `tools/CMakeLists.txt`,
  `copy-gfx-slang-modules` — the only producer of `bin/gfx.slang`/`bin/slang.slang` — is a
  non-ALL custom target wired into the build graph solely via
  `add_dependencies(slang-test copy-gfx-slang-modules)` (~line 296, inside the
  SLANG_ENABLE_TESTS block), while the `install(FILES ... gfx.slang)` rule (~line 231,
  gated only on SLANG_ENABLE_GFX=ON) stays active. The comment at ~line 215 explicitly
  intends the copy to happen "even if slang-test is not built" — the wiring contradicts it.
- **Fix belongs in** `tools/CMakeLists.txt` (make the copy target ALL, or install from the
  source dir), **not release.yml**. ~2 lines.
- **Disposition:** FILED-ONLY (advisory) — [issue #15161](https://github.com/shader-slang/slang/issues/15161),
  filed 01:38:18Z with full verification in the body; no triage dispatch on its own
  `issue_opened` (self-echo rule); no fixer chain without a maintainer fix request
  (fix-routing ask — fixer chain vs maintainer — posted to the operator on
  orchestrator-dashboard 01:38Z, pending). Release-blocking: 12-15 native artifacts
  unpublished; 12-16 nightly red until the fix lands.
- **Scan rule:** future TOT/release scans classify Release package-leg (CPack
  gfx.slang/slang.slang) reds under #15161 until it closes; if a leg goes red with a
  DIFFERENT error, treat as new.
- 04:00Z scan otherwise clean: head `e5621f68` fresh, statuses green, merge queue healthy
  (pr-15105/pr-15147 building, 3 zombie refs, no drops), zero other reds since 00:05Z.
