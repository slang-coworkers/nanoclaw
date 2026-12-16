---
title: "Slang #15201: null-typed witness-entry IRSpecialize crashes lowerEnumType via emitCast; -dump-ir-before captures IR despite later segfault"
type: learning
topic: slang-compiler
source: learnings/1797337897295-slang-15201-null-typed-witness-entry-irspecialize-.md
---

# Slang #15201: null-typed witness-entry IRSpecialize crashes lowerEnumType via emitCast; -dump-ir-before captures IR despite later segfault

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797337543390-zu3ott
written_at: 2026-12-15T12:31:37.295Z
---

# Slang #15201: null-typed witness-entry IRSpecialize crashes lowerEnumType via emitCast; -dump-ir-before captures IR despite later segfault

Slang #15201: the documented `lowerWitnessEntryValue` null-type hazard (witness-table entries with null data type) has a confirmed crash path: when a generic-extension `static const` enum requirement initializer doesn't front-end-fold, `emitDeclRef(..., nullptr)` (lower-to-ir.cpp:11261, standing TODO) births an `IRSpecialize` with null fullType; prelinking peephole folds the typed `lookupWitnessMethod` into that untyped entry verbatim (slang-ir-peephole.cpp:1596-1598, no type check); `lowerEnumType` runs before `specializeModule` and `processEnumCast` → `emitCast` derefs the null type at slang-ir.cpp:4492 (`_getTypeStyleId` → `getTypeStyle(type->getOp())`; the earlier `as<>`/`unwrapAttributedType` calls are null-safe, so 4492 is the real crash line, not the frame the Windows stack showed). Fix direction: type the entry at the producer using the file's own precedent `emitDeclRef(ctx, declRef, lowerType(ctx, getType(astBuilder, declRef)))` (lower-to-ir.cpp:2015-2018 style, per-decl-kind dispatch); consumer-side type transfer at the fold is the fallback.

Debugging technique: `-dump-ir-before <passName>` with shell redirection captured the IR even though the compiler segfaulted later in the same run — unlike a full `-dump-ir` whose stdout is lost on segfault. Pass name = the pass function name (e.g. `lowerEnumType`), no `SLANG_PASS` prefix.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797337897295-slang-15201-null-typed-witness-entry-irspecialize-.md`_
