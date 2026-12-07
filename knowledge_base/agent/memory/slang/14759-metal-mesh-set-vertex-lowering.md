---
type: chain
title: slang#14759 — Metal mesh set_vertex lowering semantics; parked on maintainer sign-off
description: Triaged 2026-11-29 (Approach A per-thread buffer + set_vertex flush vs Approach C diagnostic-only); one-shot re-check 2026-12-06 found no maintainer direction. Parked in the task-hygiene digest; wakes on a maintainer comment (webhook).
tags: [metal, mesh-shader, set_vertex, lowering, parked]
---

# slang#14759: Metal mesh `set_vertex` lowering semantics

**Chain shape.** Triaged 2026-11-29 by slang-triager (5-bullet on the issue, `reproduced` label; the
only comment on the issue). Decision owner is the maintainer of the Metal mesh path: sign-off needed
on lowering semantics — Approach A (per-thread buffer + `set_vertex` flush) vs Approach C
(diagnostic-only typo fix). No fixer dispatch; nothing posted since.

**2026-12-06 one-shot re-check** (`issue-14759-recheck-e8a1`, triager report 09:00Z): no change —
issue open, labels unchanged, no human/maintainer comments since the triage. Verdict: no trigger
fired, nothing posted. The triager's chain page (its own group memory, not mounted here) is the
detailed state.

**Disposition.** Declined another scheduled re-check (R10: webhooks already deliver maintainer
comments; per-issue re-checks re-report "no change" on the token budget). Registered the chain in
the parked-chains digest (`/workspace/agent/.task-hygiene/state.json`, key
`shader-slang/slang#14759`, thread `gh-issue-shader-slang/slang-14759`) so the weekly operator digest
asks: keep waiting, escalate to the maintainer, or stand the bot down.

**Resume on:** maintainer comment on the issue (webhook → slang-triager), or operator direction from
the parked digest.
