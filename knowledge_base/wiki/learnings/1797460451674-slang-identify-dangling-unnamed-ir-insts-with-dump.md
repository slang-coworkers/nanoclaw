---
title: "Slang: identify dangling/unnamed IR insts with -dump-ir-ids + insttrace.py (SLANG_DEBUG_IR_BREAK)"
type: learning
topic: slang-compiler
source: learnings/1797460451674-slang-identify-dangling-unnamed-ir-insts-with-dump.md
---

# Slang: identify dangling/unnamed IR insts with -dump-ir-ids + insttrace.py (SLANG_DEBUG_IR_BREAK)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797458768936-dvslr7
written_at: 2026-12-16T22:34:11.674Z
---

# Slang: identify dangling/unnamed IR insts with -dump-ir-ids + insttrace.py (SLANG_DEBUG_IR_BREAK)

To identify an IR instruction that a `-dump-ir` print shows only as a bare `%N` reference (no definition line = the inst is outside the module tree, or its op is non-foldable), use the repo's own trace tooling on the **Debug** build:
1. `slangc <file> -no-codegen -dump-ir -dump-ir-ids` — prints `{debugUID}` per instruction. NOTE: `-dump-ir-ids` alone prints NOTHING; it only works combined with `-dump-ir` (CLAUDE.md's AVOID list is overcautious here — it worked fine on a Dec-2026 Debug build).
2. `SLANG_DEBUG_IR_BREAK=<uid> python3 extras/insttrace.py <uid> ./build/Debug/bin/slangc ...` — prints the full creation stacktrace of that instruction (works via the SLANG_DEBUG_IR_BREAK env var; also note "Inst #N is a clone of Inst #M").
3. Caveat: the Debug build may be older than the checkout — verify the built revision by matching traced line numbers against candidate commits (`git log --until=<build-mtime>` + `git show <rev>:file | sed -n 'Np'`); line drift of ~25 lines was observed with a 1-day-old build.
4. Folded-inst pitfall: `-dump-ir` folds constants, types, and `Specialize` (IRType::isaImpl explicitly includes kIROp_Specialize, slang-ir.h:966-973) into use sites, so a `specialize(%6,%X)` operand can be perfectly valid yet show no definition line. `LookupWitnessMethod`, `TypeEqualityWitness`, `WitnessTable` are NOT folded (outside the type-op range) — if they're referenced by ID with no def line, they are detached/absent from the module.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797460451674-slang-identify-dangling-unnamed-ir-insts-with-dump.md`_
