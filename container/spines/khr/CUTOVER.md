# khr cutover runbook

This runbook moves GitLab request handling from the source bot (khrbotnv, owned by Eric) to the khr install. It has three stages: A Shadow, B Rehearse, C Cutover. Each stage has entry criteria, steps, verification, exit criteria and rollback.

Background is in [PORT.md](PORT.md): the go-live list, "Live intake (watch-only)" and "Takeover: history import". Gateway rules for each stage are in the stage A/B/C gateway rule set (`container/spines/khr/gateway-rules.md`). This file holds no install values. Project ids, account names, hosts, ports and tokens stay in the install's local configuration.

## Roles

| Role | Does |
|---|---|
| **Owner** | Decides each gate. Gives each explicit OK. Posts all human messages (Jira, Slack, GitLab) by hand. |
| **Eric** | Runs the source bot: stop, drain, `backup-state`, restart on rollback. |
| **Operator** | Works on the box only through the operator's tmux pane, after the hostname guard. Runs intake, handover, `ncl` and gateway commands for the khr install only. |

## Rules for every stage

1. Never touch the prod install on the same box. Use only the khr install's checkout, its service unit, its data directory and its own OneCLI. Before each command block, run the hostname guard and confirm the working directory is the khr checkout.
2. Only one bot may write to GitLab at a time. Before the token swap (C5), the source bot is the only writer. After it, the khr publisher is the only writer.
3. A bot never approves an MR. The gateway blocks the approve and merge endpoints in every stage. A bot never posts text that is not ASD-STE100.
4. Publishing needs three switches together: `--execute` (the `khr-publish` workflow), `"publishEnabled": true` in the publisher manifest, and `KHR_PUBLISH_ENABLED=1` in the publisher's container env. To stop publishing at once, remove the env switch and restart the publisher group.
5. If a verification fails, stop. Do the rollback for that step. Do not improvise a fix during the freeze window.

## Numeric criteria (owner decisions)

These numbers are proposals. The owner confirms or changes each one before stage A starts.

| Id | Criterion | Proposed value |
|---|---|---|
| N1 | Stage A minimum duration | 14 consecutive calendar days |
| N2 | Stage A minimum real requests compared | 30 |
| N3 | Stage A clean tail: no unexplained mismatch in the last | 10 consecutive compared requests **and** 7 days |
| N4 | Stage A match rate (match / (match + mismatch)) over the whole stage | at least 80 % |
| N5 | Stage A undecided share | at most 15 % of compared requests |
| N6 | Requests missed by intake (handled by the source bot, never injected) | 0 unexplained; the known to-do deletion gap counts as explained only with evidence |
| N7 | Non-GET GitLab requests in the khr gateway audit in stage A | 0 |
| N8 | Stage B clean rehearsals, end to end, each with a rollback drill | 2 |
| N9 | Freeze window target / hard limit (C1 to C9) | 60 min / 120 min |
| N10 | Watch period after cutover | 7 days **and** 20 real publishes |
| N11 | Owner review of real publishes before release to the thread | the first 5 |

Stage A ends when N1 and N2 are both met, and N3 to N7 hold at that time.

"Unexplained" means the operator cannot name a cause in the shadow comparison report. An explained mismatch has a cause and an owner ruling: "accepted difference" (for example STE wording, see PORT.md "Writing") or "defect" (fix it, then the N3 tail starts again).

## Stage A: Shadow

**Goal.** The khr bot runs real requests through live intake and posts nothing. The operator compares its results with the source bot's results.

**Entry criteria.**

- [ ] khr install is up: host service, khr OneCLI, `khrbotnv` and `orchestrator` groups. `khr-publisher` is **not** created.
- [ ] The khr gateway holds only the read-only GitLab token (`read_api`, `read_repository`) for the bot account, with the stage A rule set: write methods and `git-receive-pack` blocked.
- [ ] Intake config: `activationAfter` is the stage A start time, not the source bot's boundary. So intake never replays old history.
- [ ] `cli:local` is a member of the `khrbotnv` group.
- [ ] Owner OK to start stage A.

**Steps.**

| # | Who | Step | Verification |
|---|---|---|---|
| A1 | Operator | `intake.py poll --dry-run` | It lists only requests at or after the boundary. It sends nothing. |
| A2 | Operator | Start intake as a daemon (`poll`). | `intake.py status` shows a recent poll per project, and no errors. |
| A3 | Operator | Each day: run the shadow comparison report (match / mismatch / undecided per request). | Each source-bot request in the period has a row. |
| A4 | Operator | Each day: read `status` for `needs-operator` items. Check the thread, then `dismiss` or inject by hand. | `needs-operator` is 0 at the end of the day. |
| A5 | Operator | Each day: read the khr gateway audit. | Zero non-GET requests to GitLab (N7). |
| A6 | Owner | Each week: rule on each mismatch: accepted difference or defect. | Each mismatch has a ruling. |

**Exit criteria.** N1 to N7 hold. The parity checklist in PORT.md has no open item that the owner marks as blocking. Owner OK to start stage B.

**Rollback.** Stage A writes nothing to GitLab. To stop: stop the intake daemon. The source bot is not affected.

## Stage B: Rehearse

**Goal.** Practise the full cutover sequence on the box with fake data. Prove that rollback works. Shadow intake continues during stage B.

**Entry criteria.**

- [ ] Stage A exit criteria met.
- [ ] A scratch **private** GitLab project exists. It has no real users and no real content.
- [ ] A synthetic source-bot state backup exists (the `khr-handover` tests build one). It names the scratch project only.
- [ ] A second intake config and state directory for the rehearsal. It uses the scratch project. It never shares the shadow state.
- [ ] The publisher gaps in "Pre-flight" are closed, or the owner accepts each one.
- [ ] Owner OK to create `khr-publisher` with publishing off (go-live list items 1 and 2).

**Steps.** Run the full cutover sequence below (C1 to C10) against the scratch project and the synthetic backup. Replace "Eric" with the operator, who plays the source bot. Then run the rollback drill.

Rollback drill, each rehearsal:

1. After C7, post a test request on the scratch project.
2. Do the full rollback from C7 (see "Rollback by step").
3. Verify: the khr publisher can no longer write (a publish returns `verified` or `refused`, never `published`). The gateway audit shows no write after the rollback time.
4. Verify: no request has two replies. Search the scratch project's notes for each khr marker and each source marker. Each marker appears at most once.
5. Restore the stage B state and repeat C5 to C8.

**Exit criteria.** N8 clean rehearsals. The freeze window stayed within N9. Each rehearsal has a log with the start and end time of each step. Owner OK to schedule stage C.

**Rollback.** Stage B writes only to the scratch project. To stop: set publishing off (rule 4), remove the stage B write key from the khr gateway and stop the rehearsal intake.

## Pre-flight checklist (before stage C)

Do this on the day before the cutover, and again at the start of the freeze window.

- [ ] Stage A and stage B exit criteria met. Owner OK for the cutover date and time.
- [ ] Eric confirms the time, and that he can restart his bot on rollback for N10 days.
- [ ] The source bot can move its activation boundary forward (needed for rollback). Eric confirms how.
- [ ] Publisher gap 1 closed: the publisher marks the bot's to-dos done (PORT.md: this moves to the publisher at cutover). `publish.py` does not do this today.
- [ ] Publisher gap 2 closed: something posts the handover manifest's pending replies, or the cutover requires zero pending replies (C2). Intake stores them, but no component posts them today.
- [ ] The stage C gateway rules are ready in the khr gateway, not active. The write key is attached to `khr-publisher` alone, selective mode. Approve, merge, `PUT` and `DELETE` are blocked.
- [ ] The publisher manifest names the scratch project and the real projects. `publishEnabled` is `false` until C8.
- [ ] A fresh intake state directory for stage C. Its config `activationAfter` is empty until C3 gives the source boundary.
- [ ] Free disk on the box is enough for the backup, the manifest and one day of jobs.
- [ ] The comms messages below are ready to paste.
- [ ] Rollback contact: Eric is reachable during the freeze window and for 24 h after it.

## Stage C: Cutover

The freeze window starts at C1 and ends at C9. During the freeze window, no bot answers requests. New requests wait as GitLab to-dos. Intake finds them after C6, because they are newer than the boundary and are not in the manifest.

| # | Who | Step | Verification | Rollback |
|---|---|---|---|---|
| C0 | Owner | Post message M1 (freeze notice). | Message posted. | None needed. |
| C1 | Eric | Stop polling. Let the worker finish running jobs. | The source bot logs no new poll. | Eric starts polling again. |
| C2 | Eric | When the worker is idle, stop the service. Run `backup-state`. Give the backup file to the operator. | The source service is stopped. One backup file. | Eric starts the service. His state is unchanged. |
| C3 | Operator | `handover.py inspect --state <backup>`. Then `export` and `validate_manifest.py`. Store the manifest outside any checkout. | `inspect` shows no problems. Open work is zero: no `queued`, `running` or `publish-pending` job, and zero pending replies (or gap 2 is closed). `validate_manifest.py` passes. | If open work is not zero: Eric restarts the bot, drains it, and repeats C1 to C3. |
| C4 | Operator | Stop the shadow intake daemon. Set the stage C config `activationAfter` to the manifest's boundary. Run `intake.py import-handled --manifest <manifest>` on the fresh state. Then `poll --dry-run`. | `status` shows the import and zero `handover-open`. The dry run lists only requests that came after C1. Compare each listed note with the manifest: none is a handled request. | Delete the fresh stage C state. Go to "Hand back to Eric". |
| C5 | Operator | Token swap: activate the stage C gateway rule set and attach the write key to `khr-publisher`. `khrbotnv` keeps only the read-only key. | The khr gateway shows the write key on `khr-publisher` only. A `GET /api/v4/user` through the gateway returns the bot account. An approve call through the gateway is blocked. | Detach the write key. Restore the stage A rule set. |
| C6 | Operator | Start intake as a daemon with the stage C config. | `status` shows a poll per project. Any freeze-window request becomes `injected`. | Stop intake. Rollback from C5. |
| C7 | Operator | Enable publishing: `publishEnabled: true` in the manifest, `KHR_PUBLISH_ENABLED=1`, restart the `khr-publisher` group. | The publisher container env has the switch. | Rule 4: remove the env switch, restart the publisher group. |
| C8 | Operator, Owner | First supervised publish on the scratch private project: a test request through the full path. Owner reads the result. | Result `published`. The Draft MR, the topic branch and one note are on the scratch project. The note passes STE. The marker is present once. The to-do is done. No approve call in the gateway audit. | Rollback from C7. |
| C9 | Owner | Post message M2 (service resumed). End of the freeze window. | Message posted. | Not applicable. |
| C10 | Operator, Owner | Watch for N10. Owner reviews the first N11 real publishes before the reply goes to the thread. | Each day: no duplicate reply (one marker per job), no `needs-operator` left at the end of the day, gateway audit has only the expected writes, no STE refusal on a real job that was not handled. | See "Rollback by step". |

### Rollback by step

**Before C5 (no khr write was possible).** Go to "Hand back to Eric". Eric's state is unchanged, so his bot continues from where it stopped. Delete the stage C intake state. The shadow intake can start again.

**From C5 or later (khr may have written).**

1. Stop publishing (rule 4). Stop the intake daemon.
2. Detach the write key from `khr-publisher`. Restore the stage A rule set.
3. Operator: from intake `status` and the publisher's `publish-log.jsonl`, list each request that khr injected after C4, with its result: published, replied, or open. Use ids only.
4. Find the rollback time T: the time of step 1.
5. Eric: move the source bot's activation boundary forward to T. So the source bot does not run requests that khr already took. Then go to "Hand back to Eric".
6. Owner: for each request in the list that is still open, post M4 in its thread, or ask Eric to run it again by hand.

Why there are no duplicate posts: before C5, khr cannot write. After C5, each khr note has its own marker. The source bot checks its own marker before it posts, and it does not see khr's marker. So the boundary move in step 5 is the guard. Do not restart the source bot before step 5 is done.

**Hand back to Eric.**

1. Confirm that the khr publisher cannot write (rule 4, and no write key in the khr gateway).
2. Eric starts the source bot. It polls again.
3. Verify: the source bot answers the next new request. Its reply appears once.
4. Owner: post M3.

## Comms (paste-ready)

The owner posts these by hand. Replace the text in angle brackets.

**M1: freeze notice (Slack and the tracking Jira issue).**

> The Vulkan spec bot moves to a new service on <date> at <time UTC>. During the move, the bot does not answer. The move takes approximately <N9 target> minutes. Do not repeat your request. The bot answers requests that you send during the move after the move is complete.

**M2: service resumed.**

> The move of the Vulkan spec bot is complete. The bot answers requests again. Requests that you sent during the move are in the queue now. If you see a problem with a reply, tell <owner>.

**M3: rollback.**

> We stopped the move of the Vulkan spec bot. The previous service answers requests again. The previous service does not answer requests that you sent between <C5 time> and <rollback time>. If one of your requests has no reply, send it again.

**M4: GitLab note on an open request after a rollback.**

> This request did not complete because we stopped a service change. Send the request again to run it.

**M5: to Eric, the day before the cutover.**

> Hi Eric, the cutover is on <date> at <time UTC>. At that time, please stop polling, let the worker finish, stop the service and run backup-state. Then send me the backup file. Please stay available for <N9 hard limit> minutes for a possible rollback. Also: how do I move the bot's activation boundary forward if we roll back?

## Open items

- Publisher gap 1 (to-do marking) and gap 2 (pending replies) block stage C unless the owner accepts a workaround.
- The source bot's open Draft MRs (`mr-open` publications in the manifest) stay human-owned for the khr publisher. A follow-up request on one of them fails explicitly. The owner decides: Eric closes or finishes them before C1, or M2 tells requesters.
- The source bot cannot read khr's reply marker. So rollback depends on the boundary move (rollback step 5). Eric must confirm that his bot supports it.
