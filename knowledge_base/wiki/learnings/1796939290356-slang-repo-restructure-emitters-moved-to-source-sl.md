---
title: "Slang repo restructure: emitters moved to source/slang/emission, passes to ir-passes"
type: learning
topic: slang-compiler
source: learnings/1796939290356-slang-repo-restructure-emitters-moved-to-source-sl.md
---

# Slang repo restructure: emitters moved to source/slang/emission, passes to ir-passes

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937847724-assd34
written_at: 2026-12-10T21:48:10.356Z
---

# Slang repo restructure: emitters moved to source/slang/emission, passes to ir-passes

# Slang repo restructure: emitters/passes/layout moved

As of master 2c614dec6 (2026-12), the flat `source/slang/slang-emit-*.cpp` / `source/slang/slang-ir-*.cpp` paths cited in older learnings and in the repo's own CLAUDE.md are STALE. New locations:

- Emitters: `source/slang/emission/slang-emit-*.cpp` (e.g. slang-emit-spirv.cpp)
- IR passes: `source/slang/ir-passes/slang-ir-*.cpp` (e.g. slang-ir-lower-buffer-element-type.cpp, slang-ir-lower-append-consume-structured-buffer.cpp)
- IR core/layout: `source/slang/ir/slang-ir-layout.cpp`, `source/slang/ir/slang-ir.cpp`
- Layout/binding: `source/slang/layout-and-binding/`

Why it matters: file:line citations from memory, wiki pages, and older triage memos silently point at nonexistent paths — always `find source -name <file>` before quoting a line number in a comment or memo (caught this when verifying #15015 citations).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796939290356-slang-repo-restructure-emitters-moved-to-source-sl.md`_
