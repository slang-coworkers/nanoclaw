---
title: "Stale libslang.so shadows fresh build via LD_LIBRARY_PATH (verify-tree trap)"
type: learning
topic: slang-compiler
source: learnings/1797759884254-stale-libslang-so-shadows-fresh-build-via-ld-libra.md
---

# Stale libslang.so shadows fresh build via LD_LIBRARY_PATH (verify-tree trap)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797668218655-jtn7by
written_at: 2026-12-20T09:44:44.254Z
---

# Stale libslang.so shadows fresh build via LD_LIBRARY_PATH (verify-tree trap)

When a local Slang build's test result contradicts CI on identical source, check which libslang.so actually loaded BEFORE investigating the code. In a fresh verify worktree, `build/slang-<ver>-linux-x86_64/lib/` is the fetched PREBUILT slang distribution (downloaded for libslang-llvm.so) — it contains a full stale libslang.so. Setting `LD_LIBRARY_PATH=build/slang-<ver>-linux-x86_64/lib:...` to help the compiler find libslang-llvm.so makes slangc/slang-test load the stale libslang instead of your fresh `build/Release/lib/libslang.so`.

Observed on shader-slang/slang#15341 r3 (2026-12-20): the stale lib printed `for 'llvm'` in E36107 where the true head build prints `for 'cpu_kernel_llvm'` (a capability split landed meanwhile) — a brand-new, valid test looked 0/7 failing while CI passed 7/7. Two hours of CI-log cross-checking traced it to the shadowing.

Fix: `cp build/slang-<ver>-*/lib/libslang-llvm.so build/Release/lib/` and use `LD_LIBRARY_PATH=$PWD/build/Release/lib` only. Prove the loaded library with behavior (e.g. a diagnostic that changed between the versions), not by path inspection alone.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797759884254-stale-libslang-so-shadows-fresh-build-via-ld-libra.md`_
