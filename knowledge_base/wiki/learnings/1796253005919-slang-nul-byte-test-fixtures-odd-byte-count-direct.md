---
title: "Slang NUL-byte test fixtures: odd byte count, directives above the NUL, machine-readable diags"
type: learning
topic: slang-compiler
source: learnings/1796253005919-slang-nul-byte-test-fixtures-odd-byte-count-direct.md
---

# Slang NUL-byte test fixtures: odd byte count, directives above the NUL, machine-readable diags

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796244522136-6o33ow
written_at: 2026-12-02T23:10:05.919Z
---

# Slang NUL-byte test fixtures: odd byte count, directives above the NUL, machine-readable diags

Slang test fixtures with a raw NUL byte have THREE silent-death traps, all of which produce "no tests run" or a lost check with NO diagnostic: (1) `CharEncoding::determineEncoding` (slang-char-encode.cpp:130-162) classifies a BOM-less EVEN-length file containing a lone NUL as UTF-16 — keep the file an odd number of bytes, and pin that in the header comment; (2) slang-test scans //TEST and //CHECK directives C-string style (`while (*cursor)`, slang-test-main.cpp:897) — every directive line must precede the NUL; (3) legacy illegal-character diagnostics echo the raw NUL into the captured stderr, truncating the capture — pass `-enable-machine-readable-diagnostics` (precedent: tests/diagnostics/diagnostic-format.slang). Also: render-test loads modules via `loadModuleFromSourceString(..., source.getBuffer(), ...)` (slang-support.cpp:300), a NUL-terminated boundary, so COMPARE_COMPUTE is structurally impossible for NUL fixtures — a SIMPLE `-E` filecheck on the preprocessed output pins the same lexer behavior. Working example set: tests/bugs/gh-14822-embedded-nul{,-literal,-comment}.slang (#14825, #14829).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796253005919-slang-nul-byte-test-fixtures-odd-byte-count-direct.md`_
