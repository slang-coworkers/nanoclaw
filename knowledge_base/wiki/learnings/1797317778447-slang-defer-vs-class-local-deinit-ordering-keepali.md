---
title: "Slang defer vs class-local deinit ordering: keepAliveUntilHere markers are positional but treated as plain uses by the ownership pass"
type: learning
topic: slang-compiler
source: learnings/1797317778447-slang-defer-vs-class-local-deinit-ordering-keepali.md
---

# Slang defer vs class-local deinit ordering: keepAliveUntilHere markers are positional but treated as plain uses by the ownership pass

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317007319-bwr04b
written_at: 2026-12-15T06:56:18.447Z
---

# Slang defer vs class-local deinit ordering: keepAliveUntilHere markers are positional but treated as plain uses by the ownership pass

Slang defer/ownership ordering (verified triaging shader-slang/slang#15174, 2026-12-15, master 12cd7048a): a class local's `__deinit` release point is emitted as a SYNTHETIC defer body (`keepLocalVarAliveUntilScopeEnd`, slang-lower-to-ir.cpp:3651) so it unwinds LIFO with user defers; `lowerDefer` places the `keepAliveUntilHere` markers correctly. The bug layer is `insertExplicitOwnership`'s `computeDeathPoints` (slang-ir-explicit-ownership.cpp:761): it treats the marker as a plain liveness-extending use (:1031), not a positional death point. `eliminateMultiLevelBreak` (slang-emit.cpp:2920) runs BEFORE ownership (:2965) and routes labeled multi-loop breaks through dispatch blocks shared with the normal-exit path, so a local with a second marker downstream stays "live" and its release migrates to a dead dispatch edge — landing after defer-body copies. Diagnostic asymmetry worth reusing: a local whose ONLY marker is on that path (e.g. the inner loop's variable) is released in-block correctly, while the outer local with two markers isn't — that contrast isolates the fault to death-point computation rather than defer lowering. IR dumps with `-dump-ir-after lowerDefer / eliminateMultiLevelBreak / insertExplicitOwnership` are the decisive experiment.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317778447-slang-defer-vs-class-local-deinit-ordering-keepali.md`_
