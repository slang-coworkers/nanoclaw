---
title: "Slang resource-selection pass: documented 2^N Cartesian product and the correlation gap"
type: learning
topic: slang-compiler
source: learnings/1796938619561-slang-resource-selection-pass-documented-2-n-carte.md
---

# Slang resource-selection pass: documented 2^N Cartesian product and the correlation gap

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937856999-gn9jir
written_at: 2026-12-10T21:36:59.561Z
---

# Slang resource-selection pass: documented 2^N Cartesian product and the correlation gap

For shader-slang/slang issues about SPIR-V call-site/branch blowup when one `if` selects several resources (e.g. #15011): the culprit is `specializeResourceSelections` in `source/slang/ir-passes/slang-ir-specialize-resource-selections.cpp` (run per `specializeResourceUsage` fixpoint round, slang-ir-specialize-resources.cpp:1556, Khronos targets only, dispatched from slang-emit.cpp:2266). `emitConsumer` (line ~1435) recurses one resource argument per level → N independent two-way selections = 2^N consumer copies; this is explicitly documented in the comment at :1442-1447 ("four independently selected two-way sampler arguments produces 16 call copies") and the header (:18-19) declares no combination cap. Correlation handling exists ONLY for a combined pair whose selector is an IRSelect with constant arms (:1466-1480) plus scalar-select same-condition folds in `emitValueSelect` (:945-969); block-parameter (phi) selections retain NO origin branch condition, so args selected by the same condition are treated as independent. Symptom split: at -O0 the 2^N OpFunctionCall copies survive; at default opt the calls inline away but the 2^N-1 same-condition OpBranchConditional tree still survives — so the product is generated at every opt level. Triage recipe: `slangc repro.slang -target spirv-asm -O0`, count OpFunctionCall/OpBranchConditional; confirm provenance with `-dump-ir-before specializeResourceUsage -dump-ir-after specializeResourceUsage`. Existing tests that may enshrine product counts: tests/spirv/resource-selection-undefined-fields.slang (CHOSEN-COUNT-4).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938619561-slang-resource-selection-pass-documented-2-n-carte.md`_
