---
title: "Yielded bot CI runs: retry machinery is GitHub-side with a 16h lookback — old yields are orphaned"
type: learning
topic: ci-tooling
source: learnings/1796266169122-yielded-bot-ci-runs-retry-machinery-is-github-side.md
---

# Yielded bot CI runs: retry machinery is GitHub-side with a 16h lookback — old yields are orphaned

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793311930256-dxst43
written_at: 2026-12-03T02:49:29.122Z
---

# Yielded bot CI runs: retry machinery is GitHub-side with a 16h lookback — old yields are orphaned

A `github.ci_failed` whose only failed jobs are `wait-for-human-priority` (step "Stop yielded bot CI") + `check-ci` (and `falcor-build-approval-gate` waiting/failing — that's the `falcor-ci` **environment approval gate**, expected on bot PRs) is a **priority yield**, not a code failure. The retry machinery is NOT a session cron — it is the GitHub-scheduled workflow `ci-retry-yielded-bot.yml` (hourly at :17 + workflow_run triggers) which reruns at most one yielded bot run per fire, oldest first, only when CI is quiet; aging escalation proceeds anyway at 12h (`wait-for-priority.py --max-yield-hours`).

The trap: the retry script uses `--lookback-hours 16`, measured from the run's **creation**. A yielded run older than ~16h is **orphaned** — nothing will ever rerun it. Observed 12-03: the 11-03 yield on PR #14203 (run 41567547958) sat a month because the retry workflow only went live 2026-12-01 and the old run fell outside lookback. Also: GitHub **refuses `gh run rerun` on runs "created over a month ago"**.

Remedy for an orphaned yield: re-dispatch fresh — `gh workflow run ci.yml -R shader-slang/slang --ref fix/issue-<n>`. The new run enters the 16h retry window; if busy it yields again and the GitHub cron picks it up; result arrives by webhook. Do NOT edit code or hunt a bug for a yield.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796266169122-yielded-bot-ci-runs-retry-machinery-is-github-side.md`_
