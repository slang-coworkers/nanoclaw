---
name: khr-supervise
license: MIT
description: 'Supervision report for the khr install. scripts/nightly.py runs every hour inside the khr-ops container (khr-ops/SKILL.md): in shadow mode it reads khr-intake status, runs the khr-shadow comparison, scans the jobs and the intake service, computes the CUTOVER.md stage A bars N1 to N7; in production mode it is a health report without khr-shadow. It writes a private report of ids, counts, statuses and fixed reason codes. The orchestrator agent reads the copy in its own folder on a nightly scheduled task and posts one short status message in its chat. Read only: nothing here writes to GitLab.'
provides: []
---

# khr-supervise

Two parts:

| Part | Runs where | What it does |
|---|---|---|
| `scripts/nightly.py` | the `khr-ops` container, every hour (`container/skills/khr-ops`) | Collects, computes and writes the report. An operator tool, never run by an agent. |
| This skill's instructions | the `orchestrator` agent, from a nightly scheduled task | Reads the report and posts one status message. |

## For the orchestrator agent: the nightly status message

When the nightly task asks you to run `/khr-supervise`:

1. Read `/workspace/agent/khr-supervise/latest.json`. Read nothing else for this task.
2. If the file is missing, or its `generatedAt` is more than **2 hours** ago, post only: "khr report is missing" (or "khr report is N hours old: check the khr-ops service"). Stop. The report is rewritten every hour, so an older one means khr-ops is not running.
3. Otherwise post **one** message, in this order, in plain short sentences. The headline depends on `mode`:
   - `mode` `shadow` (or no `mode`): `Stage A day <bars.N1.days> of 14. Compared <bars.N2.compared> of 30 (live <bars.N2.live>, replay <bars.N2.replay>; 10 live needed). Match rate <bars.N4.matchRate>. Undecided <bars.N5.undecidedShare>. GitLab writes: <bars.N7.nonGetWrites, or "unknown">.` (`bars.N7.uploadPackPosts` are read-only fetches; do not call them writes.)
   - `mode` `production`: `khr production: intake <service.active, or "unknown">, needs operator <the number of intake.needsOperator>, handover-open <intake.handoverOpen>, GitLab writes in the gateway audit: <audit.nonGetWrites, or "unknown">.`

   Write a missing number as "none yet". Then:
   - **New in the last 24 hours** (since `previousAt`): in shadow mode each item of `changes` as "project P note N: was → now" (count only, if there are more than 10); in both modes the jobs in `jobs.jobs` where `new` is true: "job J (live|replay): status".
   - **Needs attention:** each line of `attention`, as written.
   - If `allGreen` is true, end with "No action needed."
4. Copy only ids, numbers, statuses and the fixed reason codes from the report. Do not add guesses or explanations of causes.

You never touch GitLab, the jobs or any file outside the report, and you start nothing. The report holds no Khronos text by design. If any field looks like prose from a document, do not repeat it.

## For the operator: the report

`khr-ops` runs the report every `reportEverySeconds` (3600) with the active mode's report config; see `container/skills/khr-ops/SKILL.md` for the service, the mounts and the mode switch. By hand, for a check on the host:

```bash
python3 -I container/skills/khr-supervise/scripts/nightly.py --config <report.json>
```

Config (JSON, outside the checkout, mode 0600; unknown keys are refused). Shadow mode:

```json
{
  "installRoot": "/home/op/khr-install",
  "intakeConfig": "/home/op/.config/khr-intake/config.json",
  "shadowConfig": "/home/op/.config/khr-shadow/config.json",
  "jobsDir": "/home/op/khr-install/groups/khrbotnv/jobs",
  "reportDir": "/home/op/.local/state/khr-supervise",
  "publishDir": "/home/op/khr-install/groups/<orchestrator folder>/khr-supervise",
  "serviceStatusFile": "/home/op/.local/state/khr-ops/run/status.json",
  "shadowJudge": false,
  "stuckHours": 6,
  "retainDays": 30,
  "timeoutSeconds": 1800
}
```

Production mode: `"mode": "production"`, the production intake config and its own `reportDir`; no `shadowConfig` or `shadowJudge` (refused).

| Key | Meaning |
|---|---|
| `mode` | `shadow` (default): the stage A report. `production`: the health report; it never runs khr-shadow |
| `installRoot` | the install checkout; the intake and shadow scripts are read from it |
| `intakeConfig`, `shadowConfig` | the configs this mode's intake and khr-shadow use |
| `jobsDir` | the writer group's jobs directory (read only; symlinks are skipped) |
| `reportDir` | the private report directory (mode 0700, files 0600). Must be outside the checkout. Holds `latest.json`, `latest.md` and one `report-<UTC time>.json` per run |
| `publishDir` | optional: where the latest pair is copied for the orchestrator (directory 0755, files 0644, because the agent container may run as another uid; the copy holds ids and counts only). The orchestrator's group folder is its `/workspace/agent`, so no extra mount is needed. It is in an agent's folder, so it is written without following a symlink |
| `serviceStatusFile` | the khr-ops supervisor's status file (`<opsDir>/run/status.json`): the intake child's state and its restarts in the last 24 hours. Without it, `intakeUnit` is read from systemd (a host run) |
| `shadowJudge` | `true` runs the Codex judge for undecided pairs (inside khr-ops: the image's codex, see khr-shadow's SKILL.md); default `false` passes `--no-judge` |
| `stuckHours` | a job with no outcome and no file change for this long is `stuck` |
| `changesWindowHours` | "changes" and new jobs are counted against the newest copy at least this old (default 24), so a nightly read shows the whole day |
| `gatewayAuditCommand`, `gitlabHost` | optional, for N7 (a command that prints the gateway's request log as JSON lines with `host`, `method`, `path`). Not available inside khr-ops, which has no gateway log; there N7 is `unknown`, never guessed |

What the report holds:

- **intake:** request counts, the last poll per project (time, failures, error yes or no), needs-operator items (ids only), pending replies, the number of handover-open requests; the stalled-job watchdog (khr-intake "Stalled jobs"): jobs resumed, resume lines sent, resume lines not confirmed, and the stalled jobs (ids only). Each stalled job and any unconfirmed resume line is an attention item;
- **jobs:** per job id: live or replay (`request.json` mode `replay-dry-run`), status (`complete`, `complete-with-incidents`, `no-change`, `blocked`, `rejected`, `blocked-no-outcome`, `running`, `stuck`), and a fixed reason code for a blocked job (`prepare-no-base-commit`, `prepare-mr-not-owned`, `prepare-failed`, `finish-failed`, `source-superseded`, `source-unverified`, `model-override-unsupported`, `other`);
- **service:** the intake service's state and restarts;
- **audit:** the gateway audit's non-GET GitLab requests, or `unknown`;
- shadow mode only: **shadow**, the `khr-shadow run` result and, per pair, project id, note id, status, our job id, and for a mismatch the name of the dimension it was decided on; **bars**, N1 to N7 of CUTOVER.md; and **changes** of pair status;
- an **attention** list and `allGreen`.

Bars (shadow mode). N2 counts compared pairs (match, mismatch, the two judged statuses, undecided) and splits live from replay; it is met at 30 compared with at least 10 live (the owner's N2 ruling in CUTOVER.md). A pair whose job dir or `request.json` is missing counts as `unknownMode`, never as live. Each `eric-only` pair is also an attention item ("missed by intake"). Mismatches carry only the dimension the comparison decided on (`decidedBy`). N7 counts non-GET requests to the GitLab host and shows read-only `POST …/git-upload-pack` fetches apart (PORT.md go-live list); only the other non-GET requests fail it. N3 shows the mismatches in the last 10 compared: whether a mismatch is explained needs the owner's ruling, which the report cannot see. N6 is the `eric-only` count, so set khr-shadow's `discoverSince` to the stage A start date for it to mean "missed by intake".

Production mode is a health report for CUTOVER.md C10: intake state and restarts, poll errors, needs-operator items, handover-open requests, stuck and blocked jobs, and the gateway audit when there is one. The C10 checks that need GitLab (one terminal answer per request, a reply on each request, each handled to-do done) are not in it; the operator still makes them.

It never holds note text, diffs, file names, URLs or the text of a job report. Subprocess stderr is dropped. Exit code 0 when the report was written (also with partial data; each section has `state` ok, error or unknown), 2 on a refused config or an unwritable report.

### The nightly message

Create the orchestrator's scheduled task once, with the host `ncl` (the cron is read in the install timezone):

```bash
ncl tasks create --group <orchestrator group id> --name khr-nightly \
  --recurrence "30 1 * * *" \
  --prompt "Run /khr-supervise: read the khr report and post the status message."
```

The `khr-fetcher` type lists `khr-supervise`, so the orchestrator has this skill after its next spawn. It reads only the copy in its own folder: no mount, and no change to the mount allowlist (`~/.config/nanoclaw/mount-allowlist.json`, shared by every install of this user on the host).

## Not covered

- Owner rulings on mismatches (accepted difference or defect) are kept outside this report. N3 shows only the raw mismatch count.
- No gateway audit inside khr-ops: N7 and the production audit line stay `unknown`. The operator reads the gateway audit (A5, C10).
