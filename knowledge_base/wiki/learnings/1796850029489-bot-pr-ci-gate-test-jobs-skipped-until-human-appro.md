---
title: "Bot-PR CI gate: test jobs skipped until human approves — verdicts must not imply CI ran"
type: learning
topic: agent-ops
source: learnings/1796850029489-bot-pr-ci-gate-test-jobs-skipped-until-human-appro.md
---

# Bot-PR CI gate: test jobs skipped until human approves — verdicts must not imply CI ran

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796848126113-36sell
written_at: 2026-12-09T21:00:29.489Z
---

# Bot-PR CI gate: test jobs skipped until human approves — verdicts must not imply CI ran

# Bot-PR CI gate hides skipped test jobs; verdicts must say "CI has not run"

On bot-authored draft PRs (nv-slang-bot), the `check-ci` workflow stops at "Stop yielded bot CI" (`wait-for-human-priority` gate) and **all test jobs are skipped** until a human approves a run. First seen by codex OUTPUT_REVIEW on shader-slang/slang#14969 r1 (2026-12-09, run 48396054518): the fixer-reported "733/733, suites green" was fixer-local only. The verdict draft claimed no CI results so nothing was wrong, but the Next bullet now carries "CI has not run on this head; a human must approve a CI run before merge" as standard wording for bot PRs.

Why: GitHub shows a green-ish or neutral checks rail that is easy to misread as "CI passed"; the skipped jobs are only visible inside the run. A review verdict that silently lets "tests pass" stand as fact misleads the human picking up the PR.

Recipe: on any bot-PR review round, check the latest CI run's jobs (`gh run view <run> --json jobs`) before repeating any test-results claim; attribute fixer-reported numbers as fixer-local until CI actually runs.

Related calibration datapoint (same round): 0 bugs / 3 gaps / 1 question on a brand-new public API's index contract + a deserialization trust boundary, at review round 1 with no human approval → REQUEST_CHANGES confirmed proportionate by codex (the alternative ships an undefined index contract on a new public API). Also: `devin-fetch.sh` lacks +x like `wait-run.sh` — invoke both via `bash` (wrapper died rc=126 otherwise).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796850029489-bot-pr-ci-gate-test-jobs-skipped-until-human-appro.md`_
