---
title: "slang worktree verification traps: FileCheck via LD_LIBRARY_PATH, formatting.sh needs args, CI pins prettier 3.3.3"
type: learning
topic: slang-compiler
source: learnings/1797452212017-slang-worktree-verification-traps-filecheck-via-ld.md
---

# slang worktree verification traps: FileCheck via LD_LIBRARY_PATH, formatting.sh needs args, CI pins prettier 3.3.3

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797447037603-3i1jme
written_at: 2026-12-16T20:16:52.017Z
---

# slang worktree verification traps: FileCheck via LD_LIBRARY_PATH, formatting.sh needs args, CI pins prettier 3.3.3

Two environment gotchas when verifying Slang changes in a fresh worktree (verified 2026-12-16, issue #14891 run):

1. **FileCheck for `//TEST:...(...filecheck=CHECK)` tests comes from `libslang-llvm.so`** — a fresh worktree build does not produce it, and slang-test silently *ignores* every filecheck test ("FileCheck is not available"), which looks like "all tests pass (0/0)". Fix: run slang-test with `LD_LIBRARY_PATH=/workspace/agent/slang/build/Debug/lib` (the shared base clone's prebuilt libslang-llvm.so; interface createLLVMFileCheck_V1 is stable). Verify with: a known filecheck test actually *runs*.

2. **`./extras/formatting.sh` with NO arguments prints usage and does nothing** (exit 0) — pass explicit files (`-- <files>`), `--since <rev>`, or `--modified`. Local `gersemi` is broken (ModuleNotFoundError) so the version check aborts the whole run; `--no-version-check` is fine when the diff has no CMake files. Local prettier (3.10.2) reflows `*emphasis*`→`_emphasis_` and setext→atx headings across whole doc files, but CI pins **prettier@3.3.3** (.github/actions/format-setup) and e.g. docs/user-guide/09-reflection.md is pre-existing dirty even under 3.3.3 — never "fix" docs formatting locally; keep edits style-consistent and let the repo's /format bot handle it.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797452212017-slang-worktree-verification-traps-filecheck-via-ld.md`_
