---
name: khr-publishing
license: MIT
description: 'The khr publisher tool: independently verify a khrbotnv publish package (hash, members, outcome, manifest scope, private projects, bundle, ancestry, commit identity), then plan and, only when the operator has enabled publishing, push the topic branch without force, find or create the Draft MR, and post the job note once. Used by the /khr-publish workflow.'
provides: []
---

# khr publishing

The script is `/app/skills/khr-publishing/scripts/publish.py`, which is read-only. It is deterministic. Run it exactly as shown. Never push, call the GitLab API or write a note any other way.

## Run

```
python3 /app/skills/khr-publishing/scripts/publish.py run --package <tar> --sha256 <hex> [--execute]
```

- `<tar>` is the file khrbotnv sent, under `/workspace/inbox/<message-id>/`.
- `<hex>` is the `sha256=` value from the same message.
- Pass `--execute` only when the workflow says so. The script still writes nothing unless the operator has enabled publishing on this install.

It prints one line, `KHR_PUBLISH={...}`:

| `status` | Meaning |
|----------|---------|
| `verified` | Every check passed. `plan.json` lists the exact push, MR and note. Nothing was written: either `--execute` was not passed, or `reason` says publishing is not enabled. |
| `published` | The topic branch was pushed (fast-forward only), the Draft MR exists, and the note was posted. `mergeRequests` holds the links. |
| `refused` | A check or a write failed. `error` says which. Nothing more was written. |

A refusal is final for that package. Never retry it with edited inputs, and never work around it.

## Replies without a publish

```
python3 /app/skills/khr-publishing/scripts/publish.py reply --package <tar> --sha256 <hex> [--execute]
python3 /app/skills/khr-publishing/scripts/reply.py owed --handover /workspace/agent/khr-handover.json [--execute]
python3 /app/skills/khr-publishing/scripts/reply.py rejections --queue /workspace/agent/replies [--execute]
```

### The scheduled reply task

The group's recurring task sends `KHR_REPLIES rejections` every minute. Its script gate, `scripts/reply_gate.py`, runs first, so a quiet minute costs no model call. There is work when:

- `publishEnabled` is true in the manifest (when it is false, `reply.py` only verifies), and
- the reply queue holds a request file, or a status note must move forward (`status_note.due`, the same test that `reply.py` applies).

For the same work the gate acts again only after 10 minutes (`--repeat-after`), so a request that GitLab keeps answering with a 429 or a 5xx is not tried every minute. New work is acted on at once. The gate writes its own state file (`/workspace/agent/reply-gate.json`) and adds no data to the prompt.

What the gate does with work depends on one choice, made per install:

| Gate | What runs `reply.py` | Use when |
|---|---|---|
| `reply_gate.py` (default) | The agent's turn: the gate answers `{"wakeAgent": true}`. | The gateway holds reply writes (note `POST`, status note `PUT`) for a human approval. A turn can wait as long as `publish.py` waits for a write (900 s). |
| `reply_gate.py --send` | The gate itself, `reply.py rejections --queue /workspace/agent/replies --execute`; it answers `{"wakeAgent": false}`. | Reply writes need no approval. |

Why `--send` exists: after a woken turn, the runner holds the finished query open for 300 s before it takes the next task of the series. A reply queued in that time waits up to five minutes, and an acknowledgement whose job finishes in that time is skipped, because it never follows the answer. With `--send` there is no turn and no held query, so a reply waits at most one minute.

With `--send`, the run has 25 s (`--deadline`), inside the scheduler's 30 s budget for a script. A run that is not done by then is stopped; the next run continues, and nothing is posted twice (journal and on-thread markers). That is why `--send` is not for approval holds: a hold longer than the deadline stops the run. Each run's full `KHR_REPLY` result, or why it failed, is appended to `/workspace/agent/reply-gate-runs.jsonl` (`--runs-log`), because no agent turn keeps it in the task's run log. A one-line summary goes to the container log (`reply gate: …`).

A manifest that the gate cannot read is a script failure, and so, with `--send`, is a run that `reply.py` refuses, that gives no result or that passes its deadline. A failed send forgets what it ran for, so the scheduler sets the retry: it backs off (2, 4, 8 … 60 minutes) and, after eight failed runs in a row, pauses the series and says so in the run log.

Create the task once, with the host `ncl` (the group id from `ncl groups list`):

```
ncl tasks create --group <khr-publisher group id> --name khr-replies \
  --recurrence '* * * * *' --prompt 'KHR_REPLIES rejections' \
  --script 'exec python3 /app/skills/khr-publishing/scripts/reply_gate.py'
```

For `--send`, end the script with ` --send`. To change the gate of an existing task, use `ncl tasks update` with the new `--script`.

`ncl tasks pause` stops it (for a rollback) and `ncl tasks resume` starts it again. `ncl tasks get` shows `gated_runs` (quiet minutes) and `woke_runs`. With `--send`, every successful run is a `gated_run`, also one that sent replies, and `woke_runs` stays 0.

- `publish.py reply` takes a reply package (`package_job.py --reply`): an outcome of `rejected`, `blocked`, `no-change` or `complete-with-incidents`, its note target and `note.md`, and no bundles. It checks the note as for a publish (finish template, ASD-STE100, private in-scope target), then posts it once with the source bot's marker for the outcome (`<!-- khrbot:<kind>:<source key> -->`, below) and marks the request's to-do done. It prints `KHR_PUBLISH={...}` with `status` `verified`, `replied` or `refused`.
- `reply.py owed` posts the replies the source bot still owed at cutover: the `pendingReplies` of the validated `khr-handover/1` manifest, for this account only. Each is a fixed ASD-STE100 template chosen by the reply kind. Each reply ends with the source's own marker, so a reply the source did post is never posted again. A reply to an MR discussion goes into that discussion. An owed `ack` is a status edit that the source did not deliver: the publisher takes over that status note (the request's `replyNoteId`) and edits it to the request's state (`done` → `complete`, `failed`, `rejected`; a job still open at cutover stopped, so `failed`). An `ack` for an open request also gets a reply that says the job stopped, with the source's terminal `failed` marker for that job.
- `reply.py rejections` empties intake's reply queue: each `khr-reply-request/1` file that intake queued, then moves the file to `done/` or `refused/`. A file whose post hit a 429, a 5xx or an unreachable GitLab stays queued (`pending`) for the next run.
  - A rejection the author can fix gets a fixed reply. Its marker is `<!-- khr-reply:rejected:p<project>:n<note> -->`.
  - A request intake started (reason `accepted`) gets the **acknowledgement**, in the manifest's `ackStyle`:

    | `ackStyle` | Acknowledgement |
    |---|---|
    | `note` (default) | The source bot's **status note**, in the requester's thread (an MR request: in its discussion), edited as the job moves on (below). |
    | `emoji` | One "eyes" award on the request's own note (`POST …/notes/<note>/award_emoji`, `name` `eyes`). The award list is read first: an "eyes" this account already gave, or a `409`, counts as done. No status note. |
    | `note+emoji` | Both: the status note, then the award. |

    Any other value refuses the run. Either form marks the request's to-do done. An acknowledgement is never an answer: the job's own reply follows. One whose request already has its final reply (a publish or a reply package, journaled as `final` in `publish-log.jsonl`) is `skipped`. Latency is the interval of the scheduled `KHR_REPLIES rejections` task (one minute) with `--send`; without it, a reply can also wait out the runner's 300 s hold after a woken turn.
  - A request whose job the worker started (reason `running`, queued by intake when `prepare_job.py` wrote `targets.json`) moves its status note to `running`.
  - A request whose job intake gave up on (reason `stalled`: no progress after its resume lines, see khr-intake "Stalled jobs") gets the job's one **failure reply**: the source bot's header (`khrbot job `<short id>` failed before completion:`), a fixed ASD-STE100 sentence that says the job stopped and how to try again, and the source's terminal marker `<!-- khrbot:failed:<source key> -->`. It is posted like a job reply (in the MR discussion for an MR request) and journaled as `final`, so the status note moves to `failed`. If the request already has its final reply, or a reply with that marker is on the thread, nothing more is posted; for a late finish of the same job, a publish is refused and a reply package posts nothing, because the request is already answered.
- **The status note** (`scripts/status_note.py`) is the source bot's acknowledgement, byte for byte, so its users see no change at cutover:

  ```
  khrbot accepted this request as `<short id>`.

  Job status: <state>

  <!-- khrbot:ack:<source key> -->
  ```

  - The source key is `<deployment>:p<project>:issue-note:<note>` or `<deployment>:p<project>:merge-request-discussion-note:<mr iid>:<discussion>:<note>`. `<deployment>` is the manifest's `deploymentId` (default `khrbot-production`, the source bot's own). The short id is `p<project>-i<iid>-note-<note>` or `p<project>-i<iid>-mr-note-<note>`.
  - The state is one of the source's words: `queued`, `running`, then `complete`, `failed` or `rejected` once the job's final reply is posted (`complete-with-incidents` and `no-change` show `complete`, `blocked` shows `failed`). It never moves back.
  - It is posted once per source key. Before a post, the thread is read for a note by this account that ends with the key's ack marker; one that exists, also the source bot's own, is adopted. So a request never gets a second acknowledgement.
  - An edit (`PUT …/notes/<id>`) changes only the `Job status:` line. It is made only on a note that this account wrote, that ends with this request's ack marker and that has the exact form above, all read back just before. After `owed` or `rejections`, every status note whose request moved on is edited, once. A refused edit is journaled and not tried again for that state; a 429, a 5xx or an unreachable GitLab leaves it for the next run.
  - The STE checker accepts the template for every state.
- Every reply to an MR request goes into the request's discussion (named by the package or the handover job id, else found by the trigger note; no unique match refuses).
- Every reply goes only to a private in-scope target where the request's note exists, is journaled, is posted at most once, and passes the same `WriteGuard`. `reply.py` prints `KHR_REPLY={...}`.

## What it checks

Before any write, in one process under an exclusive lock, using the fixed install manifest:

- **The package.** It is read once, and its SHA-256 matches the message. The same bytes are extracted into a fresh directory. Only `outcome.json`, `request.json`, `note.md` and `<repo>.bundle` are allowed, as plain, non-sparse files within count and size limits.
- **The outcome.** It is `complete`, with no incidents or problems.
- **The writing.** The note as posted has the exact form of the finish template. Its prose and the Draft MR title pass the `khr-ste-writing` allowlist and ASD-STE100 checker. This is the same check that `finish_job.py` ran. This is a local check, done before any GitLab call. If the checker is missing, the package is refused.
- **Scope and policy.** Every changed repository is in the manifest and the job's project scope. Each has the request's derived branch, `codex/khrbot-<deployment>-<short id>-<digest>` (the source bot's scheme, the same in every repository; `deploymentId` in the manifest, default `khrbot-production`), and its target branch follows the manifest's policy. A new MR is titled `Draft: khrbot: <source title>`. Both projects are private, and the note's issue or MR and the trigger note exist.
- **The bundle.** It names exactly the topic at the outcome head. It is imported into a per-run quarantine repository that borrows the cache's objects. All checks and the push run there, and the quarantine is discarded on every exit, so a rejected bundle leaves nothing in the persistent cache.
- **History.**
  - The base is on the remote target, or is a head this publisher pushed.
  - A remote topic must be one this publisher pushed, and the head must fast-forward it.
  - The commits are exactly the outcome's. None is a merge, and each has the manifest identity.
- **Continued MRs (follow-ups).** A repository whose outcome continues an existing MR pushes to that MR's source branch instead of a new one. The MR must be in the change set: the MR the request was made on when the bot account owns it, or an MR in the publisher's records for the request's change set (`mr` journal entries, plus the `publications` of the validated `khr-handover.json` in the publish root, whose account and deployment must match). The change set is the source bot's: the issue and every MR of it. A recorded MR joins the thread that made it and its own MR thread, so a request on any MR of the set continues the others. GitLab is then read again: the MR is open, authored by the bot account, in the same project (no fork), has no auto-merge, and its source branch is not protected (wildcards too), not its target, not the default branch and not `main`, `master` or `HEAD`. The base is the branch's current remote head, which must equal the MR head, and the push is a leased fast-forward of it. Draft state, title and description are never changed. Two repositories cannot continue the same MR.
- **MRs the bot does not own.** A request on a person's MR starts a new change set (an `mr-note` branch, a new Draft MR from the target branch tip) and the reply goes into the request's MR discussion. The person's branch is never pushed.

## How it writes

Every step is journaled in `publish-log.jsonl`, with the intent written and fsynced first:

1. A publication already done (same job, target and heads) returns its recorded result, so a repacked package writes nothing.
2. **MR preflight, before the push.** Every MR from a new topic branch must be this publisher's own open Draft MR for the same target. A closed or merged one is never replaced. A continued MR is read again just before the push and must still pass every check above, at the verified head.
3. **Push** with `--force-with-lease` against the verified tip, or with "must not exist" for a new branch. The fast-forward check still applies.
4. **MR.** Reuse the Draft MR, or create it. A continued MR is reused as it is.
5. **Note.** Post `note.md` with quick-action lines (`/close`, `/ready`…) and HTML comments escaped, plus the MR links and the source bot's trailing marker. On an MR request with a trigger note id, the note goes into the discussion that holds that note, as the source bot's replies do (no such discussion, or more than one, refuses). The thread is checked for a terminal marker before any write (below).

**The final reply is the source bot's.** Its first line is ``khrbot job `<short id>` completed.`` or ``khrbot job `<short id>` failed before completion:``, and it ends with `<!-- khrbot:<kind>:<source key> -->`. The kind follows the outcome (`khrjob.REPLY_KIND`): `complete` for a publication or `no-change`; `failed` for `blocked` or `complete-with-incidents` (nothing is published); `rejected` for `rejected`. `finish_job.py` renders the first line, `note_findings` checks it, and the publisher checks it again against the request and the outcome before it appends the marker, so the three agree. There is one terminal reply per request, from either bot: a note by this account that ends with a `complete`, `failed` or `rejected` marker for the same source key (the source bot posted as the same account) is the answer. A publication then writes nothing and is refused; a reply is not posted, and the status note shows that answer's kind. Only a marker this publisher journaled the intent for counts as its own retry.
6. **To-do.** When the note target names its trigger note, mark that request's own pending to-do done: one to-do, found by its note, by id. Never "mark all". A to-do that is not found, or found more than once, is left alone; a failure here is reported and never undoes the publication.

Every GitLab call and every push passes `WriteGuard` first (`scripts/write_policy.py`). It allows only the writes above (and, for an acknowledgement, the "eyes" award on the request's own note and the edit of a status note that was read back first), each only as the verified plan names it, once, within a per-run budget. It refuses every other `PUT`, every `PATCH` and `DELETE`, any other write kind, and every approve, unapprove, merge or rebase endpoint. A bot never approves or merges an MR.

**The publish switch is the gateway**: the write key attached to this agent and the stage C rules in `container/spines/khr/gateway-rules.md`. Without them every write is refused. `"publishEnabled": true` in the manifest is the in-process second check; without it the result is `verified` and nothing is written. These checks stop a bad *package*. The boundary against a misbehaving agent is the gateway, which holds the only write key.
