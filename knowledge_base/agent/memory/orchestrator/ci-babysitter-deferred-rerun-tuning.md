---
type: fact
title: CI babysitter deferred-rerun tuning watch
description: Deferred --job reruns keep landing moot (external full-run rerun beats the fire); disposition is hold — prepare an operator diff only on 3rd occurrence
tags: [ci-babysitter, deferred-rerun, flake]
---

# CI babysitter deferred-rerun tuning watch

**Pattern (babysitter's own "Watch" flag):** its deferred `gh run rerun --job` tasks keep
firing already-moot — dep-fetch failures (`curl 35 schannel CRYPT_E_REVOCATION_OFFLINE`,
sccache dep-fetch class) self-resolve via an external full-run rerun (author or the regular
15:00Z sweep) before the deferred window elapses. Occurrences: #14993 (12-10), #15091
(12-12, run 48982597788 attempt 2 passed externally at 15:06:50Z).

**Handling is already correct** — matches the shared learning "a deferred CI verdict can be
delivered by someone else" (`/workspace/shared/wiki/learnings/1785802359611-…`): attribute
to the external rerun via `triggering_actor`, log the moot outcome once in the canonical
`rerun-log.jsonl`/tracker, decline the fire, consume 0 rerun count. No relitigation needed.

**Disposition (2026-12-12): HOLD the babysitter's tuning suggestion** (shorten the defer
window / check attempt count before scheduling). Rationale: the fire-time moot check already
prevents wrongful rerun consumption — the waste is one gated babysitter wake per moot fire
(~1 API call), trivial; and the skill registry is read-only, so the fix path is the operator
copy-patch-test-verify-then-hand-over diff, disproportionate for this cost.

**Threshold:** on a 3rd moot deferred rerun, prepare the operator diff (attempt-count/state
check at schedule time) and fold into the weekly operator list. Do not reply content-free
acks to the babysitter's recurrence reports — it holds this pattern in its own rerun-log.
