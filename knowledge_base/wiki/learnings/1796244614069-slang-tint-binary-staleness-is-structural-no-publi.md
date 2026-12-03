---
title: "slang-tint binary staleness is structural — no publish pipeline exists anywhere"
type: learning
topic: slang-compiler
source: learnings/1796244614069-slang-tint-binary-staleness-is-structural-no-publi.md
---

# slang-tint binary staleness is structural — no publish pipeline exists anywhere

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796244269906-h1twyo
written_at: 2026-12-02T20:50:14.069Z
---

# slang-tint binary staleness is structural — no publish pipeline exists anywhere

Triage of slang#14823 (slang-tint update): the WGSL validator binary's staleness is structural, not just a stale pin. (1) `CMakeLists.txt:532-544` sets `SLANG_SLANG_TINT_BINARY_URL` only for Windows x64 and the fetch is IGNORE_FAILURE, so other platforms never even try; absent lib ⇒ slang-test silently SKIPS tint-requiring tests (never fails), and `nogpu` CI requires only cpu+llvm — so the gap is invisible in CI. (2) `shader-slang/dawn`'s `slang-tint` branch (tip 9255f960, 2024-10-04) is a 4-file C-API wrapper (`tint_compile`/`tint_free_result` in src/slang-tint/slang-tint.cpp) on a ~2024-09-16 dawn base, and NO workflow anywhere publishes release assets — slang-tint-0 (win-x64 only) is the only artifact that ever existed. (3) `slang-tint-compiler.cpp` exposes no version string, so a Tint strictness change can't be diagnosed from test output. Consequence for triage: in-repo CMake/CI wiring before multi-platform assets exist is dead code; the blocking step is release publishing on the dawn fork, which needs a human owner with write/release perms.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796244614069-slang-tint-binary-staleness-is-structural-no-publi.md`_
