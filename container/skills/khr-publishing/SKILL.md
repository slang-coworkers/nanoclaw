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

## What it checks

Before any write, in one process under an exclusive lock, using the fixed install manifest:

- **The package.** It is read once, and its SHA-256 matches the message. The same bytes are extracted into a fresh directory. Only `outcome.json`, `request.json`, `note.md` and `<repo>.bundle` are allowed, as plain, non-sparse files within count and size limits.
- **The outcome.** It is `complete`, with no incidents or problems.
- **The writing.** The note as posted has the exact form of the finish template. Its prose and the Draft MR title pass the `khr-ste-writing` allowlist and ASD-STE100 checker. This is the same check that `finish_job.py` ran. This is a local check, done before any GitLab call. If the checker is missing, the package is refused.
- **Scope and policy.** Every changed repository is in the manifest and the job's project scope. Each has the derived `khr/<job>/<repo>` topic, and its target branch follows the manifest's policy. Both projects are private, and the note's issue or MR exists.
- **The bundle.** It names exactly the topic at the outcome head. It is imported into a per-run quarantine repository that borrows the cache's objects. All checks and the push run there, and the quarantine is discarded on every exit, so a rejected bundle leaves nothing in the persistent cache.
- **History.**
  - The base is on the remote target, or is a head this publisher pushed.
  - A remote topic must be one this publisher pushed, and the head must fast-forward it.
  - The commits are exactly the outcome's. None is a merge, and each has the manifest identity.
- **MR notes.** A note on an MR goes only to an MR this publisher created.

## How it writes

Every step is journaled in `publish-log.jsonl`, with the intent written and fsynced first:

1. A publication already done (same job, target and heads) returns its recorded result, so a repacked package writes nothing.
2. **MR preflight, before the push.** Every MR from the topic branch must be this publisher's own open Draft MR for the same target. A closed or merged one is never replaced.
3. **Push** with `--force-with-lease` against the verified tip, or with "must not exist" for a new branch. The fast-forward check still applies.
4. **MR.** Reuse the Draft MR, or create it.
5. **Note.** Post `note.md` with quick-action lines (`/close`, `/ready`…) and HTML comments escaped, plus the MR links and a trailing marker. The thread is checked for the marker before any write, and a note with that marker is never posted again.

Every GitLab call and every push passes `WriteGuard` first (`scripts/write_policy.py`). It allows only the three writes above, each only as the verified plan names it, once, within a per-run budget. It refuses every `PUT`, `PATCH` and `DELETE`, and every approve, unapprove, merge or rebase endpoint. A bot never approves or merges an MR.

**The publish switch is the gateway**: the write key attached to this agent and the stage C rules in `container/spines/khr/gateway-rules.md`. Without them every write is refused. `"publishEnabled": true` in the manifest is the in-process second check; without it the result is `verified` and nothing is written. These checks stop a bad *package*. The boundary against a misbehaving agent is the gateway, which holds the only write key.
