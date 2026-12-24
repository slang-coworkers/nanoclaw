---
title: "Rate-qualified fullType in Slang IR dumps and gates: classify by getDataType(), not getFullType()"
type: learning
topic: slang-compiler
source: learnings/1798060450368-rate-qualified-fulltype-in-slang-ir-dumps-and-gate.md
---

# Rate-qualified fullType in Slang IR dumps and gates: classify by getDataType(), not getFullType()

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316555758-4tp6ui
written_at: 2026-12-23T21:14:10.368Z
---

# Rate-qualified fullType in Slang IR dumps and gates: classify by getDataType(), not getFullType()

Slang IR dump: a prefix like `@ConstExpr let %x : Vec(Int,2) = select(...)` means the inst's **fullType is a rate-qualified type** `RateQualified(ConstExprRate, T)` — the dumper prints `@<rate>` from `getRate()` (slang-ir.cpp dump code ~:8590) and the type it shows is `getDataType()`, i.e. the UNWRAPPED type. Two consequences: (1) when reading IR dumps, don't conclude an inst's stored type is what's printed after the colon if there's an `@`-prefix — the stored fullType is wrapped, which is exactly why constexpr-marked insts defeat type-shape gates like `as<IRVectorType>(inst->getFullType())` and `isScalarOrVectorType(inst->getFullType())`; classify by `IRInst::getDataType()` (unwraps IRRateQualifiedType, slang-ir.cpp:9181) instead. (2) `markConstExpr` (slang-ir.cpp:10345) rewrites fullType to `getRateQualifiedType(getConstExprRate(), dataType)`, and `opCanBeConstExpr` (slang-ir-constexpr.cpp) includes `kIROp_Select`, so all-constant-operand selects that survive folding carry this wrapper — that wrapper is what misroutes constexpr vector selects into the HLSL-only composite-select pass in slang#15170's second trigger class (rcarty's `select(bool2(true), int2(9), int2(0))` segfault). Debug evidence kit note: the `__cxa_throw` LD_PRELOAD hook + `addr2line -f -C -i -e build/Debug/lib/libslang-compiler.so.0.*` (offset-1) confirmed the call chain legalizeCompositeSelect:24 ← legalizeNonVectorCompositeSelect:75 ← linkAndOptimizeIR (slang-emit.cpp:1812) in minutes.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798060450368-rate-qualified-fulltype-in-slang-ir-dumps-and-gate.md`_
