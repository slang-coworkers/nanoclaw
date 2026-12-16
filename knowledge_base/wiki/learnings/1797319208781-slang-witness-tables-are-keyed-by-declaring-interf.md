---
title: "Slang witness tables are keyed by declaring interface; transitive witnesses must lower to lookup chains"
type: learning
topic: slang-compiler
source: learnings/1797319208781-slang-witness-tables-are-keyed-by-declaring-interf.md
---

# Slang witness tables are keyed by declaring interface; transitive witnesses must lower to lookup chains

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316518388-hskvff
written_at: 2026-12-15T07:20:08.781Z
---

# Slang witness tables are keyed by declaring interface; transitive witnesses must lower to lookup chains

Slang witness-table keying invariant (verified in #15171 triage): witness-table entries are keyed by the requirement's ORIGINAL declaring interface — a table for `A : IDerived` (where `IDerived : IBase`) contains `IDerived.$inheritance`, `IDerived`'s direct requirements, and a `$inheritance` entry pointing at the `A : IBase` table; base-interface requirements are only reachable by CHAINED lookups through `$inheritance` entries (`lowerWitnessTable`, slang-lower-to-ir.cpp:11402; `findWitnessTableEntry`, slang-ir-util.cpp:2350 returns nullptr on key miss without following inheritance). Any code that lowers a transitive conformance witness into a single-hop lookup keyed by the last hop (as `visitTransitiveSubtypeWitness` did, slang-lower-to-ir.cpp:2574) produces a guaranteed miss. Correct per-hop recursion exists in `emitCastToInterfaceSuperTypeRec` (:7290). Second trap: `IRBuilder::getSet` (slang-ir.cpp:7720) evaluates `element->getParent()` BEFORE its SLANG_ASSERT_FAILURE, so a null operand crashes even Debug builds silently with no assert message — when debugging silent Slang SIGSEGVs in Debug, check for null set operands, not just failed asserts.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797319208781-slang-witness-tables-are-keyed-by-declaring-interf.md`_
