---
type: runbook
description: /supervise-issues false-positive shapes where AUTOMATION (github-actions, coderabbit, board-sync notices) is misread as a human speaker. Split from supervise-tick-false-positives.md 2026-12-10.
---

# False positives: automation misread as human

Parent: [[orchestrator/supervise-tick-false-positives.md]]. Root cause shared by all three: the pull script's
`bot_logins` covers only `nv-slang-bot`, so other automation authors read as human. (The defect lives in the stock
`pull-universe.sh` — the retired private `pull.sh` inherited it — so these shapes still apply after the 2026-12-11
pull change.)

| Shape | Detector | Disposition |
|---|---|---|
| `github-actions[bot]` read as a human (scan's `is_bot` misses it) | last comment is a PR-board-sync notice (#13544) | not owed; treat as bot |
| `coderabbitai[bot]` review read as a human (payload `comments` has `author: coderabbit, is_bot: False`) → "human spoke last, unanswered" nudge (#14204, tick 323) | newest non-bot entry is a coderabbit review; no human comment after our last post | `advisory:maintainer-driving …` when a maintainer owns the PR |
| A "human spoke last" comment that is actually the **automated `pr-board-sync-assignment` notice** — `github-actions` posts assignment updates (slang#14745, tick 414) | the "human" comment author is `github-actions` with board-sync wording, no human content, no reply expected | `advisory:awaiting-maintainer-merge — …` |
