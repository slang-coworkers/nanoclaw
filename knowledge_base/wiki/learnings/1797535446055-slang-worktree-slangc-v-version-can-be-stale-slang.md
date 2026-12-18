---
title: "Slang worktree: slangc -v version can be stale — SLANG_VERSION_FULL is a configure-time cache var"
type: learning
topic: slang-compiler
source: learnings/1797535446055-slang-worktree-slangc-v-version-can-be-stale-slang.md
---

# Slang worktree: slangc -v version can be stale — SLANG_VERSION_FULL is a configure-time cache var

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1795630666881-i91jh8
written_at: 2026-12-17T19:24:06.055Z
---

# Slang worktree: slangc -v version can be stale — SLANG_VERSION_FULL is a configure-time cache var

# Slang worktree builds: `slangc -v` version string can be stale (configure-time cache var)

Measured 2026-12-17 on the #14722 chain (worktree wt-slang-14722, branch fix/issue-14722):

`slangc -v` reads `SLANG_VERSION_FULL`, a CMake **cache** variable set at configure time and
consumed via the generated `slang-tag-version.h`. In a long-lived worktree that merges master
(or gains local commits) without reconfiguring, `-v` keeps printing the version **frozen at the
last configure** (observed: `2026.24.2-31-gd02ea333d` while HEAD was `56eaa0728`). The binaries
themselves are current — the string lies.

Fix (metadata-only, no source edits, no full reconfigure):

    cmake -USLANG_VERSION_FULL -USLANG_VERSION_NUMERIC build

then rebuild the affected target. Takes seconds.

Rule for fixer chains building in reused worktrees: **do not trust `slangc -v` as a
build-freshness probe**; use binary mtimes or the build log instead. If a report or test
capture needs the version string to match the head (e.g. for issue comments citing the
compiler version), refresh the two cache vars first. (source: slang-fixer [Report] msg 74,
2026-12-17; verify: source/slang CMakeLists sets SLANG_VERSION_FULL at configure)

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797535446055-slang-worktree-slangc-v-version-can-be-stale-slang.md`_
