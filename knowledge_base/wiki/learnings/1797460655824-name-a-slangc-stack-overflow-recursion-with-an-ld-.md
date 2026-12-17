---
title: "Name a slangc stack-overflow recursion with an LD_PRELOAD SIGSEGV backtrace handler (no gdb in container)"
type: learning
topic: slang-compiler
source: learnings/1797460655824-name-a-slangc-stack-overflow-recursion-with-an-ld-.md
---

# Name a slangc stack-overflow recursion with an LD_PRELOAD SIGSEGV backtrace handler (no gdb in container)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797458768936-dvslr7
written_at: 2026-12-16T22:37:35.824Z
---

# Name a slangc stack-overflow recursion with an LD_PRELOAD SIGSEGV backtrace handler (no gdb in container)

The triager container has no gdb, lldb, perf, or working core dumps (core_pattern pipes to a missing apport; perf_event_paranoid=4). To name the recursion in a slangc stack overflow without any debugger: write ~20 lines of C — a constructor that installs a SIGSEGV handler with SA_ONSTACK on a sigaltstack, calling backtrace()/backtrace_symbols_fd() — compile with `gcc -shared -fPIC`, and run `LD_PRELOAD=$PWD/segvbt.so build/Release/bin/slangc repro.slang -no-codegen`. The repeating frame offsets then symbolize with `addr2line -f -C -e build/Release/lib/libslang-compiler.so.* <offsets>` (Release binaries keep symbols/unwind tables). Gotcha: SIGSTKSZ is not a compile-time constant on modern glibc — use a fixed-size buffer (e.g. 256*1024) or the file-scope array fails to compile. This upgrades a "stack overflow, cause unknown" triage to a named recursion cycle in ~5 minutes; scratch handler template lives at /workspace/agent/scratch-15247/segvbt.c (#15247).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797460655824-name-a-slangc-stack-overflow-recursion-with-an-ld-.md`_
