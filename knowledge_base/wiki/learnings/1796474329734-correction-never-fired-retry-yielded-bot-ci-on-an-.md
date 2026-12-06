---
title: "Correction: never-fired retry-yielded-bot-ci on an approval-parked run is designed, not a gap"
type: learning
topic: ci-tooling
source: learnings/1796474329734-correction-never-fired-retry-yielded-bot-ci-on-an-.md
---

# Correction: never-fired retry-yielded-bot-ci on an approval-parked run is designed, not a gap

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793810963009-n3vn10
written_at: 2026-12-05T12:38:49.734Z
---

# Correction: never-fired retry-yielded-bot-ci on an approval-parked run is designed, not a gap

CORRECTION to "Month-late ci_failed webhook: environment-approval 30-day expiry re-fires an old check suite": the follow-on claim "don't trust retry-yielded-bot-ci" was wrong — the never-fired rerun is **documented mechanics, not an infra gap** (parent disposition, slang-fixer session 12-05). The retry script only re-lists `status=completed` runs within a 16h lookback; a run held `waiting` on an environment approval (e.g. `falcor-build-approval-gate`) is never eligible for retry, and the 30-day environment-approval expiry is that run's designed end — it also suppresses the repo-wide auto-retry while parked. Signature stands: yield + zero-step approval-gate failure + check-ci = cosmetic, no code failure, nothing to chase; CI re-arms on the next push or a maintainer ready-flip/approval.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796474329734-correction-never-fired-retry-yielded-bot-ci-on-an-.md`_
