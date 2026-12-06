---
name: khr-handover
license: MIT
description: 'Host-side operator tool, not for agents. At cutover from the source GitLab bot, read a backup of its SQLite state and write the handover manifest (khr-handover/1) that the new intake reads, so it never answers a request twice and knows which work is still open.'
provides: []
---

# khr handover: history import

**Host-side operator tool.** An agent never runs it. It reads a local file and writes a local file. It never contacts GitLab or any other host.

**When to run it.** At cutover, after these steps on the source bot:

1. Drain the worker and stop the service.
2. Take a state backup with the bot's own `backup-state` command.
3. Copy that backup to the host that runs this install.

Run `inspect` first. Read its problems and warnings. Then run `export`.

## Run

```
python3 container/skills/khr-handover/scripts/handover.py inspect --state <backup>
python3 container/skills/khr-handover/scripts/handover.py export --state <backup> \
    --out <manifest.json> --account-username <bot account> \
    [--deployment-id <id>] [--account-id <n>] [--activation-after <time>]
python3 container/skills/khr-handover/scripts/validate_manifest.py <manifest.json>
```

Each command prints one line, `KHR_HANDOVER={...}`. The exit code is 0 on success and 2 on a refusal or on problems found.

- `inspect` is read-only. It prints:
  - the source schema and the backup's SHA-256;
  - the job counts by source state and by manifest state;
  - the inbox counts by disposition;
  - open work: non-terminal jobs, pending replies, and topic branches and MRs;
  - the activation boundary;
  - the problems and warnings.

  It prints ids, states, branch names, MR iids and markers only. It never prints note bodies, request text, error text, URLs or tokens.
- `export` writes the manifest. It refuses on any problem that `inspect` reports.

The state holds the account id, the deployment id and the activation boundary. It does not hold the account username, so `--account-username` is always required. Use the other flags only when the state lacks the value. A flag that differs from the state is refused. A flag never overrides the state.

## What it reads

The tool copies the backup once into a private temporary directory and hashes it (SHA-256) during the copy. It then parses that copy. The copy is opened with `mode=ro&immutable=1`. `PRAGMA integrity_check` must return `ok`.

The schema must be exactly the one the current source code creates:

| Table | What the tool uses |
|---|---|
| `metadata` | `inbox_deployment_id`, `inbox_account_id`, `inbox_activation_after`. No other key is allowed. |
| `jobs` | one row per request: job id (`source_key`), source kind, project id, issue or MR iid, discussion id, state |
| `job_status` | the acceptance note that the source edits through each milestone: marker, note id, desired `revision` and delivered `sent_revision` |
| `notifications` | the outbox of replies: kind (`complete`, `failed`, `rejected`, `partial`), marker, `pending` or `sent` |
| `publications` | the repository, topic branch, target branch, commit, push and Draft MR for each (job, target project) |
| `inbox_notifications` | the to-do capture. `superseded` items become requests. A `captured` or `unresolved` item without a job stops the export. `queued` links to a job. `unauthorized`, `historical`, `not-command`, `unsupported` and `description-or-unanchored` are resolved and hold no work. |
| `project_poll_state` | its presence only |

The tool reads no other table or column. The source has no schema-version marker. So the tool names the schema by a fingerprint of its tables and columns, `khrbot-state/<12 hex>`.

## State mapping

| Source | Manifest `state` |
|---|---|
| job `complete` | `done` |
| job `failed` | `failed` |
| job `rejected` | `rejected` |
| job `queued` | `queued` |
| job `claimed`, `preparing`, `running` | `running` |
| job `publishing` | `publish-pending` |
| inbox disposition `superseded` (no job) | `superseded` |

Any other job state is an error. The source treats `complete`, `failed` and `rejected` as terminal. On restart, the source fails a job in `claimed`, `preparing` or `running`, and it resumes a job in `publishing`.

## Request fields

- `jobId` is the source job id. It has one of two forms:
  - `<deployment>:p<project>:issue-note:<note>` for an issue note;
  - `<deployment>:p<project>:merge-request-discussion-note:<mr iid>:<discussion>:<note>` for an MR discussion note.

  The tool parses `noteId` from it. The validator also parses it and checks the deployment, project, note type, note id and MR iid against the request. `jobId` is null exactly when the state is `superseded`. The tool checks that the project, iid and discussion agree with the row. A `superseded` request has a null `jobId`. Its note id comes from the exact `#note_<id>` anchor of the to-do target.
- `replyNoteId` is the acceptance and status note id from `job_status`. The source does not record the note id of a final reply.
- `topicBranch` and `mergeRequestIid` come from the job's publication in the request's own project (the trigger project). They are null when the job has no publication there. The top-level `publications` list holds every publication.

## Publications

`publications` has one item per source publication row, for every project. It is sorted by (jobId, projectId, repository). A job may use a different topic branch in each repository: a continuation job keeps the existing branch of an earlier change. So the tool does not require one branch per job.

Each item holds `jobId`, `projectId`, `repository`, `topicBranch`, `targetBranch`, `committedSha`, `pushed` (true when `pushed_at` is set) and `mergeRequestIid`. Its `status` comes from the source columns, in this order:

| Source columns | `status` |
|---|---|
| `terminal_failure` = 1 | `failed` |
| `mr_iid` is set | `mr-open` |
| `pushed_at` is set | `pushed` |
| otherwise | `unpushed` |

There is at most one item per (jobId, projectId). `mr-open` also needs `pushed` to be true. `mr-open` means the source recorded a Draft MR. The source does not record a later close or merge, so the intake must check the MR on GitLab before it acts on it.

## Pending replies and the marker

A reply is pending when:

- its `notifications` row is `pending` (not yet sent, or retrying after a failure); or
- its `job_status` row has `revision` different from `sent_revision` (a status edit not yet delivered).

The source ends every reply and status note with this marker:

```
<!-- khrbot:<kind>:<job id> -->
```

`<kind>` is `ack` for the status note. For a final reply, it is `complete`, `failed` or `rejected`. The source queues a `partial` reply after a retryable publication failure. That row stays after a later success, so one job can have both a `partial` and a `complete` (or `failed`) reply. Before it posts, the source searches the thread for the marker, so a marker found on GitLab means "already posted". `replyMarkerPattern` matches this format. Group 1 is the kind and group 2 is exactly the job id. The validator compares group 2 with `jobId`. The pattern is one shared constant, `REPLY_MARKER_PATTERN` in `validate_manifest.py`. The exporter writes it, and the validator requires it exactly, also when there are no pending replies. The pattern uses no named groups, so it works in Python and in JavaScript. The tool refuses a row whose marker differs from the format.

## What it refuses

- a missing, empty or corrupt file, or an `integrity_check` result other than `ok`;
- a missing or unknown table, column or metadata key;
- an unknown job state, source kind, reply kind, reply state or inbox disposition;
- a job id that does not parse, or that disagrees with its row;
- a job from another deployment id, or an inbox row from another account;
- an orphan status, reply or publication row;
- two jobs for one note, or a superseded item on a note that has a job;
- a publication with an empty repository or branch name, a bad MR iid or a bad commit id;
- a second publication for the same job and project (the source allows one);
- a publication with an MR but no push, unless it is a terminal failure;
- a `queued`, `captured` or `unresolved` inbox item linked to a job for another project, target type, target iid or note;
- any `captured` or `unresolved` inbox item without a job. Let the source drain or resolve these items, then take a new backup;
- a `--out` path inside this repository or any git checkout, an existing `--out` path, and a flag that differs from the state.

## Output

`export` writes the manifest to a temporary file in the target directory with mode 0600. It fsyncs the file, then links it into place. A link never replaces an existing file. The manifest is confidential: keep it outside the repository.

The `requests` list is sorted by (projectId, noteId). The `pendingReplies` list is sorted by (projectId, jobId, marker). So the same backup always gives the same bytes, apart from `exportedAt`. Before it writes, `export` runs `validate_manifest.validate` on the manifest.

## Tests

```
python3 -m unittest discover -s container/skills/khr-handover/tests -t container/skills/khr-handover/tests
```

The tests build synthetic source databases from their own schema description. They use invented ids and hosts only.
