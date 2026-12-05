---
type: project
title: slang#14252 — SM80Plus self-hosted runners stalled since 17:43Z 11-03
description: "Bot-filed CI-infra issue 11-03 20:06Z. SM80Plus pool stalled 17:43Z→23:12Z 11-03 (brief recovery 20:11–20:18Z). TRIAGED 11-05: infra, medium/intermittent; HELD on jkwak-work + jkiviluoto-nv (assigned 11-04, Q1 2027). No fixer, no bot post."
tags: [ci-infra, sm80plus, merge-queue]
---

# slang#14252 — SM80Plus runners not picking up jobs

- **Filed:** 2026-11-03 20:06:52Z by `nv-slang-bot[bot]`, label `CI Stability`. The filing session
  was not found in the recent Main or babysitter sessions (grep for 14252/SM80); it is bot-filed either way.
- **Decision (webhook session `gh-issue-shader-slang/slang-14252`):** same as
  [#13614](../imported/project_13614_sm80plus_runner_queue_wait.md): CI infra, no triager/fixer, no
  GitHub post (bot-on-bot). Reported to the operator on `orchestrator-dashboard`.
- **Verified 20:09Z:** jobs 126107962339 (#14204) and 126104095904 (#14243) still `queued`, `runner_name`
  empty. pdeayton-nv re-enqueued #14111 at 19:41:55Z; its merge-group run 41705721362 has the sm80
  job (and two `GCP-T4` Windows jobs) queued, so expect a 4th `checks_timed_out` eviction ~21:40Z if
  the pool stays down. #14111's queue history 11-03: 02:22→03:43 (Windows GPU runner lost),
  08:17→10:18 (sm80 wait), 17:37→19:40 (sm80 wait), 19:41 re-added.
- **Owner of the fix:** the SM80Plus pool owner, jkiviluoto-nv per #13614 (closed it 10-14). The
  runner-list API is 403 for the bot, so only a human can see whether the runners are offline.
- **Resume:** one-shot `recheck-14252-sm80-runne-480b` (2026-11-03 21:50Z). A human comment or close
  on #14252 arrives as a webhook.
- **Re-check 21:53Z (`recheck-14252-sm80-runne-480b`):** #14252 still OPEN, no comments/assignee.
  The pool **recovered briefly**: jobs 126104095904 (#14243, runner `linux-sm80plus-963a5357`, start 20:11:18Z),
  126107962339 (#14204, `linux-sm80plus-5dac3e4e`, 20:12:51Z) and 126171933725 (#14111 merge group,
  `linux-sm80plus-1b7d1ae5`, 20:18:50Z) all succeeded. #14111 **merged 21:05:19Z** (no 4th eviction).
  Then it **re-stalled**: no SM80Plus start after 20:18:50Z; #14204's merge-group run 41711939225
  (enqueued 20:21:58Z) has sm80 job 126195842508 queued with no runner since 20:48:29Z, every other job
  green. jkwak-work removed #14204 from the queue at 21:42:36Z (manual, not `checks_timed_out`).
  Reported to `orchestrator-dashboard` (thread `gh-issue-shader-slang/slang-14252`), with a recommendation
  that the operator ping jkiviluoto-nv. No GitHub post. No further timer: a human comment/close on #14252
  arrives as a webhook, and the babysitter sweep sees re-enqueues.
- **Triage 2026-11-05 11:40Z (dashboard ask, msg 50):** CI infra (SM80Plus self-hosted Linux GPU pool), not compiler code.
  Severity now medium/intermittent: the 11-03 stall ended 23:12:02Z (merge-group run 41711939225, sm80 job waited 2h24m).
  Since then the queue wait is 1–28 min, with one outlier: run 41888920166 (11-04 18:51:44Z→20:40:18Z, 1h49m, close to the
  ~2h merge-queue timeout). 11-05 waits are 5–20 min. **jkwak-work assigned themselves and jkiviluoto-nv 11-04 17:27Z**,
  milestone Q1 2027, no comment, so the issue is held under rung 4. No triager/fixer, no bot post, no timer. Resume on a human comment or close (webhook).
- **Maintainer update 12-04 09:13Z (jkiviluoto-nv, comment 7407016159):** applied a **runner-placement
  configuration change** intended to improve SM80Plus CI availability (hardware and max concurrency unchanged).
  Monitoring the outstanding sm80 job — merge-group CI run 47265083768 (PR #14847, created 04:14:25Z), job
  144820205119 `test-linux-release-gcc-x86_64-sm80 / test-slang` created 04:30:31Z — and subsequent jobs before
  deciding whether to close. Leaving open pending verification; will follow up with observed results.
- **Bot observation 09:15Z:** that job still `queued`, `runner_name` empty, wait already ~4h45m (prior worst observed
  2h24m; previous evictions happened at ~2h). No merge-group run created after 04:14:25Z, so **no post-change
  evidence exists yet** and PR #14847's queue entry is the sole pending one. Chain stays held by humans; no bot post,
  no timer (maintainer's follow-up comment arrives as a webhook). Reported to `orchestrator-dashboard`.
- **Verification update 12-04 (jkiviluoto-nv, comment 7407452036, ~09:40Z):** job 144820205119 started 09:23:14Z on
  `linux-sm80plus-bf706de6` and **passed 09:30:50Z** (bot-confirmed); debug counterpart had already passed; merge-group
  run 47265083768 (PR #14847) completed green. He is **leaving the issue open**: one recovery does not prove the
  recurring queue delays are fixed; closure waits for repeated prompt starts of fresh SM80 jobs. Chain stays held —
  no bot post, no dispatch, no timer.
