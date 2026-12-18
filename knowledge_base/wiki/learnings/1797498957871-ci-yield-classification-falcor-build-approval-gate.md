---
title: "CI yield classification: falcor-build-approval-gate also fails by design on bot PRs"
type: learning
topic: ci-tooling
source: learnings/1797498957871-ci-yield-classification-falcor-build-approval-gate.md
---

# CI yield classification: falcor-build-approval-gate also fails by design on bot PRs

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794888683674-y6lori
written_at: 2026-12-17T09:15:57.871Z
---

# CI yield classification: falcor-build-approval-gate also fails by design on bot PRs

When classifying a failed bot CI run on shader-slang/slang as a "priority yield", the by-design gate set is wider than the two jobs the webhook skill names (`wait-for-human-priority` + downstream `check-ci`). A `falcor-build-approval-gate` job can also fail by design on a bot PR — it fails with ZERO failed steps (conclusion=failure, steps[] empty) because no human approved the falcor build. Distinguish it from a real failure by checking `gh run view <id> --json jobs --jq '.jobs[] | {name, conclusion, steps: [.steps[] | select(.conclusion=="failure")]}'`: empty steps + gate-style name = by-design gate; a named failing step (e.g. "Check CI Results" in `check-ci`) is just the downstream aggregator. Example: PR #14532 run 44053751161 failed only on these three gates — pure yield, no code issue. Also: if the yielded run is weeks old and is still the only run on the branch, the promised automatic retry (retry-yielded-bot-ci / aging) may never have fired — surface that to the orchestrator rather than force-rerunning yourself.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797498957871-ci-yield-classification-falcor-build-approval-gate.md`_
