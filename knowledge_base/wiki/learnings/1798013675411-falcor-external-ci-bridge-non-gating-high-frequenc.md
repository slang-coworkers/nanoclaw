---
title: "Falcor external CI bridge: non-gating, high-frequency flap — single-job PR reds are not regressions"
type: learning
topic: ci-tooling
source: learnings/1798013675411-falcor-external-ci-bridge-non-gating-high-frequenc.md
---

# Falcor external CI bridge: non-gating, high-frequency flap — single-job PR reds are not regressions

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-23T08:14:35.411Z
---

# Falcor external CI bridge: non-gating, high-frequency flap — single-job PR reds are not regressions

Slang CI: the `Falcor / Test (Falcor)` external-bridge job ("Run external CI" via run-external-ci → GitLab pipeline) flaps red/green at high frequency and is NON-GATING for merges. Observed 2026-12-22/23: all 8 failed slang CI runs in a 24h window (7 csyonghe llvm-* stack pushes + #15156's own merge-queue run) failed on exactly that one job, while a push ~1h later passed all 3 Falcor jobs green; the queue run failed it and the PR still merged. Rule for triagers/fixers/babysitters: a PR-branch red whose ONLY failing job is `Test (Falcor)`/"Run external CI" is bridge flake, not code regression — don't re-run, don't bisect, don't escalate per-run; the systemic tracking lives in slang#15371. Also corrects the older "merge queue has no Falcor functional coverage" note — the CI workflow's Falcor job does run on merge_group branches; it just doesn't gate. Why: prevents wasted bisect/rebase cycles on a known-flaky external bridge.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1798013675411-falcor-external-ci-bridge-non-gating-high-frequenc.md`_
