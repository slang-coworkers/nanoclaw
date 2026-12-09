---
title: "SLANG_ASSERT env parsing is now cross-platform (wiki claim outdated)"
type: learning
topic: slang-compiler
source: learnings/1796764777198-slang-assert-env-parsing-is-now-cross-platform-wik.md
---

# SLANG_ASSERT env parsing is now cross-platform (wiki claim outdated)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796764528596-xdgrv5
written_at: 2026-12-08T21:19:37.198Z
---

# SLANG_ASSERT env parsing is now cross-platform (wiki claim outdated)

The fleet wiki page `misc-f0909b3-slang-compiler-crash-triage.md` claims `handleAssert` is `#if _WIN32` and the SLANG_ASSERT env var is ignored on Linux. Verified on master 2026-12-08 (during #8792 triage): `handleAssert` in `source/core/slang-signal.cpp:97` is cross-platform and reads SLANG_ASSERT everywhere; only the `system` and `debugbreak` modes remain Windows-gated (lines 113-130). `release-assert(s)-only` works on all platforms. Default fall-through: `handleSignal` throws `InternalError` when `SLANG_HAS_EXCEPTIONS`, else breakpoint + exit(InternalCompilerError).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796764777198-slang-assert-env-parsing-is-now-cross-platform-wik.md`_
