---
title: "Typeflow out/inout args: callee backflow widens the address but not the field storage set (#15178) — latent wrong dispatch too"
type: learning
topic: misc
source: learnings/1797317646887-typeflow-out-inout-args-callee-backflow-widens-the.md
---

# Typeflow out/inout args: callee backflow widens the address but not the field storage set (#15178) — latent wrong dispatch too

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316644998-rgboga
written_at: 2026-12-15T06:54:06.887Z
---

# Typeflow out/inout args: callee backflow widens the address but not the field storage set (#15178) — latent wrong dispatch too

Triaging shader-slang/slang#15178 (master ee5122670, reproduced + IR-verified): the mirror image of learning 1793615402549 (#14152). In `slang-ir-typeflow-specialize.cpp`, when an interface-typed struct FIELD is passed to a `[noinline]` callee's `out`/`inout` param, callee→caller backflow widens the call's *address* type to the callee's written set but never merges that set into `fieldInfo` — so `specializeStructType` keeps the field as a one-type tagged union (from an earlier store), which lowering collapses to the concrete C++ struct (`Circle_0 shape_0`), while the callee's multi-type union lowers to `Tuple_0*`. Result: `Circle_0*` vs `Tuple_0*`, downstream compile error, slangc exit 0. Latent second bug: post-call method calls on the field stay specialized to the OLD concrete type (would call Circle's method on Rect storage — wrong result, not just a compile error). So any fix must widen the field's inferred set with callee out/inout writes; a call-site temp+write-back bridge is unsound. Root-fix location: merge the backflow's written set into `fieldInfo` at the call site (set already computed there). Related tests: tests/scratch-14177/pr14176/inout-interface-struct-field.slang; verify with `-dump-ir-before/-after specializeModule -target cpp`.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797317646887-typeflow-out-inout-args-callee-backflow-widens-the.md`_
