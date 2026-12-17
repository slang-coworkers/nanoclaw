# khr cutover runbook

This runbook moves GitLab request handling from the source bot (khrbotnv, owned by Eric) to the khr install. It has three stages: A Shadow, B Rehearse, C Cutover. Each stage has entry criteria, steps, verification, exit criteria and rollback.

Background is in [PORT.md](PORT.md): the go-live list, "Live intake (watch-only)" and "Takeover: history import". This file holds no install values. Project ids, account names, hosts, ports and tokens stay in the install's local configuration.

**Gateway policy per stage.** The full rules are in the stage A/B/C gateway rule set (`container/spines/khr/gateway-rules.md`). In short:

- Stage A permits GitLab `GET` only.
- Stage B adds only the publisher endpoints of PORT.md go-live item 3, for the scratch project only. Real projects stay read-only.
- Stage C starts with writes to the scratch project only. It permits writes to real projects only after C8 passes.
- Every policy denies approve, merge, `PUT`, `DELETE` and all other writes.

Before stage A, the operator exports each policy to a file in the install's local configuration, gets it reviewed, and tests that it can be restored.

## Roles

| Role | Does |
|---|---|
| **Owner** | Decides each gate. Gives each explicit OK. Approves held gateway requests. Posts all human messages (Jira, Slack, GitLab) by hand. |
| **Eric** | Runs the source bot: stop, drain, `backup-state`, the boundary migration and the restart on rollback. Leaves his open MRs as they are: khr adopts them (F5). |
| **Operator** | Works on the box only through the operator's tmux pane, after the hostname guard. Runs intake, handover, `ncl` and gateway commands for the khr install only. |

## Rules for every stage

1. Never touch the prod install on the same box. Use only the khr install's checkout, its service unit, its data directory and its own OneCLI. Before each command block, run the hostname guard and confirm the working directory is the khr checkout.
2. Only one bot may write to GitLab at a time. Before the token swap (C5), the source bot is the only writer. After it, the khr publisher is the only writer.
3. A bot never approves an MR. The gateway blocks the approve and merge endpoints in every stage. A bot never posts text that is not ASD-STE100.
4. **The on/off switch for publishing is the gateway** (owner decision): the write key attached to `khr-publisher` and the stage policy. `--execute` and `"publishEnabled": true` in the publisher manifest stay as guards in `publish.py`. `KHR_PUBLISH_ENABLED` is not an operating switch. **To stop publishing:**
   1. Detach the write key from `khr-publisher`, or restore the stage B policy (writes to the scratch project only). Do this first.
   2. Then set `publishEnabled` to `false` and restart the publisher group.
   3. Wait until the old publisher processes stop and no write is in progress. Verify in the gateway audit. Only then is publishing stopped.
5. If a verification fails, stop. Do the rollback for that step. Do not improvise a fix during the freeze window.

## Numeric criteria

N1 to N5 are owner decisions. N6 to N11 are defaults. They apply unless the owner changes them.

| Id | Criterion | Value | Status |
|---|---|---|---|
| N1 | Stage A minimum duration | 14 consecutive calendar days | decided |
| N2 | Stage A minimum real requests compared | 30; replayed requests count, at least 10 of them live | decided |
| N3 | Stage A clean tail: no unexplained mismatch in the last | 10 consecutive compared requests **and** 7 days | decided |
| N4 | Stage A match rate (match / (match + mismatch)) over the whole stage | at least 80 % | decided |
| N5 | Stage A undecided share | at most 15 % of compared requests | decided |
| N6 | Requests missed by intake (handled by the source bot, never injected) | 0 unexplained; the known to-do deletion gap counts as explained only with evidence | default |
| N7 | Non-GET GitLab requests in the khr gateway audit in stage A, apart from read-only `POST …/git-upload-pack` fetches (PORT.md) | 0 | default |
| N8 | Stage B clean rehearsals, end to end, each with a rollback drill | 2 | default |
| N9 | Freeze window target / hard limit (C1 to C9) | 60 min / 120 min | default |
| N10 | Watch period after cutover | 7 days **and** 20 real publishes | default |
| N11 | Real publishes whose note POST the owner approves at the gateway | the first 5 | default |

Stage A ends when N1 and N2 are both met, and N3 to N7 hold at that time.

"Unexplained" means the operator cannot name a cause in the shadow comparison report. An explained mismatch has a cause and an owner ruling: "accepted difference" (for example STE wording, see PORT.md "Writing") or "defect" (fix it, then the N3 tail starts again).

## Stage A: Shadow

**Goal.** The khr bot runs real requests through live intake and posts nothing. The operator compares its results with the source bot's results.

**Entry criteria.**

- [ ] khr install is up: host service, khr OneCLI, the shadow writer group and `orchestrator`. `khr-publisher` is **not** created.
- [ ] The khr gateway holds only the read-only GitLab token (`read_api`, `read_repository`) for the bot account, with the stage A policy.
- [ ] Intake config: `activationAfter` is the stage A start time, not the source bot's boundary. So intake never replays old history.
- [ ] Intake and the hourly report run in the `khr-ops` container, `mode` `shadow` (`container/skills/khr-ops`). The host intake unit is stopped and disabled. khr-ops is on an internal docker network that the khr gateway is on, and the env file's proxy URLs use the gateway's in-network address and container proxy port (`gateway` in the ops config), not the host port. `khr_ops.py check` passes: it refuses otherwise, and so does the container.
- [ ] Intake `intervalSeconds` is 60 for stage A (owner decision).
- [ ] `cli:local` is a member of the shadow writer group.
- [ ] Owner OK to start stage A.

**Steps.**

| # | Who | Step | Verification |
|---|---|---|---|
| A1 | Operator | `intake.py poll --dry-run` | It lists only requests at or after the boundary. It sends nothing. |
| A2 | Operator | Start `khr-ops` (intake `poll` and the hourly report). | `intake.py status` shows a recent poll per project, and no errors. |
| A3 | Operator | Each day: run the shadow comparison report (match / mismatch / undecided per request). | Each source-bot request in the period has a row. |
| A4 | Operator | Each day: read `status` for `needs-operator` items. Check the thread, then `dismiss` or inject by hand. | `needs-operator` is 0 at the end of the day. |
| A5 | Operator | Each day: read the khr gateway audit. | Zero non-GET requests to GitLab (N7). |

The `khr-supervise` report, which khr-ops writes every hour, covers A3 to A5: it runs the shadow comparison, lists `needs-operator` items and stuck or blocked jobs, and computes N1 to N7 (N7 only with a gateway log source, which khr-ops does not have). The orchestrator posts its summary each night. The operator still acts on each item and gives the A6 rulings.
| A6 | Owner | Each week: rule on each mismatch: accepted difference or defect. | Each mismatch has a ruling. |

**Exit criteria.** N1 to N7 hold. The parity checklist in PORT.md has no open item that the owner marks as blocking. Owner OK to start stage B.

**Rollback.** Stage A writes nothing to GitLab. To stop: stop `khr-ops`. The source bot is not affected.

## Stage B: Rehearse

**Goal.** Practise the full cutover sequence on the box with fake data. Prove that rollback works. Shadow intake continues during stage B.

**Entry criteria.**

- [ ] Stage A exit criteria met.
- [ ] A scratch **private** GitLab project exists. It has no real users and no real content.
- [ ] A synthetic source-bot state backup exists (the `khr-handover` tests build one). It names the scratch project only.
- [ ] A second intake config and state directory for the rehearsal. It uses the scratch project. It never shares the shadow state.
- [ ] The four publisher features (F1 to F4 in "Pre-flight") are merged.
- [ ] The GitLab protections (G1 to G3 in "Pre-flight") are set on the scratch project.
- [ ] Owner OK to create `khr-publisher` with publishing off (go-live list items 1 and 2).

**Steps.** Run the full cutover sequence below (C1 to C10) against the scratch project and the synthetic backup. Replace "Eric" with the operator, who plays the source bot. Include these requests:

- a complete job with changes (the normal path);
- an unsupported `{model=…}` override;
- a job that ends `failed` or `blocked`;
- a complete job with no changed repository;
- a synthetic backup with one owed reply;
- an acknowledgement in the configured `ackStyle`, once (F4): a started request gets the source bot's status note before the job's own reply, edited to the final state, and a request the source bot already acknowledged keeps its note;
- a follow-up on a source-bot MR, once on a Draft MR and once on a ready MR (F5): new commits fast-forward the MR's own branch, and its draft state, title and description stay unchanged;
- a follow-up on the issue of a source-bot change set (F5): it continues that change set's MRs;
- a request on an MR that a person opened (F5): a new Draft MR from a new `codex/khrbot-…` branch, a reply in the request's discussion, and the person's branch unchanged.

Verify each feature: F1 marks each handled to-do done. F2 posts the owed reply once. F3 posts one STE reply for each request that ends without a publish. F4 posts the acknowledgement in the configured style, once, never after the final reply, and edits the status note's `Job status:` line to the final state. F5 pushes only leased fast-forwards to bot-owned MR branches in the change set, and never to a person's branch. F6 replies with the source bot's first line and marker, once per request. Verify each protection: a merge, a push to a target branch and an approval by the bot account are refused by GitLab, also when the gateway rule is removed for the test.

Then run the rollback drill.

Rollback drill, each rehearsal:

1. After C7, post a test request on the scratch project.
2. Do the full rollback from C5 (see "Rollback by step"), including the source-bot boundary migration on the rehearsal copy.
3. Verify: the khr publisher cannot write (a publish returns `verified` or `refused`, never `published`). The gateway audit shows no write after T.
4. Verify for each original request, keyed by project and trigger note id: count the terminal answers of both bots together. The total must be at most one. Both bots write the same terminal marker (`<!-- khrbot:complete|failed|rejected:<source key> -->`) from the same account, so count terminal markers per source key, whichever bot posted them: two on one request fail the drill, even with different kinds. A status note (`khrbot:ack:`, posted by either bot) or an "eyes" award is not a terminal answer. Also verify that each marker appears at most once.
5. **Shared markers after the hand-back.** The source bot reads khr's terminal markers as its own. Show both directions on the rehearsal copy:
   - a request that khr answered (a terminal marker on GitLab) is not answered again by the source bot after it restarts;
   - a request at or after T that khr only acknowledged (a `khrbot:ack:` status note, no terminal marker, no push or MR) is finished by the source bot: one terminal reply, and its status note moves to the final state.
6. Restore the stage B state and repeat C5 to C8.

**Exit criteria.** N8 clean rehearsals. The freeze window stayed within N9. Each rehearsal has a log with the start and end time of each step. Owner OK to schedule stage C.

**Rollback.** Stage B writes only to the scratch project. To stop: stop publishing (rule 4) and stop the rehearsal intake.

## Pre-flight checklist (before stage C)

Do this on the day before the cutover, and again at the start of the freeze window.

- [ ] Stage A and stage B exit criteria met. Owner OK for the cutover date and time.
- [ ] Eric confirms the time, and that he can restart his bot on rollback for N10 days.
- [ ] **Boundary migration rehearsed.** Eric did it on a copy of the source state. The source bot refuses a boundary change in its config alone, and it has no command to change the boundary. The migration is:
  1. Stop the service. Back up the state and the config.
  2. Write T in UTC with `+00:00` (the form the bot stores).
  3. Set the config `inbox.activationAfter` and the SQLite `metadata` row `inbox_activation_after` to that same value. Change no other row.
  4. Verify both values and the database integrity before the restart.
  5. On a failure, keep the service stopped and restore both backups.
- [ ] **Publisher features** (owner decision: built before stage C). Each one is merged and rehearsed in stage B:
  - **F1:** the publisher marks the bot's to-dos done (PORT.md: this moves to the publisher at cutover).
  - **F2:** the publisher posts the replies that the handover manifest lists as owed, each once, with a marker check first.
  - **F3:** a request that ends without a publish gets one STE reply on GitLab: an intake rejection (for example a model override), a `failed` or `blocked` job, and a complete job with no change.
  - **F4:** each request intake starts gets one acknowledgement, as the source bot's users expect, in the publisher manifest's `ackStyle` (`note`, `emoji` or `note+emoji`): the source bot's own status note (its `deploymentId`, default `khrbot-production`), edited as the job moves on, and its open status notes taken over (`KHR_REPLIES owed`). It is not an answer.
  - **F5:** follow-ups on any MR the bot account owns, as the source bot does: a follow-up adds commits to the change set's open MRs (draft or ready) with a leased fast-forward of their branch, and never changes draft state, title or description. The change set is the handover manifest's `publications` (the C3 copy at `<khr-publisher group>/khr-handover.json`) plus the MRs khr created, and each MR is checked again on GitLab before a push. New work uses the source bot's branch scheme (`codex/khrbot-<deploymentId>-<short id>-<digest>`) and title (`Draft: khrbot: …`). A request on a person's MR starts a new Draft MR and never touches the person's branch.
  - **F6:** the final reply is the source bot's: first line ``khrbot job `<short id>` completed.`` or ``… failed before completion:``, and the trailing marker `<!-- khrbot:<kind>:<source key> -->`. A request that already has a terminal reply with that marker, from either bot, gets no second one.
- [ ] **GitLab protections** (owner decision), on each real target project and on the scratch project:
  - **G1:** each target branch is protected. The bot account is in neither "allowed to merge" nor "allowed to push and merge".
  - **G2:** the MR approval rules exclude approvals by the bot account.
  - **G3:** the bot account has the Developer role, not higher.
- [ ] The stage C gateway policy is ready in the khr gateway, not active. It permits only the endpoints that F1 to F4 and the publisher use. The write key is attached to `khr-publisher` alone, selective mode. Approval is required for each note `POST` and status note `PUT` on real projects.
- [ ] Eric's open MRs stay open (F5 adopts them). The publisher and writer manifests have the same `deploymentId` as the source bot (default `khrbot-production`) and `identity` set to the bot account's name and email, so branch names and commit authors continue unchanged.
- [ ] The gateway rules from `gateway-rules.json` (MR source `codex/khrbot-*`, title `Draft: khrbot: …`) are applied on the khr gateway.
- [ ] The publisher manifest names the scratch project and the real projects. `publishEnabled` is `false` until C7.
- [ ] Production intake config sets `replyGroupDir` to the `khr-publisher` group folder. Without it, intake rejections that the author can fix get no reply (F3), started requests get no acknowledgement (F4), and a job the watchdog gives up as stalled gets no failure reply (F6).
- [ ] Production intake config keeps the stalled-job watchdog on: `stallMinutes` (default 20) and `maxResumes` (default 2), or values the owner chose. `stallMinutes` 0 turns it off, and then a job that stops without an outcome gets no answer.
- [ ] A scheduled task in the `khr-publisher` group sends `KHR_REPLIES rejections` every minute, behind the `reply_gate.py` script gate (khr-publishing, "The scheduled reply task"). With the approval holds above, the gate wakes the agent (no `--send`); `--send` only if the owner removes the holds on reply writes. Nothing else empties the rejection queue.
- [ ] **Production writer group.** Stage C has a separate production writer group with its own workspace, sessions and an empty jobs directory, and no shadow `khr-journal.jsonl`. The production writer keeps the `khrbotnv` name, because the workflows send to it by that name. Rename the shadow group before you create the production writer. Production intake and the publisher destinations point at the production writer. Keep the shadow group, its files and its intake state for rollback.
- [ ] A fresh intake state directory for production intake. Do not start production intake until C3 gives `activationAfter`. Its first sweep reads the old to-dos back to the source boundary. The owner accepts this cost (default decision).
- [ ] Free disk on the box is enough for the backup, the manifest and one day of jobs.
- [ ] The comms messages below are ready to paste.
- [ ] Rollback contact: Eric is reachable during the freeze window and for 24 h after it.

## Stage C: Cutover

The freeze window starts at C1 and ends at C9. During the freeze window, no bot answers real requests. New requests wait as GitLab to-dos. Production intake finds them in C9.

| # | Who | Step | Verification | Rollback |
|---|---|---|---|---|
| C0 | Owner | Post message M1 (freeze notice). | Message posted. | None needed. |
| C1 | Eric | Stop polling. Let the worker finish running jobs. | The source bot logs no new poll. | Eric starts polling again. |
| C2 | Eric | When the worker is idle, stop the service. Run `backup-state`. Give the backup file to the operator. | The source service is stopped. One backup file. | Eric starts the service. His state is unchanged. |
| C3 | Operator | `handover.py inspect --state <backup>`. Then `export` and `validate_manifest.py`. Store the manifest outside any checkout, and put a copy at `<khr-publisher group>/khr-handover.json` for F2 and F5 (its `publications` are the source bot's change sets). | `inspect` shows no problems. Open work is zero: no `queued`, `running` or `publish-pending` job. Owed replies are listed; F2 posts them after C9. `validate_manifest.py` passes. Fallback, only if F2 fails in stage B: require zero owed replies here. | If open work is not zero: Eric restarts the bot, drains it, and repeats C1 to C3. |
| C4 | Operator | Stop the shadow intake (`khr-ops`, see below). Set the production intake config `activationAfter` to the manifest's boundary. Run `intake.py import-handled --manifest <manifest>` on the fresh state. Then `poll --dry-run`. | `status` shows the import and zero `handover-open`. The dry run lists no request that the manifest handled. A request created before C1 that the source's last poll missed is valid takeover work. Reconcile by note id, not by the C1 time. | Delete the fresh production state. Go to "Hand back to Eric". |
| C5 | Operator | Token swap: activate the stage C policy (writes to the scratch project only). Attach the write key to `khr-publisher`. The writer groups keep only the read-only key. | The khr gateway shows the write key on `khr-publisher` only. A `GET /api/v4/user` through the gateway returns the bot account. An approve call is blocked. A write to a real project is denied. | Detach the write key. Restore the stage A policy. |
| C6 | Operator | Keep production intake stopped. With publishing off, let the shadow and rehearsal hand-offs to the publisher finish. Use only the rehearsal intake for C8. | No shadow or rehearsal package waits for the publisher. A write to a real project is denied. | Stop the rehearsal intake. Rollback from C5. |
| C7 | Operator | Set `publishEnabled: true` in the publisher manifest. Restart the `khr-publisher` group. The write key from C5 is the on switch, for the scratch project only. | A new publisher process reads the manifest. Gateway writes are still scratch-only. | Rule 4. |
| C8 | Operator, Owner | First supervised publish on the scratch private project: a test request through the full path. Owner reads the result. | Result `published`. The Draft MR, the topic branch and one note are on the scratch project. The note passes STE. The marker is present once. The to-do is done. No approve call in the gateway audit. | Rollback from C5. |
| C9 | Operator, Owner | Permit gateway writes to real projects, with approval required for each note `POST` until N11 publishes are released. Start production intake (`khr-ops` in `production` mode, intake `intervalSeconds` 15). Confirm a poll per project. Send `KHR_REPLIES owed` to the `khr-publisher` group. Then the owner posts M2. End of the freeze window. | Freeze-window requests become `injected`. F2 posts each owed reply once. A real note `POST` waits until the owner reads and approves its exact body. | See "Rollback by step". |
| C10 | Operator, Owner | Watch for N10. Keep note `POST`s on real projects approval-gated until the owner releases the first N11 real publishes. | Each day: no request with more than one terminal answer, no `needs-operator` left at the end of the day, each request has a GitLab reply (F3 covers the ones without a publish), each handled to-do is done (F1), the gateway audit has only the expected writes, no STE refusal on a real job that was not handled. | See "Rollback by step". |

**khr-ops at C4.** The shadow comparison stops at cutover. The switch is one change in the khr-ops config, `"mode": "shadow"` to `"production"`, and a container restart: `systemctl --user stop khr-ops` at C4, then `systemctl --user start khr-ops` at C9. Production mode runs only the production intake (its own fresh state and config, `intervalSeconds` 15) and an hourly health report for C10; it never starts the shadow intake or khr-shadow, and it refuses to start if its mounts would include the shadow state, which stays untouched for rollback. Rollback: `"mode": "shadow"` and restart.

### Rollback by step

**Before C5 (no khr write was possible).** Go to "Hand back to Eric". Eric's state is unchanged, so his bot continues from where it stopped. Delete the production intake state. The shadow intake can start again.

**From C5 or later (khr may have written).**

1. Stop publishing (rule 4): detach the write key first. Stop production and rehearsal intake. Wait until the old publisher processes stop and no write is in progress. Verify the final GitLab state and the gateway audit.
2. Record T after that verification. T must be later than the timestamp of each source note that khr handled. Only a request that khr acknowledged and did nothing else for (a status note, no reply, push or MR) may be at or after T: the source bot finishes it (rollback drill step 5). Restore the stage A policy. Keep the writes revoked.
3. Make an inventory, by note id, of each eligible request at or after the manifest's boundary and before T that the manifest does not resolve. Include requests that were not found, queued, rejected, `needs-operator` or injected. Use GitLab, the intake database and logs, and the writer outcomes. `status` gives counts, not the ids of injected requests. Match the publisher's `jobs/*/verified.json` with `publish-log.jsonl` by publication key. Keep this evidence.
4. Check GitLab for partial pushes, MRs and notes. A refusal does not prove that nothing was written. Give each request in the inventory a confirmed result and a recovery owner. Keep the existing branch and MR links. Arrange the missing replies, but do not repeat a completed write.
5. Eric: do the rehearsed boundary migration to T. Verify that each request that the boundary excludes is complete or has an agreed recovery action. Then go to "Hand back to Eric".
6. Owner: post M4 only for a request that has no completed publication and no reply. For a request with a partial publication, give its existing links and the recovery plan.

Why there are no duplicate posts: before C5, khr cannot write. After C5, a khr terminal reply carries the source bot's own marker (F6), so the source bot does not answer that request again. khr's other writes carry no terminal marker: intake rejections (khr's `khr-reply:rejected` marker), and pushes and MRs without a final reply. For those, the boundary migration in step 5 is the guard. A status note alone is not an answer: a request that khr only acknowledged may be at or after T, and the source bot finishes it (step 2). Do not restart the source bot before step 5 is done.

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

> We stopped the move of the Vulkan spec bot. The previous service answers requests again. We checked all requests from before <T>. If your request needs recovery, we will tell you. Do not repeat a request that already has a change or a reply.

**M4: GitLab note on an open request after a rollback.**

> This request did not complete because we stopped a service change. Send the request again to run it.

**M5: to Eric, the day before the cutover.**

> Hi Eric, the cutover is on <date> at <time UTC>. At that time, please stop polling, let the worker finish, stop the service and run backup-state. Then send me the backup file. Please stay available for <N9 hard limit> minutes for a possible rollback. Before that day, please rehearse the boundary migration on a copy of your state, as the runbook describes.

## Open items

- F1 to F6 must be merged before stage B starts.
- The source bot reads khr's terminal reply markers as its own (F6: same account, same `<!-- khrbot:<kind>:<source key> -->`), so it does not answer again a request that khr answered (rollback drill step 5). The markers do not cover the rest of what khr did: an intake rejection carries khr's own `khr-reply:rejected` marker, a partial publication or an owed acknowledgement has no terminal marker, and the to-dos that khr marked done are not in the source state. Rollback still needs the rehearsed offline boundary migration (config and metadata) to T, so the source bot does not start again on the requests before T. Never reset the source database to change the boundary.
