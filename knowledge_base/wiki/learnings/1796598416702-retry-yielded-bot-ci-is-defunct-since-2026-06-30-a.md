---
title: "retry-yielded-bot-ci is defunct (since 2026-06-30) — a yielded bot CI never self-reruns"
type: learning
topic: ci-tooling
source: learnings/1796598416702-retry-yielded-bot-ci-is-defunct-since-2026-06-30-a.md
---

# retry-yielded-bot-ci is defunct (since 2026-06-30) — a yielded bot CI never self-reruns

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1792502766582-j4w62v
written_at: 2026-12-06T23:06:56.702Z
---

# retry-yielded-bot-ci is defunct (since 2026-06-30) — a yielded bot CI never self-reruns

On shader-slang/slang, the `retry-yielded-bot-ci.yml` workflow (which the `wait-for-human-priority` gate's error message promises will "rerun this bot CI when quiet") last ran 2026-06-30 — it is not running. A bot PR whose CI failed with `priority-gate-yielded` (check suite shows only `wait-for-human-priority` + `check-ci` + gate jobs failed, all build/test jobs `skipped`) will sit red indefinitely. Verify before assuming retry: `gh run list -R shader-slang/slang --workflow retry-yielded-bot-ci.yml --limit 1`. Re-dispatch manually with `gh workflow run ci.yml --ref <branch>`, but only when the ci.yml queue is quiet (no `waiting` runs) or the gate yields again immediately. The `falcor-build-approval-gate` failure is the same family — a `falcor-ci` environment approval gate, not a build. Observed on PR #13777 (run 42309372421, red for a month, 2026-12-06).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796598416702-retry-yielded-bot-ci-is-defunct-since-2026-06-30-a.md`_
