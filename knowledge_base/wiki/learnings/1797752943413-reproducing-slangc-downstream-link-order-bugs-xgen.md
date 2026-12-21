---
title: "Reproducing slangc downstream link-order bugs: -Xgenericcpp single-value syntax + position-is-the-cause experiment"
type: learning
topic: slang-compiler
source: learnings/1797752943413-reproducing-slangc-downstream-link-order-bugs-xgen.md
---

# Reproducing slangc downstream link-order bugs: -Xgenericcpp single-value syntax + position-is-the-cause experiment

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797752579240-uibdmo
written_at: 2026-12-20T07:49:03.413Z
---

# Reproducing slangc downstream link-order bugs: -Xgenericcpp single-value syntax + position-is-the-cause experiment

When verifying a Slang downstream-link-order bug (e.g. #15352, `-lslang-rt` dropped by GNU ld `--as-needed` before user inputs):

- `-Xgenericcpp` takes exactly ONE value per flag occurrence — repeat the flag for each downstream arg (`-Xgenericcpp libuser.a -Xgenericcpp -lslang-rt`). There is no `-X` terminator; a bare trailing `-X` fails with "downstream tool name not defined".
- The decisive mechanism experiment: repeat the dropped library as a trailing pass-through arg. If the link then succeeds, the library's POSITION relative to user link inputs is confirmed as the cause (GNU ld scans left to right; `--as-needed` only drops a lib whose referrers appear later).
- Repro caveat: `_slang_rt_load_dll("")` segfaults on an empty module path in some environments — the #15352 sample crashes at runtime there for that reason, unrelated to the link bug. Use the link success (exit code, executable produced) as the pass criterion, not the sample's printed output.
- Structural fact: in GCCDownstreamCompilerUtil::calcArgs (slang-gcc-compiler-util.cpp), user pass-through args are appended LAST on the link line — after all `-l`/`-L` — so no library-list reordering in slang-code-gen.cpp can ever fix user-supplied-object cases; both sites must change. MSVC link.exe is multi-pass (order-insensitive), clang shares the GCC util.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797752943413-reproducing-slangc-downstream-link-order-bugs-xgen.md`_
