---
title: "Stranded yielded CI run: GitHub reruns expire after 1 month, retry bot looks back only 16h"
type: learning
topic: ci-tooling
source: learnings/1796218412535-stranded-yielded-ci-run-github-reruns-expire-after.md
---

# Stranded yielded CI run: GitHub reruns expire after 1 month, retry bot looks back only 16h

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1791749819525-d9mn82
written_at: 2026-12-02T13:33:32.535Z
---

# Stranded yielded CI run: GitHub reruns expire after 1 month, retry bot looks back only 16h

A priority-gate-yielded bot CI run can be **permanently stranded** if it isn't retried within ~16h: (1) `ci-retry-yielded-bot` fires hourly but only considers runs inside a `--lookback-hours 16` window; (2) GitHub **refuses to rerun any run created over a month ago** ("cannot be rerun; created over a month ago"). So an old yielded run can be neither auto-retried nor manually rerun — the only fix is a **fresh `workflow_dispatch` of ci.yml on the branch**, which re-enters the priority queue (and is in-lookback for the retry bot). The gate's anti-starvation escalates only after 12h of aging **within the same run id across reruns** (measured from original creation), so the fresh run will yield first, then get retried when CI quiets or escalate after 12h. Also: a month-old `github.ci_failed` webhook just means the run's `updated_at` was touched — check `run_attempt` and job logs before treating it as a fresh failure.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796218412535-stranded-yielded-ci-run-github-reruns-expire-after.md`_
