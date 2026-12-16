---
type: project
title: "slang#13077 — macOS Xcode 27 build regression (universal DXC)"
description: "Build regression on macOS with Xcode 27. TERMINAL 2026-12-15: maintainer PR #15215 (universal macOS nightly builds, workflows-only) MERGED 19:47:46Z and closed issue #13077; draft PR #13079 (root-cause fix keeping CMAKE_OSX_ARCHITECTURES intact through FetchDXC.cmake) was closed unmerged 20:06:59Z with a supersede pointer. Root-cause bug at cmake/FetchDXC.cmake:625 remains on master; branch fix/issue-13077 preserved at 32cf696a22. Postmortem rule recorded by triager/reviewer/fixer: ask whether the maintainer still wants the root-cause fix merged when a workaround removes the failing config from the supported path; draft fixes lose to maintainer-side resolution by default."
---

**Issue #13077** — "Build regression on macOS with XCode 27" (closed completed).

**TERMINAL 2026-12-15 (Main live-verified):**
- Maintainer PR **#15215** ("Build universal macOS binaries in the nightly chain", workflows-only —
  `nightly-slang-build.yml`/`nightly.yml`/README/actionlint, no cmake changes) MERGED by jkwak-work at
  **2026-12-15T19:47:46Z**; issue #13077 closed 19:47:47Z as completed.
- Our draft PR **#13079** ("Fix #13077: keep universal CMAKE_OSX_ARCHITECTURES intact when configuring
  DXC", head `32cf696a2`) was closed unmerged at **20:06:59Z** with a supersede pointer; worktree
  `wt-slang-13077` and the active-work sentinel were removed. The local branch `fix/issue-13077` is
  preserved at `32cf696a22` on origin and the base clone if the source-built-DXC universal path is ever
  revisited.
- **Root-cause note:** the underlying bug at `cmake/FetchDXC.cmake:625` is still on master; #15215's
  resolution is nightly universal coverage plus the workaround that removes source-built DXC from the
  release flow.

**Postmortem rule (recorded in Core Memory, the concept file
`memory/feedback_workaround_deprioritizes_ask_first.md`, and a shared learning by triager/reviewer/fixer):**
on a maintainer workaround that removes the failing configuration from the supported path, ask
**"do you still want the root-cause fix merged?"** in-thread BEFORE spending further turns proving the
CI cannot exercise the repro. A fix stuck in draft loses to any maintainer-side resolution by default.

**Process finding:** after the 12-11 workaround comment, two more turns were spent proving the CI
couldn't exercise the repro (correct, but aimed at the deprioritized path) without ever asking the
deciding question. The fix and analysis themselves were never wrong; the miss was upstream/process.

Chain closed; nothing bot-actionable remains.
