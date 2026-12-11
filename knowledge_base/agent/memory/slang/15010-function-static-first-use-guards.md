---
type: chain
title: "#15010 constant-initialized function statics emit first-use guards"
description: Triaged 2026-12-10, parked awaiting maintainer fix request; recommended fix = skip guard at lowering site for constant inits.
tags: [slang, triage, parked, ir-lowering]
---

# #15010 — Constant-initialized function statics emit first-use guards

- Issue: https://github.com/shader-slang/slang/issues/15010 (author pdeayton-nv, opened 2026-12-10)
- Canonical thread: `gh-issue-shader-slang/slang-15010`; triage chain owner: slang-triager.
- State: **parked for direction** — triage posted (issue comment 7601355729), `reproduced` label applied, no fix request yet. A maintainer `bot-fix` label or `@nv-slang-bot fix` comment arrives as a webhook; no re-check scheduled.

## Triage result (slang-triager, 2026-12-10)

- Classification: enhancement / low / IR lowering (target-independent) / P3, not a duplicate.
- Confirmed on master 2c614dec6: function-local `static` with constant initializer lowers to backing global + bool first-use guard + `if(!guard)` branch. Site: `lowerFunctionStaticVarDecl`, slang-lower-to-ir.cpp:11889 — guard gated on initExpr *presence*, no constantness check.
- Recommended fix: skip the guard at the lowering site when the init lowers to a module-scope constant; attach it as the backing global's initializer block (~40–80 lines + tests). The explicit-global-init pass (slang-ir-explicit-global-init.cpp:708,738) then emits an unconditional entry-point store, semantically identical.
- Rejected: IR-pass ifElse pattern-match (fragile); SPIR-V-only OpVariable Initializer (doesn't remove the guard).

Raw triage memo (fixer handoff source): [15010-triage-memo.md](15010-triage-memo.md).
