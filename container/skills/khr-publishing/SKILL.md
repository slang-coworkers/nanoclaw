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

Before any write, and in the same process:

- **The package.** Its SHA-256 matches the message. It holds only `outcome.json`, `request.json`, `note.md` and `<repo>.bundle`, as regular files within size limits.
- **The outcome.** It is `complete` with no incidents or problems.
- **Scope and visibility.** Every changed repository is in the manifest and in the job's project scope, with the derived `khr/<job>/<repo>` topic branch. The project and the note's project are private.
- **The bundle.** It names exactly the topic branch at the outcome's head. The base is on the remote target or topic branch. The head descends from the base, and from the remote topic tip when there is one, so the push is a fast-forward.
- **The commits.** They are exactly the outcome's commits. None is a merge. Each has the manifest's author and committer identity.
- **MR notes.** A note on an MR goes only to an MR this publisher created.

Each write is logged in `publish-log.jsonl`, so a rerun of the same package repeats none of them.
