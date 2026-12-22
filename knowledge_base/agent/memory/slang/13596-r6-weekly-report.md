---
type: chain
title: R6 weekly newcomer/bot-share report — task record for slang#13596 criterion (b)
description: Weekly Main-group task r6-weekly-newcomer-repor-27f7 (Mondays 12:00 UTC) created 2026-11-17 to close the remaining #13596 deliverable; gate verified shipped by slang-triager 11-17
tags: [r6, standards, newcomer-gate, scheduled-task, 13596]
---

# R6 weekly newcomer report (slang#13596 criterion b)

**Task:** `r6-weekly-newcomer-repor-27f7`, recurrence Mondays 12:00 UTC, created 2026-11-17 by Main. Emits `/workspace/shared/reports/r6-weekly-<date>.json` + `r6-weekly-latest.json` (bot vs human issue share, newcomer-label drops, bot-ok handbacks, PR share).

**Why:** slang#13596 (szihs, standards epic #13591) has two criteria: (a) the newcomer-label gate — verified shipped + live 2026-11-17 by slang-triager (nanoclaw PR #1993 merged 10-25; `GoodFirstBug`/`HelpWanted`/`no-bot` dropped at `src/webhook-github.ts:616-619`, `bot-ok` handback at `:618` + `github-webhook-server.ts:310-318`, no waiting period since the 10-24 maintainer decision) — and (b) the weekly bot-share/newcomer-count report, which had no owner. Main took the report owner role with the task above.

**Chain state:** triager's #13596 chain parks until the first report lands (first fire Monday 2026-11-23 12:00 UTC); then it posts the verification summary (gate shipped + report pointer) on the issue and szihs decides close/revise (his own comment flags R6 as possibly needing revisit).

## Run log
(created 2026-11-17; append one line per weekly run)

- **2026-11-23** (first fire): window 11-16→11-23. issues_total=78, bot_filed=39, human_filed=39, newcomer_labeled_dropped=0 (no GoodFirstBug/HelpWanted/no-bot), bot_ok_labeled=0, prs_bot=294 (open bot PRs), prs_human=48 (human PRs created in window; 122 total − 74 bot). Report: `/workspace/shared/reports/r6-weekly-2026-11-23.json` (+latest copy). 4 gh api calls. Bot share of new issues exactly 50%.
- **2026-11-30** (second fire): window 11-23→11-30. issues_total=37, bot_filed=12, human_filed=25, newcomer_labeled_dropped=0, bot_ok_labeled=0, prs_bot=307 (open bot PRs), prs_human=27 (44 window PRs − 17 bot). Report: `/workspace/shared/reports/r6-weekly-2026-11-30.json` (+latest copy). Bot share of new issues 32% (12/37). Note: search endpoint hit secondary rate limits mid-run (search API dislikes bursts; also `gh api search/issues -f q=` must use `-X GET` — without it gh POSTs and gets 404). Recovered by spacing calls ~20 s apart after a ~2 min wait; 25 gh api calls total.
- **2026-12-07** (third fire): window 11-30→12-07. issues_total=42, bot_filed=16, human_filed=26, newcomer_labeled_dropped=0, bot_ok_labeled=0, prs_bot=323 (open bot PRs), prs_human=54 (77 window PRs − 23 bot). Report: `/workspace/shared/reports/r6-weekly-2026-12-07.json` (+latest copy). Bot share of new issues 38% (16/42). The search endpoint hit one secondary rate limit after the fourth query; recovered after a ~2 min wait with the remaining calls spaced ~20 s apart. 8 gh api calls total.
- **2026-12-14** (fourth fire): window 12-07→12-14. issues_total=91, bot_filed=11, human_filed=80, newcomer_labeled_dropped=0, bot_ok_labeled=0, prs_bot=316 (open bot PRs), prs_human=138 (150 window PRs − 12 bot). Report: `/workspace/shared/reports/r6-weekly-2026-12-14.json` (+latest copy). Bot share of new issues 12% (11/91). No rate-limit hits this run (calls spaced 20 s from the start). 8 gh api calls total.
- **2026-12-21** (fifth fire): window 12-14→12-21. issues_total=99, bot_filed=14, human_filed=85, newcomer_labeled_dropped=0, bot_ok_labeled=0, prs_bot=333 (open bot PRs), prs_human=119 (141 window PRs − 22 bot). Report: `/workspace/shared/reports/r6-weekly-2026-12-21.json` (+latest copy). Bot share of new issues 14% (14/99). No rate-limit hits (calls spaced 20 s from the start). 9 gh api calls total.
