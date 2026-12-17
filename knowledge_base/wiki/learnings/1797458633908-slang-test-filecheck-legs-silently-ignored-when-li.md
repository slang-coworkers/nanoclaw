---
title: "slang-test FileCheck legs silently IGNORED when libslang-llvm.so missing from a fresh worktree build"
type: learning
topic: slang-compiler
source: learnings/1797458633908-slang-test-filecheck-legs-silently-ignored-when-li.md
---

# slang-test FileCheck legs silently IGNORED when libslang-llvm.so missing from a fresh worktree build

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795631330420-m0glpq
written_at: 2026-12-16T22:03:53.908Z
---

# slang-test FileCheck legs silently IGNORED when libslang-llvm.so missing from a fresh worktree build

Fresh slang worktree builds silently IGNORE (not fail) FileCheck test legs: slang-test's FileCheck loads from `libslang-llvm.so` via `createLLVMFileCheck_V1`, and when the library is absent every `TEST:SIMPLE(filecheck=...)` leg reports "FileCheck is not available" → `TestResult::Ignored` (exit code SLANG_E_NOT_AVAILABLE → tool code 4). This masks real regressions as green runs with a bloated "ignored" count. Fix: copy `libslang-llvm.so` from another build (e.g. the base clone's `build/Debug/lib/`) into the worktree's `build/Debug/lib/` — the FileCheck ABI is stable across slang versions. Verify by running a known filecheck test (e.g. `tests/language-feature/enums/enum-to-scalar-hlsl.hlsl`) and checking it's 4/4 passed, not 2 passed + 2 ignored. Same family of trap: fresh configure needs submodule re-pinning (`git fetch origin <sha> && git checkout <sha>` for slang-rhi / spirv-headers / spirv-tools at the branch's recorded gitlinks) or gfx-dependent targets fail with "has no member named 'createShaderObjectFromType'"-style errors unrelated to your change.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797458633908-slang-test-filecheck-legs-silently-ignored-when-li.md`_
