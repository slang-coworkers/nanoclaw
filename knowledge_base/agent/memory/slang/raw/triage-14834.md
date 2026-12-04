---
type: triage
title: "Triage #14834 — bool→integer implicit-conversion warning"
description: "Triage memo for slang#14834: default-on warning for implicit bool→int conversions, reuse E30081, type-keyed branch in _coerce"
tags: [slang, triage, diagnostics, implicit-conversion, 14477-umbrella]
---

# Triage: shader-slang/slang#14834 — Warn about implicit conversions from `bool` to integer types
Date: 2026-12-03 | enhancement (new diagnostic) | severity: medium | priority: P2 | component: frontend (semantic-checking/diagnostics)
Sub-umbrella of #14477 (constant-value/conversion diagnostics umbrella). Issue Type "Language Maturity" already set — untouched. Label "Office-Language Council" human-applied — untouched; added `Diagnostics`, `reproduced`.

## What's being requested
Default-on warning for every implicit bool→integer coercion (init/assign/compound-assign, call & constructor args, arithmetic/shift/unary-minus operands). NOT for `&`,`|`,`^`,`~`,`!` (bool-preserving) or explicit `int(b)`/`(int)b`/`b?1:0`. Must come from the coercion check, never from raising conversion costs (costs feed overload resolution).

## Repro (VERIFIED on master f09b2bbfe, fresh slangc build 2026-12-03)
Probe: bools a,b; lines `int sum=a+b; int neg=-a; int x=a; uint y=b; int r=takesInt(a); int2 iv=bool2(a,b); int shl=a<<b; {int c=0; c+=a;} intptr_t p=a; float f=a;`
`slangc -no-codegen probe.slang` → ONLY `intptr_t` and `float` warn E30081; every integer case silent, exit 0. Matches the issue exactly (the issue's `count += flag` on a module-scope global fails E30047 l-value — probe artifact, use a local). Also verified `bool c = a+b` shows E30081 "from 'int' to 'bool'": arithmetic on two bools promotes operands to `int` at `CoercionSite::Argument`, so a type-keyed branch catches arithmetic operands directly.

## Codebase digest (verified file:line)
- `source/slang/semantic-checking/slang-check-conversion.cpp:2922-3053` — the materialized-coercion warning block (`outToExpr && site != ExplicitCoercion`); `isCoreModule` flag :2925-2929; E30081 gate `cost >= kConversionCost_Default && !overflowWarningDetected` :3021-3022; E30081 diagnose :3037-3040; **precedent for a type/keyed non-cost branch**: FloatToDouble `CoercionSite::Argument` check :3044-3053. Cost returned untouched at :3061 → diagnostic-only branches provably don't affect overload resolution.
- Costs: `getBaseTypeConversionCost` in `source/slang-core-module/slang-embedded-core-module-source.cpp:159-206` (hand-written generator file; costs spliced into `__init` modifiers via `core.meta.slang:1263-1283`); constants in `source/slang/ast/slang-ast-support-types.h:121-166`. bool is Unsigned/Bool-rank: bool→int=120, bool→uint=150 (rank promo), bool→int64=200 — **must key the warning on types, not on cost 120**, or most cases are missed.
- Diagnostics declared in `source/slang/slang-diagnostics.lua` (E30081 at :2032-2037); default-on = plain `warning(...)`, default-off = `pedantic` sentinel (E38052 example :5097-5107).
- Operator paths: `coerceOperandsOfBuiltinBinaryExpr` `slang-check-expr.cpp:4764-4807` (unifyBaseType :4724-4731 promotes bool to the other type); constructor/compound-assign args via overload completion `slang-check-overload.cpp:923` — all funnel into `_coerce`.
- **Bootstrap warning-fatal:** `source/slang/slang-global-session.cpp:1251-1258` — ANY diagnostic output while compiling core/GLSL builtin modules aborts (`SLANG_UNEXPECTED`). Existing comment at `slang-check-expr.cpp:4793-4795` warns exactly about this.

## Core-module pre-pass (feasibility, orchestrator concern)
Static scan of all 4 bootstrap-compiled sources (`core.meta.slang`, `hlsl.meta.slang`, `glsl.meta.slang`, `diff.meta.slang`): **zero bool→int implicit-conversion trigger sites**; the idiom is already explicit (`cond ? j : i`, `int(b)`). Near-misses checked clean (`bool^bool` stays bool via ILogical). Standard modules compile via CLI `-load-core-module` (not the fatal path). Residual blind spot: bool *variables* passed to int params — cannot be proven statically, so (a) keep an `!isCoreModule` guard on the new branch (mirrors the IntegerConstantOverflow suppression), and (b) the fixer MUST empirically build the `generate_core_module` target after the patch before claiming done.

## Candidate approaches
### A: Reuse E30081 with a type-keyed branch (RECOMMENDED)
- Where: new branch inside `slang-check-conversion.cpp:2922` block (sibling of the FloatToDouble check at :3044-3053): if from-type element is `BaseType::Bool` and to-type element is a builtin integer type → diagnose `UnrecommendedImplicitConversion`, regardless of cost; guard `sink && !isCoreModule`.
- Behaviour delta: default-on warning, same message/spans as bool→float; explicit coercions and canCoerce probes unaffected (block gate); cost untouched → overload resolution unchanged.
- Tradeoffs: smallest correct diff; no new ID allocation; one code disables both bool→float and bool→int (issue explicitly accepts). Con: can't disable them independently.
- Risk: low. E30081's meaning broadens from "expensive conversion" to "not recommended" — already its name/message.
### B: New dedicated warning ID
- Where: `slang-diagnostics.lua` near :2032 (next free 30xxx), plus the same `_coerce` branch.
- Tradeoffs: independent control and a clearer message; extra work (lua + FIDDLE regen); issue accepts either.
- Risk: low, but slower and splits bool→float (E30081) from bool→int (new) — inconsistent UX.
### C: Raise bool→int conversion cost to ≥500 — RULED OUT
- Changes overload resolution language-wide (cost drives candidate ranking); the issue and prior fleet knowledge both forbid it. This constraint is why A/B report from the coercion check instead.
### D: Warn only on arithmetic operators — rejected in the issue: leaves `int x = flag;` silent while `float f = flag;` warns; inconsistent.

## Recommended path
**A** — reuse E30081, type-keyed (from-element `BaseType::Bool` → to-element builtin integer, scalars + vector/matrix elements), branch in the `slang-check-conversion.cpp:2922` materialized block, `sink && !isCoreModule` guard, cost untouched. If the Language Council (issue label) prefers an independent code, B is a drop-in variant of the same branch — the maintainer can redirect on the draft PR.

## Acceptance criteria
1. New `//DIAGNOSTIC_TEST:SIMPLE(diag=CHECK)` (model: `tests/diagnostics/bool-to-float.slang`) covering: init/assign, compound `c += a`, call arg, constructor arg (`int2(a,b)`), `+ - * / % << >>` operands, unary `-`; negatives: `int(a)`, `(int)a`, `a?1:0`, `&`,`|`,`^`,`~`,`!` (no warn), bool→float still E30081.
2. Probe file above: every integer line warns, explicit forms silent.
3. `cmake --build --preset release --target generate_core_module` (warning-fatal bootstrap) passes — zero warnings.
4. `slang-test` full run green (overload-resolution suites in particular); no cost/overload source files touched.
5. PR description names the input-shape judgment: branch keys on types, not cost, because bool→int costs are 120/150/200 across integer widths.

## Sources
- Local code scan (two explore subagents, 2026-12-03) — file:line above verified by direct read.
- DeepWiki Q&A: _coerce warning mechanism, diagnostic-only branch, warning levels.
- Probe compiles on master f09b2bbfe (freshly rebuilt slangc).
- Shared learnings: E30081 round-trip precedent (1788945215723), canCoerce cache caveat (1793398579081), coercion/overload wiki concept.
- Related: #14477 (umbrella), #12928, #14268, #12929/#12930/#12979.
