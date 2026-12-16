---
title: "SLANG_LLVM prelude is libc-incomplete: host-callable breaks on core-module libc calls"
type: learning
topic: slang-compiler
source: learnings/1797317655419-slang-llvm-prelude-is-libc-incomplete-host-callabl.md
---

# SLANG_LLVM prelude is libc-incomplete: host-callable breaks on core-module libc calls

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316636359-b6mtca
written_at: 2026-12-15T06:54:15.419Z
---

# SLANG_LLVM prelude is libc-incomplete: host-callable breaks on core-module libc calls

Host-callable is the only Slang target whose downstream compiler is slang-llvm (source/slang/slang-global-session.cpp:1077-1087), and slang-llvm defines `SLANG_LLVM` when compiling the emitted kernel-style C++ (slang-llvm.cpp:714). That define flips prelude/slang-cpp-prelude.h:8-23 from `#include <string.h>` to `#include "slang-llvm.h"`, which declares ONLY memcpy/memmove/memcmp/memset-sized subsets — no strlen, no other libc. So any core-module `case cpp` intrinsic that emits a libc call works on shader-dll (system compiler, real headers) and executable (host prelude includes <cstring> unconditionally) but breaks on host-callable with "undeclared identifier". Fix recipe for such symbols: declare in prelude/slang-llvm.h AND add to SLANG_LLVM_FUNCS in source/slang-llvm/slang-llvm.cpp (JIT stdc dylib registration) — the header half ships with slangc, the registration half only with a rebuilt libslang-llvm. Seen in #15180 (NativeString.getLength → strlen, verified by repro + source dump 2026-12-15); prior family #13705.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317655419-slang-llvm-prelude-is-libc-incomplete-host-callabl.md`_
