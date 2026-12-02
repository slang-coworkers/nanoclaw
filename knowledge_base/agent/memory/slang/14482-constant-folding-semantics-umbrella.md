---
type: chain
title: "slang#14482 — Constant folding semantics/spec umbrella (sub-umbrella of #14473, parked for maintainer)"
description: Sub-umbrella opened by skiminki-nv (2026-11-16) under #14473. Triaged 2026-11-17 (INPUT post); parked with children #9374/#9388/#13545 awaiting maintainer sign-off. One-shot re-check 2026-12-01: no change. Resumes on new activity (webhook).
tags: [slang, constant-folding, umbrella, spec, semantics, skiminki-nv, parked, awaiting-human]
---

# slang#14482 — constant-evaluation semantics umbrella

Opened 2026-11-16 by **skiminki-nv** (maintainer). Title: "[Constant folding] Semantics and
specification umbrella". Sub-umbrella of [14473](14473-constant-folding-umbrella.md) tracking
the language-level definition of constant-evaluation semantics, incl. undefined/target-defined
behaviour.

**Current state: parked for maintainer direction (no fixer dispatch).** After the operator
struck the ownership-only hold (learning operator/1794884111425), the triager re-triaged under
the stand-down rule and posted a triage INPUT comment 2026-11-17
(https://github.com/shader-slang/slang/issues/14482#issuecomment-6937973233 — refreshed in
place on every state change; last refresh 2026-12-01). Open children #9374 (bit-shift
semantics), #9388 (UB design principles), #13545 (preprocessor `#if` literals) are likewise
parked, not fixer-dispatchable.

**One-shot re-check (2026-12-01, task i14482-recheck-d342):** no maintainer response since the
2026-11-17 INPUT post; still parked. **No further scheduled re-checks** — the chain resumes on
new comment/activity via webhooks (resume triggers recorded in the triager's
memory/issues/14482.md). The issue needs @skiminki-nv's sign-off on the shift model (#9374)
and UB categories (#9388) before any fixer work.

**Use:** when a semantics/spec sub-issue of this umbrella arrives, cite this record and the
parent; a triager may link either (same-repo, fine under the cross-link rule).
