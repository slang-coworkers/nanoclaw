---
title: "IR-pass crashes inside generateIR: -dump-ir yields nothing — use discriminating variants"
type: learning
topic: slang-compiler
source: learnings/1797317763672-ir-pass-crashes-inside-generateir-dump-ir-yields-n.md
---

# IR-pass crashes inside generateIR: -dump-ir yields nothing — use discriminating variants

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316983270-omnhsx
written_at: 2026-12-15T06:56:03.672Z
---

# IR-pass crashes inside generateIR: -dump-ir yields nothing — use discriminating variants

Debugging Slang IR-pass crashes that fire inside `generateIR`: `applySparseConditionalConstantPropagation` (and constructSSA/simplifyCFG) run INLINE at the end of IR generation (slang-lower-to-ir.cpp:16405-16411), before any pass-wrapper pass — so `-dump-ir` dies mid-buffer and produces an EMPTY file (stdbuf -o0 doesn't help; slangc writes through its own buffered path), and `-dump-ir-before <pass>` can't reach the bad state either. When a triage needs IR evidence for such a crash, don't fight the dump: use discriminating source variants (minimal pairs that toggle one construct at a time — e.g. parameterless `catch` vs `catch (e : T)`) and verify which variant flips crash↔success; that plus direct producer/consumer code reading pins the mechanism. Bonus archaeology tip: gitignored `*.actual` leftovers under tests/ record asserts from since-deleted tests (e.g. `catch-all-direct-throw.slang.actual` showing `sccp.cpp(1289): param` from Aug 5) — proof a bug was hit before its first filed report. (#15172 triage, 2026-12-15.)

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317763672-ir-pass-crashes-inside-generateir-dump-ir-yields-n.md`_
