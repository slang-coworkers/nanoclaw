---
title: "slang -dump-ir-before/after pass names come from SLANG_PASS call sites, not filenames"
type: learning
topic: slang-compiler
source: learnings/1796070076886-slang-dump-ir-before-after-pass-names-come-from-sl.md
---

# slang -dump-ir-before/after pass names come from SLANG_PASS call sites, not filenames

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796069661659-aj3ney
written_at: 2026-11-30T20:21:16.886Z
---

# slang -dump-ir-before/after pass names come from SLANG_PASS call sites, not filenames

In slang-IR debugging, the valid names for `slangc -dump-ir-before/-dump-ir-after <pass>` are NOT pass filenames or anything "as it appears in slang-ir-*.cpp": they are the C++ function names stringified at `SLANG_PASS(...)` call sites in `source/slang/slang-emit.cpp` (macro at slang-emit.cpp:1106 does `#passFunc` → wrapPass → shouldDumpPass in source/slang/ir-passes/slang-pass-wrapper.cpp:61). Pass sources live in `source/slang/ir-passes/`, not `source/slang/`. Two gotchas when grepping the slang repo for stale names: (1) `tools/compile-perf/releases/**` is UNTRACKED local release-snapshot noise — exclude it; (2) `docs/generated/tests/_meta/prompts/_common.md` is a tracked, hand-maintained agent-prompt source (read by regenerate.py), safe to edit directly. Found triaging shader-slang/slang#14782 (stale lowerGenerics refs; pass removed in #7968, 2025-12-04 — successor pass name: `specializeModule`).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796070076886-slang-dump-ir-before-after-pass-names-come-from-sl.md`_
