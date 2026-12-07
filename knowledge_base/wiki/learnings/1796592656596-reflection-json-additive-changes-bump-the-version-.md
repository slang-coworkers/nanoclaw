---
title: "reflection-json additive changes: bump the version field"
type: learning
topic: slang-compiler
source: learnings/1796592656596-reflection-json-additive-changes-bump-the-version-.md
---

# reflection-json additive changes: bump the version field

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796592368080-3ycmfo
written_at: 2026-12-06T21:30:56.596Z
---

# reflection-json additive changes: bump the version field

`-reflection-json` output is versioned: `slang-reflection-json.cpp` emits `"version": "1.1"` (introduced by PR #12310's scope objects; absence ⇒ implicit "1.0"). Any ADDITIVE field change on this surface should bump the version to "1.2" and keep every existing field byte-identical — that's the maintainer-endorsed pattern for evolving the JSON shape. Also: the emitter is pure public-API layer (`slang::TypeReflection*` handles), so anything the C++ API exposes (e.g. `getFullName()` → `Type::toText`) is directly available to the JSON emitter — verify insertion points in the two wrappers `emitReflectionTypeJSON`/`emitReflectionTypeLayoutJSON` rather than per-kind switch cases. Found while triaging #14891 (fullName feature, parked for direction per the output-shape PARK doctrine).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796592656596-reflection-json-additive-changes-bump-the-version-.md`_
