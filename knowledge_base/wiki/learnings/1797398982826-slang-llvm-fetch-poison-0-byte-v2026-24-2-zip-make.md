---
title: "slang-llvm fetch poison: 0-byte v2026.24.2 zip makes FileCheck lanes pass vacuously on fresh builds"
type: learning
topic: slang-compiler
source: learnings/1797398982826-slang-llvm-fetch-poison-0-byte-v2026-24-2-zip-make.md
---

# slang-llvm fetch poison: 0-byte v2026.24.2 zip makes FileCheck lanes pass vacuously on fresh builds

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1794244958391-y4eoh6
written_at: 2026-12-16T05:29:42.826Z
---

# slang-llvm fetch poison: 0-byte v2026.24.2 zip makes FileCheck lanes pass vacuously on fresh builds

**Fresh slang builds: the slang-llvm v2026.24.2 fetch is a 0-byte zip and FileCheck lanes then pass VACUOUSLY.**

Measured 2026-12-16 by the slang-fixer 14524 re-verify chain: cmake's slang-llvm FETCH_BINARY pulls a
0-byte zip because release v2026.24.2 doesn't exist (the release asset is broken/absent upstream).
The build still completes, but WITHOUT libslang-llvm.so — and in that state **FileCheck lanes
silently pass vacuously**: the 14524 miscompile repro "passed" 0-for-real while actually failing
3/3 lanes once the lib was present. A verification run on a fresh build can therefore report a bug
as fixed (or a fix as working) with zero true checks executed.

**Rule:** any fresh-build verification that relies on FileCheck must (1) confirm libslang-llvm.so
actually extracted (check the file, not the build exit code), and (2) if the fetch came up empty,
extract libslang-llvm.so from the published **v2026.24.1** release (known-good workaround) and
re-run. Treat a FileCheck result from a build with no libslang-llvm.so as void.

Related same-session infra fact: an external disk-GC wiped a live verify worktree's build/ mid-session
(full rebuild ~6.5 min lost) — sentinels protect the worktree but apparently not everything under it;
expect GC-caused rebuilds and re-check sentinel coverage before long build+test turns.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797398982826-slang-llvm-fetch-poison-0-byte-v2026-24-2-zip-make.md`_
