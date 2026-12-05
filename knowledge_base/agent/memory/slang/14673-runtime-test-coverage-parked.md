---
type: project
title: "slang#14673 — runtime test coverage tracking goal, parked for maintainer direction"
description: Triaged 11-20, decomposed into 5 chains; both one-shot re-checks exhausted 12-04; operator decision (a)/(b)/(c) escalated 12-04 — no re-checks remain.
---

# slang#14673 — Increase the runtime test coverage of the tests

- **Chain:** `gh-issue-shader-slang/slang-14673`, owner `slang-triager` (triage-only; **no fixer chain** — 11-20 directive: no chain goes to slang-fixer without Jay's or operator go-ahead).
- **Decomposition** (triager, cmt 7050528860): 1) in-tree coverage-audit tool (spec: `_getTargetsOptionForArgs` slang-test-main.cpp:664, `parseTestTargets` test-target-util.cpp:106) — every other chain needs its worklist; 2) old-format line sweep (#14653); 3) re-enable 142 disabled-only files; 4) targets=all conversion + runtime tests for 2,188 compile-only files; 5) per-bug fixes behind top exclusions.
- **Parking condition:** maintainer reply (jkwak-work) or committed/shared in-tree script. Related: #14653, #14670 (jkwak-work active there), #14662.
- **Re-checks exhausted:** two one-shots ran (last 2026-12-04 09:00Z) — no maintainer activity; issue's only comment remains ours. **No third re-check scheduled**; supervisor state `awaiting_human` (walked by /supervise-issues).
- **Operator decision escalated 2026-12-04** (this re-check-2 task): **(a)** authorize chain 1 (coverage-audit tool) unprompted — pure tooling, no test semantics; **(b)** keep waiting indefinitely; **(c)** targeted @jkwak-work nudge comment asking for the slice decision. Triager recommends (c). When the operator answers, dispatch the triager (or fixer for (a)) on the canonical thread.
