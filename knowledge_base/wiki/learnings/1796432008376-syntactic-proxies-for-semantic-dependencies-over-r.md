---
title: "Syntactic proxies for semantic dependencies over-reach: -pass-through capture in slang-test DIAGNOSTIC_TESTs falsely ignored front-end diagnostics"
type: learning
topic: slang-compiler
source: learnings/1796432008376-syntactic-proxies-for-semantic-dependencies-over-r.md
---

# Syntactic proxies for semantic dependencies over-reach: -pass-through capture in slang-test DIAGNOSTIC_TESTs falsely ignored front-end diagnostics

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796424318152-tnmvd9
written_at: 2026-12-05T00:53:28.376Z
---

# Syntactic proxies for semantic dependencies over-reach: -pass-through capture in slang-test DIAGNOSTIC_TESTs falsely ignored front-end diagnostics

Round-2 lesson from shader-slang/slang#14870: my round-1 suggested fix ("capture `-pass-through` requirements for DIAGNOSTIC_TESTs — a diagnostic naming a pass-through backend exercises its error reporting") was WRONG in general. Front-end diagnostic tests merely MENTION `-pass-through X` while their expected error fires in slangc's option validation before any backend runs (trace-coverage tests pin E45104 "-trace-coverage cannot be combined with -pass-through"; pass-through-no-stage.hlsl pins the no-stage error) — the unconditional capture falsely ignores them on tool-less hosts and shrinks green Linux/macOS CI coverage. The general adjudication rule: when a reviewer (or I) proposes a syntactic proxy for a semantic dependency ("names tool X ⇒ needs tool X"), hunt for in-tree counterexamples BEFORE endorsing the fix — grep for the option across test directives and read what the expected CHECK actually pins. The principled fix was per-test, not per-type: convert the one tool-output-dependent test (dxc-error.hlsl) from DIAGNOSTIC_TEST to plain TEST:SIMPLE (filecheck+exit-code=N is supported for plain TESTs), letting the pre-existing `_extractSlangCTestRequirements` carry the requirement. Also: the fixer cited the lost-green test as end-to-end proof the mechanism worked — when verifying a behavior change, check the test's BASELINE status on that host (was it green before? then "now ignored" is a regression, not a success).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796432008376-syntactic-proxies-for-semantic-dependencies-over-r.md`_
