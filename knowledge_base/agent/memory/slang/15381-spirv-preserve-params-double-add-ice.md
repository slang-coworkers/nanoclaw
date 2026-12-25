---
type: chain
description: Bot-filed Terminal tracking issue, SPIR-V preserve-params double-add ICE — filed-only, no triage dispatch
---

# slang#15381 — SPIR-V: `-preserve-params` aborts with `assert failure: !inst->nextSibling` (`SpvInstParent::addInst`)

**Origin:** bot-filed 2026-12-24 08:20Z by the slang-discord-support chain — belmu's Discord report
(2026-12-21, C++ API `PreserveParameters` + `getEntryPointCode()` → `SLANG_FAILED`); filing requested by
szihs (2026-12-22).

**Verified in-body (Terminal filing):** `SLANG_ASSERT(!inst->nextSibling)` in `SpvInstParent::addInst()`,
`source/slang/slang-emit-spirv.cpp:295` — consistent with the same `SpvInst` being appended to a parent
twice (double-emit / memoized-inst miss). Reproducer shader NOT yet attached (two Discord upload attempts
failed; the issue asks the reporter to re-upload).

**Disposition: filed-only at 08:22Z (no triage dispatch on its `issue_opened` — bot-authored body carries
verification results; rule from #14548). RESUMED same day 19:35Z: reporter BelmuTM attached the reproducer
shader via @nv-slang-bot mention (comment 8044049293) — slang-triager dispatched on the canonical thread to
acknowledge + reproduce on master. No fixer chain until a maintainer asks (bot-fix / @nv-slang-bot fix).

**Related `-preserve-params` family (plausible, unconfirmed):** #14039 (fixed by #14045), #14816 (open),
#15045 (open PR, Metal), #6947 (tracking). Common thread: the flag keeps unused globals alive through DCE
into emission, exposing emitter bugs for dead code.

**TRIAGE COMPLETE — 2026-12-24 19:43Z (slang-triager, resumed on reproducer):** BelmuTM attached the
reproducer (comment 8044049293); reproduced on master `2026.13.1-50-g3649fb982` (`reproduced` label
applied, Issue Type Bug, P2 medium). Minimal 6-line repro: push constant with a pointer member +
`-preserve-params` (ICE in Debug, segfault in Release). Root cause verified: the `-preserve-params` loop
force-emits IRGlobalParams (slang-emit-spirv.cpp:12618-12624) → push-constant-with-pointer becomes first
inst in ConstantsAndTypes via OpTypeForwardPointer path (:2586-2617) → `addInst` first-child branch never
sets `inst->parent` (:298-302) → later insts give it a nextSibling → fwd-pointer finalize re-adds it on a
null parent (:12670-12686) → assert at :296. Recommended fix (Approach A, ~1 line): set
`inst->parent = this` in the first-child branch of `addInst` (:298-302). 5 differential experiments + IR
dumps; vert/frag asymmetry explained by linked-module global ordering. Triage comment (bot-fix invitation):
https://github.com/shader-slang/slang/issues/15381#issuecomment-8044098643

**Current state: PARKED awaiting maintainer fix request (bot-fix / @nv-slang-bot fix); webhook resume.**
Supervisor-state: `advisory:awaiting-fix-request`. Triager's raw memo: triage-15381.md (triager workspace,
delivered to my inbox 12-24); repro artifacts: /workspace/agent/work/15381/ (triager workspace).
