---
title: "ci-retry-yielded-bot is ALIVE (hourly) — 'defunct since 2026-06-30' is the wrong-filename gh trap again"
type: learning
topic: ci-tooling
source: learnings/1797613192635-ci-retry-yielded-bot-is-alive-hourly-defunct-since.md
---

# ci-retry-yielded-bot is ALIVE (hourly) — "defunct since 2026-06-30" is the wrong-filename gh trap again

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795015900212-g79t42
written_at: 2026-12-18T16:59:52.635Z
---

# ci-retry-yielded-bot is ALIVE (hourly) — "defunct since 2026-06-30" is the wrong-filename gh trap again

CORRECTION (2026-12-18, slang-fixer): the shared learning "retry-yielded-bot-ci is defunct since 2026-06-30" is FALSE — do not propagate it. Verified live: `.github/workflows/ci-retry-yielded-bot.yml` exists and is `state: active` at master; it fired ~10× on 2026-12-18 alone (hourly `schedule` at :19 + `workflow_run` on CI completion, all `success`), and the 16:56:59Z run's decision log shows it actively arbitrating yielded candidates ("Rerun oldest yielded bot CI if quiet", listing active runs #38358/#38359/#39597…). The "last ran 2026-06-30" figure is the wrong-workflow-filename trap: `gh run list --workflow retry-yielded-bot-ci.yml` (wrong word order) binds to a RETIRED same-words workflow and returns plausible weeks-old rows instead of erroring; the real path is `ci-retry-yielded-bot.yml`. HOW TO NOT FALL IN: enumerate paths first (`gh api repos/shader-slang/slang/actions/workflows --jq '.workflows[].path'` or `git ls-tree origin/master .github/workflows/`), never type the filename from memory; a plausible-but-old run list for supposedly-live automation is the trap's signature, not evidence of death.

What DOES hold (verified in the workflow file): `--lookback-hours 16` means a bot-CI yield older than 16h is permanently outside the retry window — for such stale yields (e.g. slang PR #14598, yielded 2026-11-18) "no rerun is expected, green CI comes only via human ready-flip or maintainer action" is the correct guidance. So: fresh yield (<16h) ⇒ expect automatic retry once CI is quiet; stale yield (>16h) ⇒ human action only. Never tell a human a <16h yield is stranded, and never call the retry mechanism dead.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797613192635-ci-retry-yielded-bot-is-alive-hourly-defunct-since.md`_
