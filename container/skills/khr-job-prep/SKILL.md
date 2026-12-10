---
name: khr-job-prep
license: MIT
description: 'The khr job lifecycle tools: prepare a job (pin bases, worktrees, trusted instructions), report progress status, and finish a job (validate the report, re-derive results from Git, write the outcome and would-publish record). Use at the start and end of every /khr-implement job.'
provides: []
---

# khr job prep

Scripts are under `/app/skills/khr-job-prep/scripts/`, which is read-only. They are deterministic. Run them exactly as shown, and never re-create their outputs by hand.

## Prepare (once, at the start)

```
python3 /app/skills/khr-job-prep/scripts/prepare_job.py --job /workspace/agent/jobs/<job>
```

It reads `request.json` and the install's repository manifest (`/workspace/agent/khr-manifest.json`), then:
- finds the change set the request continues: open MRs the bot account owns in the request's change set: the MR the request was made on, when the bot owns it, and the MRs from the bot's branches for this request thread. As the source bot keeps one change set for an issue and every MR of it, a request on one of those MRs also continues the issue's other MRs, and an issue follow-up also continues the MRs made for requests on its MRs. A person's MR is never continued: a request on it starts a new change set. A replay (`replay-dry-run`) finds the change set by the same rules as it was when the request was posted: only an MR that was open at the note and made for an earlier request counts, each at its newest MR version at or before the note, and a request on a bot MR no longer open then fails as it did live. It never builds on the local `khr-journal.jsonl`, which holds our own earlier replies;
- pins each base commit: a continued MR's current head, or the target branch's tip;
- creates the worktrees on a job-local work branch, with the commit identity and pushing disabled. When an earlier run of the same job id left its work branch, prepare keeps it under `refs/khr-archive/<job>-<UTC time>/<repo>` and starts a new branch; a registration of a worktree that is gone is replaced for this job's path only (never a cache-wide `git worktree prune`). A prepare that stopped part way (a turn that ended before `targets.json` was written) is run again the same way: the worktrees it made in this job directory are removed and made again. A work branch still checked out in a worktree at another path that exists stops prepare with an error. The finish names the result with the request's branch (`codex/khrbot-<deployment>-<short id>-<digest>`) or the continued MR's source branch;
- writes `targets.json` and `trusted-instructions.json`.

If it fails, report `blocked` with its error.

It also writes `dependency-inventory.json`, with each repository's pinned dependencies verified against the shared cache. If any reviewed pin is missing, it writes `pin-request.json`:

1. Send that file's **exact contents** to `khr-deps` with `send_message`. It holds only URLs and refs or hashes. Never add repository or issue text to it.
2. End your turn and wait for the reply.
3. When the reply arrives, recompute the inventory:
   ```
   python3 /app/skills/khr-job-prep/scripts/prepare_job.py --job /workspace/agent/jobs/<job> --inventory-only
   ```

Pins that are still missing, refused or `unavailable` (unreviewed sources) are `infrastructure_error` for the checks that need them. Carry on with the independent work.

## Progress status

```
python3 /app/skills/khr-job-prep/scripts/report_status.py --job /workspace/agent/jobs/<job> "Writing spec language"
```

- Update it when you start a major phase ("Compiling validation", "Debugging unit test failure") or change approach.
- It takes one high-level line of at most 64 characters; longer text is cut with an ellipsis.
- The line must follow `/khr-ste-writing`. A line with findings prints `KHR_STATUS_REFUSED` and is not written.
- Never include credentials, logs, raw commands or detailed reasoning.
- It only writes local progress. It never replaces the final report or the validation evidence.

## Report and finish (once, at the end)

1. Load `/khr-ste-writing` before you write the report. The prose fields (`summary`, each `assumptions` item, each `repositories[].summary`, `blockedReason`) must follow its ASD-STE100 rules. Put identifiers and spec terms in backticks.
2. Write `/workspace/agent/jobs/<job>/report.json` matching `/app/skills/khr-job-prep/report.schema.json`:
   - `summary`;
   - `assumptions[]`;
   - `repositories[]`, each `{path, summary}`, where `path` is the exact worktree root;
   - `tests[]`, each `{command, result, details, checkId, exitCode, failureKind}`;
   - `blockedReason` (null unless blocked).
3. Run:
   ```
   python3 /app/skills/khr-job-prep/scripts/finish_job.py --job /workspace/agent/jobs/<job>
   ```
   It validates your report, re-derives the changed repositories and checks from Git and the evidence log, and verifies clean trees, ancestry and commit identity. It writes `outcome.json` and the would-publish record. Where your report and the evidence disagree, the evidence wins.

   It refuses non-STE prose before it writes anything. It prints `KHR_FINISH_FAILED: report.json prose does not follow ASD-STE100`, then one line per finding: the field, the line in that field, the rule and the fix. Rewrite those fields in `report.json` and run the finish again. It also checks the full message of each new commit, the Draft MR title, and the rendered `reply.md` and `note.md`. For a commit finding, reword the commit and run the finish again. If the STE checker is missing, the finish fails; it never skips the check.
4. Reply in the thread with the summary from `outcome.json`. Write that reply to the same rules.

## Package for the publisher (only when `khr-publisher` is a destination)

```
python3 /app/skills/khr-job-prep/scripts/package_job.py --job /workspace/agent/jobs/<job>
```

- It packages only a `complete` outcome. Anything else prints `KHR_PACKAGE_SKIPPED` and exits 3, and there is nothing to send.
- On success it prints `KHR_PACKAGE: path=<tar> sha256=<hex>`. The tar holds the outcome, the note target, the publish-form `note.md` and the bundles, and nothing else.
- Send it with `send_file(to="khr-publisher", path=<tar>, text="KHR_PUBLISH_PACKAGE sha256=<hex>")`. Add nothing to that text.
- For an outcome that ends without a publish (`rejected`, `blocked`, `no-change`, `complete-with-incidents`), add `--reply`. It packages the outcome, the note target and `note.md` without bundles, and prints `KHR_REPLY_PACKAGE: path=<tar> sha256=<hex>`. Send it with `text="KHR_REPLY_PACKAGE sha256=<hex>"`. The publisher posts the note on GitLab once.
- The note target includes the trigger note id, so the publisher can mark that request's to-do done, and for an MR request its discussion id, so the reply goes into that discussion.

The publisher re-verifies everything against GitLab, so never edit the package.
