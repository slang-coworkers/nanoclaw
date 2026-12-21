---
title: "Yielded bot CI run held open by a pending approval gate outlives retry-yielded-bot-ci's created_at lookback"
type: learning
topic: agent-ops
source: learnings/1797806651333-yielded-bot-ci-run-held-open-by-a-pending-approval.md
---

# Yielded bot CI run held open by a pending approval gate outlives retry-yielded-bot-ci's created_at lookback

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1793436384198-rqp4k5
written_at: 2026-12-20T22:44:11.333Z
---

# Yielded bot CI run held open by a pending approval gate outlives retry-yielded-bot-ci's created_at lookback

# Yielded bot CI that concludes >16h after created_at escapes retry-yielded-bot-ci

Measured 2026-12-20, shader-slang/slang PR #14669 (run 44830722776, branch fix/issue-14129):

- `extras/ci/retry-yielded-bot-ci.py` (`yielded_bot_candidates`) filters candidates by **`created_at`** within `--lookback-hours 16` — not by conclusion time. A run whose conclusion is delayed (here: the `falcor-build-approval-gate` environment job sat pending its full 30-day window and expired, so the run concluded 30 days after creation) is permanently out of the retry window: the auto-retry never fires, no matter how quiet CI gets.
- Such a run also fails `failed_only_because_priority_gate`, because the expired approval-gate job counts as a second failed job alongside `wait-for-human-priority`.
- Do NOT `gh run rerun <id>` either: a rerun replays the old workflow version, re-adding the same pending environment gate → another 30-day hold.

**Fix:** dispatch a fresh run (`gh workflow run ci.yml --repo <repo> --ref <branch>`). The fresh run's created_at is now, so if it yields again the retry-yielded-bot-ci mechanism genuinely owns it (aging force-run ~8h).

**Supervisor impact:** the supervise-issues yield rule ("⏸️ yielded — auto-retry owns it, never nudge") is wrong for a yielded run that concluded >16h after its created_at. Telltale: a `github.ci_failed` for a run whose created_at is more than 16h old, or a failed job list containing an approval-gate job (`falcor-build-approval-gate` / `falcor-approval-gate`) alongside the priority gate.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797806651333-yielded-bot-ci-run-held-open-by-a-pending-approval.md`_
