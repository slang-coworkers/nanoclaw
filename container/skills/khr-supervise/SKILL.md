---
name: khr-supervise
license: MIT
description: 'Nightly stage A supervision for the khr install. A host-side collector (scripts/nightly.py, run by a systemd user timer) reads khr-intake status, runs the khr-shadow comparison, scans the khrbotnv jobs and the intake unit, computes the CUTOVER.md stage A bars N1 to N7, and writes a private report of ids, counts, statuses and fixed reason codes. The orchestrator agent reads that report on a nightly scheduled task and posts one short status message in its chat. Read only: nothing here writes to GitLab.'
provides: []
---

# khr-supervise

Two parts:

| Part | Runs where | What it does |
|---|---|---|
| `scripts/nightly.py` | the install host, from a systemd user timer | Collects, computes and writes the report. An operator tool, never run by an agent. |
| This skill's instructions | the `orchestrator` agent, from a nightly scheduled task | Reads the report and posts one status message. |

## For the orchestrator agent: the nightly status message

When the nightly task asks you to run `/khr-supervise`:

1. Read `/workspace/agent/khr-supervise/latest.json`. Read nothing else for this task.
2. If the file is missing, or its `generatedAt` is more than 26 hours ago, post only: "khr nightly report is missing" (or "is N hours old"). Stop.
3. Otherwise post **one** message, in this order, in plain short sentences:
   - **Headline:** `Stage A day <N1.days> of 14. Compared <N2.compared> of 30 (live <N2.live>, replay <N2.replay>; 10 live needed). Match rate <N4.matchRate>. Undecided <N5.undecidedShare>. GitLab writes: <N7.nonGetWrites, or "unknown">.` (`N7.uploadPackPosts` are read-only fetches; do not call them writes.) Write a missing number as "none yet".
   - **New since last night:** each item of `changes` as "project P note N: was → now". Count only, if there are more than 10. Also new jobs from `jobs.jobs` where `new` is true: "job J (live|replay): status".
   - **Needs attention:** each line of `attention`, as written.
   - If `allGreen` is true, end with "No action needed."
4. Copy only ids, numbers, statuses and the fixed reason codes from the report. Do not add guesses or explanations of causes.

You never touch GitLab, the jobs or any file outside the report, and you start nothing. The report holds no Khronos text by design. If any field looks like prose from a document, do not repeat it.

## For the operator: the collector

```bash
python3 -I container/skills/khr-supervise/scripts/nightly.py --config <nightly.json>
```

Config (JSON, outside the checkout, mode 0600; unknown keys are refused):

```json
{
  "installRoot": "/home/op/khr-install",
  "intakeConfig": "/home/op/khr/intake/shadow.json",
  "shadowConfig": "/home/op/khr/shadow/shadow.json",
  "jobsDir": "/home/op/khr-install/groups/khrbotnv/jobs",
  "reportDir": "/home/op/khr/supervise",
  "publishDir": "/home/op/khr-install/groups/<orchestrator folder>/khr-supervise",
  "intakeUnit": "khr-intake-shadow",
  "shadowJudge": false,
  "stuckHours": 6,
  "retainDays": 30,
  "timeoutSeconds": 1800
}
```

| Key | Meaning |
|---|---|
| `installRoot` | the install checkout; the intake and shadow scripts are read from it |
| `intakeConfig`, `shadowConfig` | the configs the intake service and khr-shadow use |
| `jobsDir` | khrbotnv's jobs directory (read only; symlinks are skipped) |
| `reportDir` | the private report directory (mode 0700, files 0600). Must be outside the checkout. Holds `latest.json`, `latest.md` and `report-YYYY-MM-DD.*` |
| `publishDir` | optional: where the latest pair is copied for the orchestrator (directory 0755, files 0644, because the agent container may run as another uid; the copy holds ids and counts only). The orchestrator's group folder is its `/workspace/agent`, so no extra mount is needed |
| `shadowJudge` | `true` runs the Codex judge for undecided pairs (needs the judge env and the `codex` binary); default `false` passes `--no-judge` |
| `stuckHours` | a job with no outcome and no file change for this long is `stuck` |
| `gatewayAuditCommand`, `gitlabHost` | optional, for N7: a command that prints the gateway's request log as JSON lines with `host`, `method`, `path`. Without it N7 is `unknown`, never guessed |

What the report holds:

- **intake:** request counts, the last poll per project (time, failures, error yes or no), needs-operator items (ids only), pending replies;
- **shadow:** the `khr-shadow run` result and, per pair, project id, note id, status, our job id, and for a mismatch the names of the differing dimensions;
- **jobs:** per job id: live or replay (`request.json` mode `replay-dry-run`), status (`complete`, `complete-with-incidents`, `no-change`, `blocked`, `rejected`, `blocked-no-outcome`, `running`, `stuck`), and a fixed reason code for a blocked job (`prepare-no-base-commit`, `prepare-mr-not-owned`, `prepare-failed`, `finish-failed`, `source-superseded`, `source-unverified`, `model-override-unsupported`, `other`);
- **service:** the intake unit's state and restart count;
- **bars:** N1 to N7 of CUTOVER.md. N2 counts compared pairs (match, mismatch, the two judged statuses, undecided) and splits live from replay; it is met at 30 compared with at least 10 live (the owner's N2 ruling in CUTOVER.md). A pair whose job dir or `request.json` is missing counts as `unknownMode`, never as live. Each `eric-only` pair is also an attention item ("missed by intake"). Mismatches carry only the dimension the comparison decided on (`decidedBy`). N7 counts non-GET requests to the GitLab host and shows read-only `POST …/git-upload-pack` fetches apart (PORT.md go-live list); only the other non-GET requests fail it. N3 shows the mismatches in the last 10 compared: whether a mismatch is explained needs the owner's ruling, which the report cannot see. N6 is the `eric-only` count, so set khr-shadow's `discoverSince` to the stage A start date for it to mean "missed by intake";
- **changes** since the previous report, and an **attention** list.

It never holds note text, diffs, file names, URLs or the text of a job report. Subprocess stderr is dropped. Exit code 0 when the report was written (also with partial data; each section has `state` ok, error or unknown), 2 on a refused config or an unwritable report.

### Operator setup (host only, once)

1. **Config:** write `nightly.json` as above, mode 0600.
2. **Timer** (`~/.config/systemd/user/khr-supervise.service` and `.timer`):

   ```ini
   # khr-supervise.service
   [Unit]
   Description=khr stage A nightly report (read only)

   [Service]
   Type=oneshot
   WorkingDirectory=%h/khr-install
   # The intake env file: the GitLab GET proxy and CA for khr-shadow's reads.
   EnvironmentFile=%h/khr/intake/intake.env
   ExecStart=/usr/bin/python3 -I container/skills/khr-supervise/scripts/nightly.py --config %h/khr/supervise/nightly.json
   UMask=0077
   NoNewPrivileges=yes
   ```

   ```ini
   # khr-supervise.timer
   [Unit]
   Description=khr stage A nightly report

   [Timer]
   OnCalendar=*-*-* 01:00:00 UTC
   Persistent=true

   [Install]
   WantedBy=timers.target
   ```

   ```bash
   systemctl --user daemon-reload
   systemctl --user start khr-supervise.service    # one run now; check the report
   systemctl --user enable --now khr-supervise.timer
   ```

3. **Report for the orchestrator:** set `publishDir` to `groups/<orchestrator folder>/khr-supervise` in the install. That folder is already the orchestrator's `/workspace/agent`. Do not add a host mount for this: the mount allowlist (`~/.config/nanoclaw/mount-allowlist.json`) is shared by every install of this user on the host.
4. **Skill:** the `khr-fetcher` type lists `khr-supervise`, so the orchestrator has it after its next spawn.
5. **Nightly task** (host `ncl`; the cron is read in the install timezone, so 01:30 there must be after the timer's 01:00 UTC):

   ```bash
   ncl tasks create --group <orchestrator group id> --name khr-nightly \
     --recurrence "30 1 * * *" \
     --prompt "Run /khr-supervise: read the nightly khr report and post the status message."
   ```

## Not covered

- Owner rulings on mismatches (accepted difference or defect) are kept outside this report. N3 shows only the raw mismatch count.
- N7 needs a gateway log source (`gatewayAuditCommand`); without one it stays `unknown`.
