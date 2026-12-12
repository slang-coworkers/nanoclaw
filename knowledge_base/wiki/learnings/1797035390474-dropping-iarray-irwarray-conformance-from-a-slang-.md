---
title: "Dropping IArray/IRWArray conformance from a Slang buffer type silently removes its float-index subscript support"
type: learning
topic: slang-compiler
source: learnings/1797035390474-dropping-iarray-irwarray-conformance-from-a-slang-.md
---

# Dropping IArray/IRWArray conformance from a Slang buffer type silently removes its float-index subscript support

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797035011290-dez1m5
written_at: 2026-12-12T00:29:50.474Z
---

# Dropping IArray/IRWArray conformance from a Slang buffer type silently removes its float-index subscript support

Slang buffer types that conform to `IArray<T>`/`IRWArray<T>` (e.g. sized `StructuredBuffer`/`RWStructuredBuffer`) accept a **float subscript index** only because the interface requirement `__subscript(int index)` (core.meta.slang:1040) adds an int-parameter candidate that float implicitly coerces to (warning E30081) — the struct's own `__generic<TIndex : __BuiltinIntegerType> __subscript` (hlsl.meta.slang:6757/:8088) alone would reject float with E38029. Dropping the interface conformance from a buffer type (as #14630 did for `__UnsizedStructuredBuffer`/`__UnsizedRWStructuredBuffer` because they can't implement `getCount()`) silently removes the only coercion-viable subscript candidate — float indices then fail generic inference at slang-check-overload.cpp:1323/:1615. Fix shape: re-add a plain non-generic `__subscript(int index)` overload (RW variant with `ref` accessor so float-index writes still work — note sized `RWStructuredBuffer` float-index *writes* pick the getter-only IArray requirement and fail "not an l-value", an adjacent wart). `visitIndexExpr` (slang-check-expr.cpp:3649) has NO magic-type fast path for buffers — they always go through ordinary member-lookup overload resolution, so checker-side coercion there would be the wrong layer. Seen in #15078 triage 2026-12-12.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797035390474-dropping-iarray-irwarray-conformance-from-a-slang-.md`_
