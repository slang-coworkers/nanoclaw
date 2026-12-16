---
name: khr-intake
license: MIT
description: 'Host-side live intake for the khr install, watch-only: poll the bot account''s GitLab to-do list (GET only), apply the mention, authorization and bounded-context rules, stage each new request and inject it once over the install''s CLI socket. Also imports the source bot''s handover manifest. An operator process on the install host, never run by an agent; it never writes to GitLab.'
provides: []
---

# khr intake (live, watch-only)

**This is a host-side operator component.** It runs as a long-lived process for the install, next to the nanoclaw host process: in the `khr-ops` container (`container/skills/khr-ops`), whose only way out is the khr gateway, or, for a rollback, as a host unit (below). It does not run inside an agent container, and no coworker type lists it.

It never writes to GitLab. It does not mark to-dos done and posts nothing. Marking to-dos done belongs to the publisher, behind the go-live gate (`container/spines/khr/PORT.md`).

## What one poll does

For each configured project: **source → queue → resolve → gate → stage → inject → confirm**.

1. **Source.** An `EventSource` finds candidate notes. Today that is `TodoSource`, which reads the bot account's to-do list.
2. **Queue.** Each page's candidates go into the durable discovery queue, in the same transaction as the sweep position after that page. A later failure in the poll never loses them.
3. **Resolve.** Intake drains the queue on its own share of the request budget. A queued request is released only after a complete sweep covers it (see "Discovery"), then in note order per issue or MR. It reads the issue or MR and the note itself by id (`GET …/notes/<id>`), then the discussions.
4. **Gate.** Intake applies every rule in PORT.md's "Bounded-context rules" table to the re-read note.
5. **Stage.** Intake writes `request.json`, `reference-context.md` and the discussion snapshot into `<jobsDir>/<job>/`. The agent sees them at `/workspace/agent/jobs/<job>/`.
6. **Inject.** Intake sends one routed line over the CLI socket. Without `replyGroupDir` (a watch-only install, stage A shadow) the line says "Live request (watch-only: never publish)" and `request.json` has `mode` `live-watch-only`. With `replyGroupDir` (khr-publisher publishes) it says "Live request" and `mode` is `live`, so the worker hands its package off (`khr-implement` step 9). The thread is the issue or MR. With threading on (the dashboard default), each issue or MR gets its own session, and follow-ups share it, in note order. With threading off, the router drops the thread and every request goes to one session.
7. **Confirm.** Intake finds the line in the session's `inbound.db` before it records `injected` (see "Confirmation").
8. **Acknowledge.** With `replyGroupDir` set, intake queues the request's acknowledgement for khr-publisher, and later `running` once the worker starts the job (see `replyGroupDir`). Intake itself still writes nothing to GitLab.

| Script | Role |
|---|---|
| `scripts/intake.py` | Config, the pipeline, staging, injection and the commands |
| `scripts/sources.py` | `Candidate`, the `EventSource` interface and `TodoSource` |
| `scripts/gitlab_read.py` | GitLab client that can only read: GET to `/api/v4` on one host, no redirects, no credentials, a request budget |
| `scripts/mention.py` | Mention parser and the `{model=…}` block |
| `scripts/context.py` | Reference context (20k cap, 50 labels, inline position plus a 4k hunk) and the discussion snapshot |
| `scripts/state.py` | SQLite state, the discovery queue, snapshot progress and the single-instance lock |
| `scripts/staging.py` | Writes job files by directory descriptors, never through a symlink |
| `scripts/confirm.py` | Read-only check that the host wrote the line to a session `inbound.db` |
| `scripts/verify_source.py` | **Agent-side.** The first step of `khr-implement`: re-reads the note and stops a superseded job |
| `scripts/handover.py` | Validation and import of the `khr-handover/1` manifest |

## Config

One JSON file, install-local, **outside the repository checkout**. Intake refuses a config file, `stateDir` or `groupDir` inside the checkout. The one exception is a `groupDir` under `<checkout>/groups/`, which is the install's gitignored per-group data that the agent mounts. Unknown keys are refused. All values below are examples.

```json
{
  "gitlabUrl": "https://gitlab.example.org",
  "account": {"username": "example-bot", "userId": 1234},
  "projects": [101, 102],
  "allowAuthorIds": [11, 12],
  "activationAfter": "2026-12-01T00:00:00Z",
  "cliSocket": "/home/op/khr-install/data/cli.sock",
  "channelType": "dashboard",
  "platformId": "dashboard:khrbotnv",
  "stateDir": "/home/op/.local/state/khr-intake",
  "groupDir": "/home/op/khr-install/groups/khrbotnv",
  "jobsDir": "/home/op/khr-install/groups/khrbotnv/jobs",
  "agentGroupId": "ag-example",
  "replyGroupDir": "/home/op/khr-install/groups/khr-publisher",
  "intervalSeconds": 15
}
```

| Key | Meaning |
|---|---|
| `gitlabUrl` | `https://<host>`, no path |
| `account` | the bot account's username (no `@`) and numeric id. Each poll checks them against `GET /api/v4/user` through the gateway |
| `projects` | numeric project ids only |
| `allowAuthorIds` | numeric ids of the authors who may run commands. To accept any human author instead, leave it out and set `"allowAnyAuthor": true`. One of the two is required. Bots and the bot account are always rejected |
| `activationAfter` | ISO-8601 with a timezone, required. Both the to-do and the note must be at or after it. It cannot change once state exists |
| `cliSocket`, `channelType`, `platformId` | where injected lines go: the install's `data/cli.sock` and the agent group's wired chat |
| `stateDir` | intake state (mode 0700 directory, 0600 files) |
| `groupDir` | the agent group's folder on the host: the trusted staging anchor. Its parent (`groups/`) and the folder itself must be owned by the host user; each poll checks this and stops with exit 2 if not |
| `jobsDir` | the agent group's jobs directory on the host. It must be exactly `<groupDir>/jobs`, because the workflow reads `/workspace/agent/jobs/<job>`. It is checked by name only, never resolved |
| `sessionPrivilege` | `open` (default) or `closed`: the session privilege the host gives the CLI sender (`privilegeForSender("cli:local")`, src/modules/session-privilege). It is `open` unless the install sets `NANOCLAW_SESSION_PRIVILEGE=enforce` and `cli:local` qualifies for closed. Intake cannot evaluate that itself (it reads the host's env and evidence files). A wrong value fails closed: the line is not confirmed and the request becomes `needs-operator` |
| `channelThreads` | the target channel's thread facts, which live in the adapter's code, not in the DB: `{"supportsThreads", "dm", "group"}` (booleans: the adapter's capability and its declared `threads` defaults). Optional for `dashboard`, whose adapter declares `supportsThreads: true` and no defaults, so all three are true. Required for any other `channelType` |
| `agentGroupId` | the id of the agent group the lines go to. Confirmation looks only at its sessions |
| `intervalSeconds` | poll interval, default 15 (minimum 5), with ±20 % jitter. Stage A uses 60 (owner decision); production goes back to 15 (CUTOVER.md) |
| `maxRequestsPerProject` | GitLab request budget per project per poll, default 200 |
| `maxPagesPerScan` | to-do pages read per poll, across the sweep, default 20 (100 per page) |
| `doneIntervalSeconds` | the shortest time between the starts of two sweeps, default 10 (0 allowed) |
| `modelAliases` | the `{model=…}` alias set, copied from the source bot's config. With none, every `{model=…}` block is rejected as `unknown-model`. A valid block is still rejected for now (see "Model overrides") |
| `replyGroupDir` | optional: khr-publisher's group folder on the host (not `groupDir`). For a rejection the author can fix (`empty-command`, `invalid-model-block`, `unknown-model`, `model-override-unsupported`), intake writes one `khr-reply-request/1` file into its `replies/`, through the same staging checks. The publisher posts a fixed reply once (`reply.py rejections`). For each request it injects (status `injected`, also one settled after an interruption), intake queues an acknowledgement the same way: `p<project>-n<note>-ack.json`, reason `accepted`. The publisher posts it once, in its manifest's `ackStyle` (the source bot's status note at `queued`, an "eyes" award, or both), so the author knows the bot saw the tag; it is not an answer. When the worker has prepared the job (a regular `targets.json` in `<jobsDir>/<job>/`, read with `lstat` only), intake queues `p<project>-n<note>-running.json`, reason `running`, once (the row's `ack_state`), and the publisher moves the status note to `running`. A job the watchdog gives up gets `p<project>-n<note>-stalled.json`, reason `stalled` (see "Stalled jobs"). Without the key, those rejections, acknowledgements and failure replies stay silent on GitLab. A dry run queues nothing |
| `drainRequests` | the share of `maxRequestsPerProject` kept for draining the queue, default half. It must be at least `snapshotPagesPerPoll + 4` (see "Errors and limits"). Discovery gets the rest, which must be at least 1 request per poll. Drain also gets what discovery did not use |
| `snapshotPagesPerPoll` | discussion pages read per request per poll, default 10. Each snapshot is read twice (see "Stable snapshot"). A longer list is read over several polls; there is no upper limit |
| `confirmTimeoutSeconds` | how long to wait for the line in `inbound.db`, default 30 |
| `stallMinutes` | how long an injected job may show no progress before the watchdog acts, default 20. 0 turns the watchdog off (see "Stalled jobs") |
| `maxResumes` | resume lines the watchdog sends to one stalled job before it gives the job up, default 2. 0 gives a stalled job up at once |
| `maxModelWaits` | resume lines the watchdog sends to a job whose last turn ended on a temporary model failure (a 429 rate limit, an overload, a 5xx), default 8: 5, 10, 20, 40, then 60 minutes apart. They do not count against `maxResumes`. 0 treats such a turn as a stall (see "Stalled jobs") |
| `dataDir` | the install's `data/` directory, which holds `v2.db` and `v2-sessions/`. Default: the directory of `cliSocket` |
| `directGitLab` | `true` skips the gateway guard below. **Tests only** (they read through a fake transport); khr-ops refuses a config that sets it. Default false |

GitLab is reached only through the install's credential gateway. Set `HTTPS_PROXY` to the gateway proxy URL and `SSL_CERT_FILE` to its CA. The gateway requires an agent identity on every request (a request without one is refused with `407`). So the proxy URL must carry the gateway identity of the `khr-intake` gateway agent, which gets the read-only GitLab key and GitLab API reads only (rule `khr-intake-allow` in `container/spines/khr/gateway-rules.md`). That URL is a credential: the operator puts it in a mode 0600 `EnvironmentFile` for the service. It is never committed, never written into the config file, and never logged.

**The gateway guard.** `poll` (also `--once` and `--dry-run`) checks its environment before it reads anything, and refuses (exit 2, `refused` with the reasons) unless: `HTTPS_PROXY` (or `https_proxy`; both must agree if both are set) is a proxy URL with a host and a port; `NO_PROXY` does not send the GitLab host around it; and `SSL_CERT_FILE` is a non-empty file. So intake run by hand without the gateway environment never reads GitLab directly. The check is `require_gateway` in `scripts/gitlab_read.py`; khr-shadow and the khr-ops supervisor run the same one. `status`, `import-handled` and `dismiss` read no GitLab and need no proxy.

**Use the port for where intake runs.** The gateway's container config (the OneCLI SDK's `getContainerConfig`) gives the proxy port **inside** the gateway container. In `khr-ops`, intake's proxy URL (`KHR_INTAKE_PROXY` in the khr-ops env file) uses the gateway's in-network address and that container port; see "Two contexts, two ports" in khr-ops' SKILL.md. On the host (the rollback unit), its proxy URL must use the port that the khr gateway container publishes on the host: `docker port <khr gateway container> <proxy port>/tcp`. Never use the in-container port on the host. Another OneCLI gateway on the same host (another install's) can own that port on the host. A URL with it reaches the wrong gateway, which refuses the request (an invalid agent token): no data is at risk, but intake cannot read GitLab. Check the mapping before you write the env file.

The gateway's GitLab token must be read-only (`read_api`), and the gateway also blocks write methods. Intake holds no GitLab token.

## Commands

```bash
I=container/skills/khr-intake/scripts/intake.py
python3 -I $I --config <config> poll --dry-run        # list what would be injected; write and send nothing
python3 -I $I --config <config> poll --once           # one poll
python3 -I $I --config <config> poll                  # daemon loop
python3 -I $I --config <config> import-handled --manifest <handover.json>
python3 -I $I --config <config> status
python3 -I $I --config <config> dismiss --project-id P --note-id N [--reason TEXT]
```

- `--dry-run` opens the state read-only (or not at all) and does not take the lock. It still reads GitLab.
- `status` prints JSON: the counts per status, the last poll per project, the `needs-operator` and `handover-open` items, the imports and the number of pending replies. Its `watchdog` key holds the resumed jobs, the resume lines sent, how many of them were not confirmed, how many were model waits (`modelWaits`), and the stalled jobs (see "Stalled jobs").
- `dismiss` closes a `needs-operator` item after the operator has checked its thread. It never sends anything.
- Every event is one JSON line on stderr. Lines carry ids, statuses and reasons, never note bodies, response bodies or tokens.
- Exit codes: 0 success, 1 a GitLab or socket failure, 2 a refusal (config, state, manifest).

The CLI chat is `strict`, so `cli:local` must be a member of the agent group: `ncl members add --user cli:local --group <id>`.

## Discovery: pending and done to-dos

The source bot may mark a to-do done within seconds. So `TodoSource` reads **both** `state=pending` and `state=done`, for `action=mentioned` and `action=directly_addressed`.

- **Sweeps.** One sweep reads the four lists in a fixed order, each from page 1 to its end: pending mentioned, pending directly addressed, done mentioned, done directly addressed. Pending comes first, so a to-do that moves to done during the sweep is still found in a done list. No sort order is assumed.
- **Progress.** The sweep position (list and page) and the project's path are saved in the state. The path is read once at the start of each sweep (a project can be renamed) and saved at once, so a fresh `poll --once` spends its budget on the lists, not on that lookup again. The sweep position is saved with each page. Each poll goes on from there, up to `maxPagesPerScan` pages and the discovery budget. So every list makes progress across polls, even with a discovery budget of 1 request.
- **Coverage.** When the last list ends, the sweep is complete, and its start time is saved as `coveredUntil`. A new sweep starts no sooner than `doneIntervalSeconds` after the last one started.
- **Release.** A queued request is released when a complete sweep started at least 30 s (a clock margin) after its to-do was created. A note created earlier has an earlier to-do, so that sweep has usually found it too (offset paging can still skip one; see the next item). Within one issue or MR, requests are released in note-id order, and a lane stops at its first unreleased request. So a follow-up never runs before an earlier note that was found in a later poll.
- **Snapshot reconciliation.** Sweep coverage alone cannot guarantee order: GitLab numbers to-do pages by offset, so when a to-do on page 1 is completed, the next one moves up and a later page read skips it. So before intake releases note N, it checks the discussion snapshot it already fetched. Every earlier note on the same issue or MR (id < N) that mentions the account, is not a system note or the bot's own, is at or after the boundary, and has no state row is added to the discovery queue (origin `snapshot:<N>`), and N is held. The queued notes then pass every gate like any candidate, in note-id order, before N. The drain runs again in the same poll (at most 3 passes) when this added work.
- **Stable snapshot.** A discussion deleted between two page reads moves later discussions onto a page that was already read, so one traversal can miss a note. So intake reads the whole list twice and uses the snapshot only when the two traversals give the same ordered discussion ids. Only discussions that hold a note with id at or below the trigger's count: a new comment after the trigger, or a later reply in an older discussion, is not part of the snapshot and does not cause a mismatch. So a busy thread cannot hold a request for ever, while a missed earlier discussion still does. When they differ, it holds the lane and reads again on a later poll. The progress and the last traversal's ids are saved per request, so a hold resumes after a restart. Each traversal stays inside `snapshotPagesPerPoll` per poll and the request budget. A missing note never counts as terminal. A saved snapshot counts as complete only with that evidence: the ids of the matching traversal. A row without it (for example from a state file older than this check, or one that saved the older, unfiltered id list) is read again from page 1, and opening the state file deletes such rows.
- **Lane rotation.** The drain starts each poll with the issue or MR lane after the last one it served, from a cursor saved in `poll_state` (scan `drain-cursor`; a dry run keeps it in memory). So a lane that fails or stalls every poll cannot use the drain budget first each time and starve the others. Note order inside each lane does not change, and a failing lane keeps its requests in the queue.
- **Dry run.** When a dry run clears a snapshot (for example a saved snapshot that lacks the trigger), it keeps an empty in-memory entry over the durable row, so the stale row is not read again. A dry run remembers in memory what it settled and skips those keys, also when they are still in the durable queue. The durable queue and the in-memory queue are merged by key, so each request is reported once.
- A to-do must name the configured project, action and state. Its `target_url` must be on the configured host and name the project's issue or MR. A mismatch fails the project's poll.
- A to-do without a `#note_<id>` anchor is a mention in a description. It is logged once and ignored.
- The activation boundary bounds both lists: the to-do's `created_at` and the re-read note's `created_at` must both be at or after it.

## The source interface

```python
class EventSource(Protocol):
    name: str

    def poll(self, project_id: int, sink: Sink) -> None: ...
```

The source calls `sink.enqueue(candidates, cursor)` once per page. A source may also have `covered_until(project_id, sink)`, which returns the start of its last complete sweep (or None). If any source has it, the queue is released only up to that time. A source without it (for example a webhook source) does not hold the queue. `Candidate` is `(project_id, noteable_type, noteable_iid, note_id, event_created_at, origin)`. A source only proposes. Intake re-reads and gates every candidate, so a source decides nothing. A GitLab webhook source can be added later as a second `EventSource`, with no change to gating, staging, state or injection. The tests run a fake second source through the same pipeline.

## State and crash safety

State is one SQLite file, `<stateDir>/intake.sqlite3`, through the standard library. Why SQLite and not a jsonl journal:

- the key `(project_id, note_id)` is a primary key, so the database refuses a second row for one request;
- `import-handled` writes many rows and the boundary in one transaction: all or nothing;
- poll cursors and backoff change every poll. They are single rows updated in place, so there is nothing to compact;
- `status` reads a consistent view while the daemon runs.

It uses `journal_mode=DELETE` and `synchronous=FULL`, so a commit is on disk before the call returns. The process runs with umask 077. The database, its journal and the lock are mode 0600. `<stateDir>/intake.lock` holds an exclusive `flock` for `poll`, `import-handled` and `dismiss`; a second process exits at once.

Each request is injected at most once:

1. If a row exists for the key, the candidate is skipped before any GitLab request.
2. Just before injection, intake reads the note again. If the note was edited or deleted, or its author changed, the request is `superseded`.
3. Intake commits an `intent` row.
4. Intake stages the files (see "Staging safety"). If an I/O error stops staging, nothing was sent: it deletes the intent, and a later poll retries. Later notes of the same issue or MR wait for that retry, so note order holds. An unsafe path or an existing `.injected` marker makes the row `needs-operator`.
5. Intake sends the line. If the socket is missing or refuses the connection, nothing was sent: it deletes the intent and backs off. Any other send failure may have sent part of the line: the row becomes `needs-operator`.
6. Intake waits for the line in the session's `inbound.db` (see "Confirmation"). If it does not appear within `confirmTimeoutSeconds`, the row becomes `needs-operator`. The line is never sent again.
7. Intake writes `.injected` in the job directory and commits `injected`.

**Reconciliation.** At the start of every poll, under the lock, any `intent` row comes from a process that stopped between steps 3 and 7. If its line is in `inbound.db` (by its injection id, see "Confirmation"), it becomes `injected`. Otherwise it becomes `needs-operator` and is never sent again automatically. The operator checks the thread, then runs `dismiss`, or injects by hand.

An edit after injection never re-runs a request; each new comment is a new job.

## Confirmation

A successful `sendall()` only says the bytes left intake. The CLI socket sends no acknowledgement. The host router writes each accepted line as a `messages_in` row in the session's `inbound.db`. So intake checks there, read-only.

Each injection has a unique id: 128 random bits as 32 hex characters. Intake stores it with the `intent` row, and the last line of the sent text is `khr-injection: <id>`. A row confirms the injection only when all of these are true:

1. **The session.** It is in the session that the router picks for this line. Intake works this out as `src/router.ts` does (`routeInbound`, `deliverToAgent`, `resolveSession`). It reads `<dataDir>/v2.db` with `mode=ro`: the messaging group with the configured `channelType`, `platformId` and `instance` equal to the channel type; its `is_group`; and the wiring of `agentGroupId` to it (`session_mode` and the `threads` override). With `channelThreads`:
   - **Threading** is on when the wiring's `threads` asks for it (NULL inherits the channel's declared default for a DM or a group chat) and the adapter supports threads (`resolveThreadPolicy`). When it is off, the router drops the thread: the effective thread is NULL.
   - **Session mode** is the wiring's `session_mode`, but threading on in a group chat makes it `per-thread`, unless it is `agent-shared`.
   - `per-thread`: the session of this messaging group and the effective thread. For a `dashboard` channel with no such session, the agent group's earliest session for that thread (the router's cross-channel fallback). `shared`: the session of this messaging group with no thread. `agent-shared`: the agent group's newest session that is not a `system:` task lane.
   - Every lookup uses the filters and order of `src/db/sessions.ts` (`findSessionForAgent`, `findSessionByAgentThread`, `findSessionByAgentGroup`): only `status = 'active'` sessions of `sessionPrivilege`, one row each. So a closed session, or a session of the other privilege, never stops the fallback. The router's `gh-issue`/`gh-pr` thread collapse does not apply, because intake's threads are `khr:…`.
2. **The address.** Its `channel_type` and `platform_id` are this line's, and its `thread_id` is the effective thread (NULL when threading is off).
3. **A waking chat row.** `kind = 'chat'` and `trigger = 1`. A context-only row (`trigger = 0`) does not count.
4. **The CLI sender.** Its content has `sender = "cli"` and `senderId = "cli:local"`, as `src/channels/cli.ts` writes them.
5. **The token.** The last line of its text is exactly `khr-injection: <id>`. Quoted text, a token in the middle of a message, or an older message for the same job do not match.
6. **The time.** Its timestamp is not before the intent (less a 5 s clock margin).

Intake opens each `<dataDir>/v2-sessions/<agentGroupId>/<session>/inbound.db` with `mode=ro`, and polls until such a row appears or `confirmTimeoutSeconds` passes.

Intake never writes to either database.

## Stalled jobs

A worker turn can end before the job is finished: the provider ends a turn at its time limit, or refuses one. If nothing wakes the session after that, the job never writes `outcome.json` and the author gets no answer. So every poll (not a dry run, and not with `stallMinutes` 0) intake watches each row it injected that has a job and is not yet given up. The decision is in `Intake._watch`; the evidence comes from `scripts/watchdog.py`, which only reads.

1. **Finished or gone.** A job with `outcome.json`, or with no job directory, is left alone.
2. **Busy now.** No decision this poll while any of these holds:
   - the job's validation lock is held (`run_check.py` holds `.khr-validation/activity.lock` from before a build or a GPU lease wait until its record is written, so a long silent build is not a stall);
   - a session of the job's thread (routed as in "Confirmation") has a `processing` claim in its `outbound.db` that changed within 6 minutes (the provider's 5-minute turn ceiling plus a margin). An older claim is a leftover, not a turn;
   - the session's `.heartbeat` moved within 2 minutes;
   - something cannot be read: an unsafe job path, a locked database.
3. **Last progress** is the newest of: the job directory, its top-level entries, `.khr-validation` and its `outputs/`, the session heartbeat, claim and newest `messages_out` times, and the last resume line that may have arrived. A time more than 60 s in the future is ignored. If the job showed progress within `stallMinutes`, nothing happens.
   - **Model failure.** When the session's newest `messages_out` row is the runner's failure notice for a temporary model error, and neither the job's files nor a later resume line are newer than it, the job is waiting for the model, not stalled. A temporary error is a notice that names status 429, 500, 502, 503 or 504 (codex: `exceeded retry limit, last status: 429 Too Many Requests`), or with no status a rate limit, an overload or a dropped stream. A billing, credential or budget refusal is not temporary. Intake waits 5 minutes after the last progress, then 10, 20, 40 and 60 for each later wait, and sends a resume line that says it is a model wait (`resume_kind` `model`, counted in `model_waits`). These do not count against `maxResumes`. After `maxModelWaits` of them, a job that is still failing the same way is given up one more wait later (step 5). The agent can write `outbound.db`, so a forged notice can only make intake wait longer, within `maxModelWaits`.
4. **Resume.** While the row has had fewer than `maxResumes` stall resume lines (`resume_count` minus `model_waits`), intake sends one: `/khr-implement job=<id> resume`, a sentence that says which resume it is, and its own `khr-injection:` token line. The `khr-implement` workflow continues the job from where it stopped. Like an injection, the resume is reserved in the state (`resume_state` `intent`, `resume_count` + 1) before the line is sent, and confirmed in `inbound.db` after it.
   - The socket was missing or refused the connection: nothing was sent, so the count is given back (`not-sent`).
   - Any other send failure, or no confirmation within `confirmTimeoutSeconds`: `uncertain`. The attempt counts and is never sent again.
   - A process that stopped between the reservation and the settle leaves `intent`; the next poll settles it from `inbound.db` and never resends it.
5. **Stalled.** A job that is still idle after `maxResumes` stall resume lines, or still failing on the model one wait after its last model wait, is given up: `stalled_at` is set, once. The row keeps status `injected`. With `replyGroupDir` set, intake queues `p<project>-n<note>-stalled.json`, reason `stalled`, and khr-publisher posts the request's one failure reply (see khr-publishing). In shadow mode (no `replyGroupDir`) nothing is queued; khr-shadow reads `stalled_at` and counts the request as failed.

The watchdog covers only requests intake injected. A line injected by hand or by a replay tool has no intake row and is not watched. A failure while watching one job is logged (`watch-error`) and never stops the poll. Events: `resumed` (with `kind` `stall` or `model`), `resume-uncertain`, `resume-not-sent`, `resume-settled`, `stalled` (with `modelWaits` and `modelFailure`).

## Staging safety

The jobs directory is inside the agent's workspace, so the agent can plant a symlink where intake is about to write. Staging uses directory file descriptors:

- The walk starts at a trusted anchor, `groupDir`. Its parent (`groups/`) is host-owned and not mounted into any container, so the agent cannot replace the anchor. Intake opens the parent by path and checks its owner, then opens the anchor from it with `O_NOFOLLOW`.
- Every component below the anchor (for example `incoming/jobs/<job>`) opens with `O_DIRECTORY | O_NOFOLLOW`, relative to its parent, and must be owned by the host user. Nothing below the anchor is resolved by path, so the agent cannot swap an intermediate directory for a symlink.
- Each file is written to a new random temp name with `O_CREAT | O_EXCL | O_NOFOLLOW`, then renamed over the target, relative to the directory descriptor. A rename replaces a planted symlink; it never writes through it. The `.injected` marker is written the same way.
- A symlinked or wrongly owned directory, or a planted `.injected`, makes the request `needs-operator`. Nothing is written through it.

## Execution-time check

The staged `request.json` has a `fingerprint`: the GitLab URL, the note's API path, `body_sha256`, the author id and the bot account. The first step of `container/workflows/khr-implement/WORKFLOW.md` runs:

```bash
python3 /app/skills/khr-intake/scripts/verify_source.py --job /workspace/agent/jobs/<job>
```

It re-reads the note with GET only, through the gateway, and prints one line:

- `KHR_SOURCE_OK` (exit 0): the body hash and author are the same, and the note is still eligible;
- `KHR_SOURCE_SUPERSEDED reason=<deleted|edited|author-changed|ineligible>` (exit 3): the agent stops and replies that the request was superseded;
- `KHR_SOURCE_UNVERIFIED reason=…` (exit 2): the check could not run; the agent reports `blocked`;
- `KHR_SOURCE_REPLAY` (exit 0): a replay job, whose `request.json` has `source` or `mode` exactly `replay-dry-run`. A replay runs a past note that was selected on purpose, so there is no live note to check. The agent continues.

A live request (any other `source` or `mode`) without a fingerprint is `KHR_SOURCE_UNVERIFIED reason=bad-request-json`: it fails closed.

Eligible means: not a system note, not written by the bot account, and not written by a bot user (spine invariant `untrusted-context.md`).

## Model overrides

A valid `{model=<alias>}` block is **rejected** today, with the reason `model-override-unsupported` and this reply text in the log: "model overrides are not supported yet; the job runs on the default model only when no override is given". This is a deliberate gap: the job runs on the group's default model, and there is no per-job model yet. Invalid syntax keeps its own rejection (`invalid-model-block`, `unknown-model`). See PORT.md.

## Handover manifest

`import-handled --manifest PATH` reads a `khr-handover/1` file from the source bot's exporter.

- **Strict validation.** Intake refuses: an unknown schema; a missing or unknown field; a wrong type or state; a duplicate `(projectId, noteId)`, or a second pending reply of the same kind for one job; an invalid `replyMarkerPattern`; an account that differs from the config; and an `activationAfter` that differs from the config. Nothing is written on a refusal.
- **Boundary.** The manifest's `activationAfter` becomes the state's boundary. Set the config's `activationAfter` to the same instant first. If the state already has a different boundary, the import is refused.
- **Requests.** Every request is recorded as seen:
  - `done`, `failed`, `rejected` and `superseded` become `handover-done` and are ignored forever;
  - `queued`, `running` and `publish-pending` become `handover-open`. They are never injected automatically, and `status` lists them.
- **Conflicts.** If intake already injected the key for a different issue or MR, the import is refused. For the same issue or MR, the injected record is kept and the handover state is added to it.
- **Order.** Intake stores `source.exportedAt` and `stateSha256` of every accepted manifest, per `deploymentId`. The same snapshot again (same `exportedAt` and `stateSha256`) changes nothing. A manifest with an older `exportedAt` than the last accepted one is refused before any change, so it never rolls back newer state. The same `exportedAt` with another `stateSha256` is refused.
- A newer manifest updates handover rows, for example from `running` to `done`.
- **Request identity.** A request's `jobId` is `<dep>:p<project>:issue-note:<note>` or `<dep>:p<project>:merge-request-discussion-note:<mr iid>:<discussion>:<note>`. Its project, note type (Issue ↔ `issue-note`, MergeRequest ↔ `merge-request-discussion-note`), note id and MR iid (equal to `noteableIid`) must match the request. In every `jobId` (requests, pending replies, publications), `<dep>` must equal `source.deploymentId`. A request's `jobId` is null exactly when the state is `superseded`.
- **Reply markers.** `replyMarkerPattern` must equal the exporter's canonical pattern exactly. `REPLY_MARKER_PATTERN` in `handover.py` is byte-identical to the one in `khr-handover/scripts/validate_manifest.py` (kinds `ack`, `complete`, `failed`, `rejected`, `partial`, in that order); a test compares the two when both skills are in the tree, and imports a manifest made by the exporter (`tests/fixtures/producer-manifest.json`). Each `pendingReplies[].marker` must fully match it, and its job-id capture must equal that reply's `jobId`, which must name a request. The reply's `projectId`, `noteableType` and `noteableIid` must equal that request's. Both are stored for the publisher; `status` shows the count. Intake does not use them.
- **One reply per kind.** A job can owe several replies, for example an unsent `ack` and an unsent `failed`. Pending replies are keyed by `(projectId, jobId, kind)`, where the kind is the marker's first group. A state file with the older key `(projectId, jobId)` is rebuilt on open, and its rows are kept.
- **Pending replies are replaced, per deployment.** Each import replaces the stored pending replies of its own `source.deploymentId` with the manifest's, in the same transaction, and leaves every other deployment's replies alone. A reply that a newer manifest of the same deployment no longer has is deleted.
- **Every handover row records its deployment.** Pending replies and publications store `deployment_id`; handover requests store `handover_deployment`. A state file from before these columns is filled in on open: a row's deployment is the `<dep>` part of its job id (an import accepts only job ids whose `<dep>` equals `source.deploymentId`), and it must be a deployment that was imported. A handover request without a job id (`superseded`) gets the deployment only when exactly one deployment was ever imported. When a row's deployment cannot be determined, intake refuses to open the state file and says so; it never guesses.
- `publications` is required and may be empty. Each item is `{jobId, projectId, repository, topicBranch, targetBranch, committedSha, pushed, mergeRequestIid, status}`, with `status` one of `pushed`, `mr-open`, `unpushed` or `failed`. Intake refuses a duplicate `(jobId, projectId)`, a list not sorted by `(jobId, projectId, repository)`, a `jobId` that names no request, and an `mr-open` item without `pushed: true` and an MR iid.
  - `status` lists the source bot's Draft MRs under `sourcePublications.draftMergeRequests` and its unpushed work under `sourcePublications.unpushed`.
  - **Intake never acts on publications.** `mr-open` only means that the source bot recorded a Draft MR. The source never records a later close or merge, so each one is labelled "recorded by source; state unverified". Anything that acts on one must first check the MR's real state on GitLab. That is publisher / go-live work.

The exporter branch also ships `khr-handover/scripts/validate_manifest.py`. The two validators can be unified after both branches merge.

## Errors and limits

- Per project: an error backs off for `min(900 s, 15 s × 2^failures)`. A `Retry-After` on a 429 extends that, up to one hour. Other projects go on.
- A request budget (`maxRequestsPerProject`) caps every poll. Discovery and drain each have a share (`drainRequests`). Progress is saved, and the next poll goes on.
- **Drain floor.** Resolving one request saves progress only per discussion page. Between two saves it needs at most `snapshotPagesPerPoll + 4` requests: the issue or MR, the note, the author, then either one discussion page, or the diff pages for an inline hunk (at most `snapshotPagesPerPoll`) plus the note again before injection. So `drainRequests` must be at least that (14 by default); a smaller value is refused at load, because a request could never finish.
- After a transient error on a note, later notes on the same issue or MR wait for a later poll, to keep note order.
- Only a 404 from the exact note lookup (`GET …/notes/<id>`) makes a request `superseded` (`deleted`), and only while its issue or MR is readable: GitLab answers 404 for "no access" too, so intake reads the issue or MR again on a note 404. A 401, 403 or 404 on the issue or MR means the source is unavailable (a token swap, a project or issue that turned private). Intake logs `source-unavailable` (no note text), keeps the request queued, holds its lane and retries on later polls under the same rotation and budget rules. It never records a terminal state for it. `verify_source.py` follows the same rule and prints `KHR_SOURCE_UNVERIFIED reason=source-unavailable`. A note that is missing from the discussion listing but still exists is retried later, with a fresh snapshot.
- A discussion list longer than `snapshotPagesPerPoll` pages is read over several polls. Later notes on the same thread wait meanwhile.
- Text before the mention is capped at half of the 20,000-character reference budget. The reference context gets the rest. The full text stays in the uncapped discussion snapshot.
- In the daemon, a config or state refusal (changed boundary, wrong account, gateway identity mismatch) exits with code 2.

Known limits:

- In shadow mode the source bot can also **delete** a to-do after it marks it done. A to-do deleted between two polls (15 s; 60 s in stage A) is not seen. A webhook source would close this gap.
- Order is kept within one poll. A note found in a later poll than a newer note on the same thread is injected after it.
- Staged job files are mode 0640, so the agent container can read them.
- The diff for an inline MR hunk is read up to `snapshotPagesPerPoll` pages. A longer diff skips the hunk; the position is still given.

## Example systemd `--user` unit (host, for rollback)

Intake normally runs in `khr-ops` (`container/skills/khr-ops/SKILL.md`, which also has the move from this unit and back). This host unit is the rollback. This is documentation only. Nothing installs it.

```ini
# ~/.config/systemd/user/khr-intake.service
[Unit]
Description=khr live intake (watch-only)
After=network-online.target

[Service]
Type=simple
WorkingDirectory=%h/khr-install
# HTTPS_PROXY (the gateway proxy URL with the khr-intake gateway identity)
# comes from a mode 0600 file that only the operator can read. Never commit it.
EnvironmentFile=%h/.config/khr-intake/proxy.env
Environment=SSL_CERT_FILE=%h/khr-install/data/<gateway CA>.pem
ExecStart=/usr/bin/python3 -I container/skills/khr-intake/scripts/intake.py --config %h/.config/khr-intake/config.json poll
Restart=on-failure
RestartSec=60
UMask=0077
NoNewPrivileges=yes

[Install]
WantedBy=default.target
```

Start with `systemctl --user daemon-reload && systemctl --user enable --now khr-intake`. Logs: `journalctl --user -u khr-intake`.

## Tests

```bash
python3 -m unittest discover -s container/skills/khr-intake/tests -t container/skills/khr-intake/tests
```

They use an invented fake GitLab, a fake socket and a fake host data directory (`v2.db` plus one session `inbound.db`). No real project, host or account appears in this skill.
