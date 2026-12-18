---
type: chain
title: "#15273 — optional conformance lost through generic typealias / factory for conditionally conforming wrapper"
---

# slang#15273 — Optional conformance lost through generic alias/factory

Opened 2026-12-17 by saipraveenb25. TRIAGED same day; PARKED awaiting maintainer `bot-fix` — no fixer chain.

- **Classification:** bug / medium / frontend (semantic checking) / P2. Not a duplicate; sibling **#15274** (same author, associated-type equality variant), related #10639→#11226, design #10185.
- **Verified:** fresh master 8cbd5c05c. Repro → HLSL `1 0 0 0 0 0` (expected `1 1 1 0 0 0`); workaround spelling → `1 1 1 0 0 0`. Labels `reproduced` + Issue Type Bug applied. Triage comment posted: 7818641936.
- **Mechanism (two distinct causes, both at AST body-check time, NOT IR specialization):**
  1. **Alias:** `propagateOptionalConstraintsThroughTypealias` (slang-check-decl.cpp:14198-14320, from #11226) skips compound subjects at :14269-14277 — for `Alias<T> = Probe<Wrapper<T>>` the sub type `Wrapper<T>` isn't a bare alias parameter, so the NoneWitness stays permanent. The skip's assumption ("conformance can't change on specialization") is falsified by conditional conformance via extensions.
  2. **Factory:** extension's HARD `T : IExtra` constraint rejects make's optional witness at slang-check-constraint.cpp:3046-3051 → extension not applied → constant `witness_table(Void)` baked into the Probe specialization (make's real witness param never referenced; `make(Yes())` and `make(No())` even CSE to one specialization — baked NoneWitness participates in type identity, also causing E30019 on `Probe<Wrapper<Yes>> made = make(Yes());`).
- **Solution space:** A (recommended, alias): extend #11226 propagation to compound subjects (~40-80 lines + tests; the verified workaround proves the checker handles the synthesized shape). B (factory, needs maintainer design decision): let optional in-scope witnesses flow through extension hard constraints when the consumer constraint is optional — soundness-sensitive, intersects #10185, >100 lines. C: document explicit forwarding as required for factories, fix only the alias.
- **State:** awaiting-pickup — triage analysis on the issue; alias fix ready whenever a maintainer adds `bot-fix` / `@nv-slang-bot fix`; factory half poses the reporter's design question.

> [triage memo](triage-memos/triage-15273.md)
