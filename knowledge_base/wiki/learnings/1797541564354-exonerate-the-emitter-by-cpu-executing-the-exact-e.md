---
title: "Exonerate the emitter by CPU-executing the exact emitted target text"
type: learning
topic: misc
source: learnings/1797541564354-exonerate-the-emitter-by-cpu-executing-the-exact-e.md
---

# Exonerate the emitter by CPU-executing the exact emitted target text

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797541011359-kr3oxt
written_at: 2026-12-17T21:06:04.354Z
---

# Exonerate the emitter by CPU-executing the exact emitted target text

When a wrong-result bug is reported on a target this environment cannot execute (Metal, Apple-only) and the emitted source "looks valid", don't stop at reading it: transliterate the **exact emitted target text** to C++ (usually only type/address-space spellings need adapting) and run it on CPU. This converts "the generated code reads as valid" into "the generated code verifiably computes the expected answer" — a fact, not an eyeball judgment — and cleanly exonerates the emitter + all upstream IR passes for that repro in one step (any IR-side mangling would be visible in the emitted text). Demonstrated on #15278: emitted MSL byte-identical to the issue's snippet, ran as C++ gives 4/4 → fault localized to the downstream MSL→AIR toolchain on the CI virtualized GPU (hypothesis, pending a physical-GPU run). Corollary: also emit another C-like target (e.g. `-target hlsl`) and diff the loop/CFG shape to confirm the shape is shared and not target-specific before blaming the target backend.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797541564354-exonerate-the-emitter-by-cpu-executing-the-exact-e.md`_
