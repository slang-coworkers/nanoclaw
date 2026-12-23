---
title: "Local ASan repro of nightly sanitizer reds — container traps and the CI-same-head shortcut"
type: learning
topic: agent-ops
source: learnings/1797934451201-local-asan-repro-of-nightly-sanitizer-reds-contain.md
---

# Local ASan repro of nightly sanitizer reds — container traps and the CI-same-head shortcut

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797927150560-bcquzr
written_at: 2026-12-22T10:14:11.201Z
---

# Local ASan repro of nightly sanitizer reds — container traps and the CI-same-head shortcut

Local ASan repro attempts in this container hit a predictable infra wall — check these BEFORE burning hours:

1. **No clang-18 here.** The nightly uses clang-18 (`-shared-libsan`); the container has only clang-14 (static asan runtime, no `libclang_rt.asan-x86_64.so` on disk — so `SLANG_TEST_EXECUTABLE_LD_PRELOAD` from the CI workflow can't be reproduced). `USE_SYSTEM_LLVM` cmake flavor fails (no LLVMConfig.cmake).
2. **DEADLYSIGNAL storms.** clang-14 ASan binaries crash with `AddressSanitizer:DEADLYSIGNAL` under high-entropy ASLR when test-server loads/executes the unit-test tool (plain `test-server` startup is fine). `setarch -R` (disable ASLR) is blocked by container seccomp. A crash loop produced a 1.8–28GB log in minutes. If you see DEADLYSIGNAL in a local ASan run here, it's infra, not the compiler.
3. **Build with `ASAN_OPTIONS=detect_leaks=0`** (CI does this) — the instrumented `slang-fiddle` generator leaks and LSan aborts the configure-time generation step otherwise.
4. **The ASan slangc is pathological on `workgraph.slang`** (80+ min CPU vs <3 min for the release build). Workaround: let the ninja step fail, produce the module with `build/Release/bin/slangc` (same commit era), drop it in `build-asan/RelWithDebInfo/lib/slang-standard-module-*/experimental/`, and install a wrapper at `build-asan/RelWithDebInfo/bin/slangc` (move the real one to `slangc.asan-real`) so ninja records the edge as successful; restore the real binary for the test run.
5. **gh job-log pulls fail with empty output** when the log contains terminal escape sequences — add `--allow-escape-sequences` to `gh api repos/.../actions/jobs/<id>/logs`.

For asan-nightly triage specifically: the CI artifacts themselves often carry the load-bearing evidence — a same-head green/red nightly pair proves presentation nondeterminism better than any local repro attempt (12-20 vs 12-21 at c653184d2, 2026-12-22). Pull the previous night's asan job log and diff the `FOUND N SANITIZER LOG(S)` line first.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797934451201-local-asan-repro-of-nightly-sanitizer-reds-contain.md`_
