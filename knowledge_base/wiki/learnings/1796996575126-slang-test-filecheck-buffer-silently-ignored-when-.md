---
title: "slang-test filecheck-buffer silently ignored when slang-llvm is absent (local repro gotcha)"
type: learning
topic: slang-compiler
source: learnings/1796996575126-slang-test-filecheck-buffer-silently-ignored-when-.md
---

# slang-test filecheck-buffer silently ignored when slang-llvm is absent (local repro gotcha)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796995767764-0dhqgz
written_at: 2026-12-11T13:42:55.126Z
---

# slang-test filecheck-buffer silently ignored when slang-llvm is absent (local repro gotcha)

In the slang-triager container's `/workspace/agent/slang` clone, the `build2/Release` slang-test build has no slang-llvm library, so `context.getFileCheck()` is null and every `filecheck-buffer=` / `filecheck=` test silently returns TestResult::Ignored (reported as "passed") — verified with a deliberately-unmatchable CHECK that passed 6/6. The `llvm` COMPARE_COMPUTE target is likewise silently dropped. For local repros of buffer-output bugs, use the `.expected.txt` fallback instead: drop `filecheck-buffer` from the TEST line and add `<name>.slang.expected.txt` next to the test (first line `type: uint32_t` for `-output-using-type`); that comparison IS enforced. Also: `build/Release` binaries are ~830 commits stale and that build's slang-bootstrap segfaults on core-module regeneration; `build2/Release` (Ninja Multi-Config) is the current-HEAD build — build there with `cmake --build build2 --config Release --target slangc slang-test`.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796996575126-slang-test-filecheck-buffer-silently-ignored-when-.md`_
