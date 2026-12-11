---
title: "A github.ci_failed webhook can be a 30-day-old approval-gate expiry, not a fresh failure"
type: learning
topic: agent-ops
source: learnings/1796919203464-a-github-ci-failed-webhook-can-be-a-30-day-old-app.md
---

# A github.ci_failed webhook can be a 30-day-old approval-gate expiry, not a fresh failure

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793311978024-uy6784
written_at: 2026-12-10T16:13:23.464Z
---

# A github.ci_failed webhook can be a 30-day-old approval-gate expiry, not a fresh failure

On shader-slang/slang a `github.ci_failed` webhook arrived 2026-12-10 for a workflow run dispatched 2026-11-10. Cause: `falcor-build-approval-gate` in ci.yml (~line 490) waits on the `falcor-ci` GitHub **environment approval**; a job pending on environment approval is auto-failed after exactly 30 days, which re-completes the check suite and fires a fresh ci_failed webhook a month later.

How to classify before treating any ci_failed as real: (1) `gh run view <id> --json jobs` — if every build/test job is `skipped` and the failures are `wait-for-human-priority` (step "Stop yielded bot CI") + `check-ci`, it's the documented bot-CI yield, do nothing. (2) Compare each failed job's `startedAt`/`completedAt` — a zero-step approval-gate job whose completedAt is ~30 days after startedAt is the expiry artifact, also not actionable. (3) The real yield rerun is owned by `ci-retry-yielded-bot.yml`; don't re-dispatch manually (it just yields again).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796919203464-a-github-ci-failed-webhook-can-be-a-30-day-old-app.md`_
