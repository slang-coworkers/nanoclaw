# eval-runner — dispatch, wait, score, report

`scripts/eval_run.py` runs one evaluation job: it takes tasks from the
[slang-eval-tasks](https://github.com/slang-coworkers/slang-eval-tasks) bank, hands each to
an eval copy of a coworker as repeated one-shot NanoClaw tasks, waits for the results, scores
them, keeps the spend under a cap and writes a report. It runs inside the `eval-compliance`
coworker's container; [SKILL.md](./SKILL.md) is the agent's procedure.
`ops/metrics/nanoclaw-metrics.py` reads `latest.json` from the group directory and re-emits
it as `nanoclaw_evals`.

## Pieces

| Step          | Mechanism                                                                                                                                                                                                                                                                                      | Needs                                                                                                  |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| select        | `MANIFEST.json` at the bank root: rows `{task_id, kind, path, base_commit, issue, repo, size}`; without a manifest the bank is walked for `instruction.md` + `task.toml` directories                                                                                                           | a checkout of the bank                                                                                 |
| dispatch      | `ncl tasks create --group <eval group> --name eval-<kind>-<task>-r<k> --process-after <ISO now> --prompt <instruction + contract> --json`; the reply's `data.session_id` is the eval session                                                                                                   | the driver group has `cli_scope: global` (the CLI guard refuses `--group <other>` under `group` scope) |
| wait, triage  | `<prod-groups>/<eval folder>/eval/<task>/r<k>/answer.json` on the read-only mount of the eval group's directory                                                                                                                                                                                | the mount `/workspace/extra/ephemeral/prod-groups/<folder>`                                            |
| wait, fixer   | `gh api --method GET repos/<trial repo>/pulls?state=all` (`--trial-repos`): the PR whose head branch is exactly `eval/<job id>/<task>-r<k>`                                                                                                                                            | a token that can read the trial repositories                                                                         |
| score, triage / reply / review | the bank's `tests/test.sh` with `AGENT_OUTPUT=<answer.json>` and `REWARD_DIR=<trial>/verifier/`; the verifier writes `reward.txt` in [0,1] and exits 0                                                                                                                                         | bash, python3                                                                                          |
| score, fixer  | `gh api --method GET repos/<trial repo>/commits/<sha>/check-runs`, only the run named by `--ci-check` (default `eval-ci`, the trial repository's workflow; `''` counts every run and the commit statuses): on the current PR head once its verdict has stood `--head-settle-sec` or time ran out: success → 1, red → 0, still running → wait, none after the grace period → unknown                                                                                                                             | the trial repository's CI is the verifier (the bank's fixer verifier needs a Slang Release build)                  |
| budget        | `ncl cost-cap status --session <id> --json` → `spent_usd`; a session without a cost row counts at the per-trial fallback estimate                                                                                                                                                              | `cost-cap` is an elevated resource: only a `cli_scope: global` caller can run it                       |
| freeze        | `ncl groups config get --id <eval group> --json` (provider, effort, image tag, model) + the forwarded `ANTHROPIC_MODEL` / `ANTHROPIC_DEFAULT_*_MODEL` env; the `github-ref` / `github-tree-sha` stamps of every skill under `/home/node/.claude/skills`; the manifest's `base_commit` per task |                                                                                                        |

## Reviewer A trials

With `--kind review --pipeline reviewer-a` a trial runs the production Reviewer A on the
task's change, so a job measures the repository guidance that pipeline reads.

| Step | Mechanism |
| ---- | --------- |
| stage | `stage_inputs` copies `environment/change.patch` and writes `task.json` (`task_id`, `base_commit`, the manifest row's `revision`, `diff_sha256`, title and author description from `instruction.md`) to `<inputs-dir>/<job>/<task>/`; metadata, tests and solution are never copied |
| mount | the eval group mounts the inputs directory read-only: `allowedRoots` in `~/.config/nanoclaw/mount-allowlist.json` names `groups/<driver>/reports/evals/inputs` (read-only), and `ncl groups config add-mount --id <eval group> --host-path <that dir> --container-path eval-inputs --readonly` |
| prompt | `build_reviewer_a_prompt`: run `review_trial.py start --inputs ... --answer-dir ... --expect-guidance <job's id> --cap-chars <cap>`, then the runner's `wait-run.sh` until it exits with anything but 124; no instruction and no diff |
| trial | `review_trial.py run` (detached): refuse on a guidance mismatch; `git worktree add --detach` at the base commit under a flock in the checkout's `.git`; copy `GUIDANCE_OVERLAY` from the arm's checkout, except files the change touches, and commit it; stage `tmp/pr-diff.patch`, `tmp/pr-files.txt`, `tmp/context.json` (REVIEW.md Step 1): the bank's patch, or `git diff <base> <revision>` when the bank's patch does not apply, the revision is in the checkout and the two are the same change once CR bytes are removed (`patch_source` in `reviewer-a.json`); run the runner's `repro.sh` in patch mode; apply compose-and-run.sh's guards; check the guidance again; convert `final-review.md` to `answer.json` within the cap; write `reviewer-a.json`; remove the worktree |
| cost | `reviewer-a.json` `nested_cost_usd` (the nested CLI's `total_cost_usd`) is added to the session's cost reading; the per-trial estimate is 20 USD |

The conversion keeps the verdict line and summary paragraph (at most a quarter of the cap),
then each finding's first paragraph (severity and title) in review order, then further
paragraphs round by round while they fit; `reviewer-a.json` lists the findings dropped and
`answer.uncapped.json` keeps the whole review. The nested CLI starts with
`--setting-sources project`, so it does not read the group's settings.json; an eval-sandbox
group's gates reach it through `/etc/claude-code/managed-settings.json`
(`writeEvalManagedSettings` in `src/container-runner.ts`).

## Repeats and statistics

Every task runs `--repeats` times (default 3 triage, 2 fixer). A trial is `<task-id>#r<k>`,
dispatched as its own one-shot task so the eval copy gets a fresh session and never sees an
earlier attempt; its answer directory is `eval/<task-id>/r<k>/` and its fixer branch is
`eval/<job-id>/<task-id>-r<k>`. The queue interleaves repeats (r1 of every task, then r2, ...) so a budget
stop leaves every task with a comparable number of repeats.

Per task: `mean` over scored repeats, `pass_at_k` (1 when any repeat scored 1), `min`, `max`,
`stdev`, and `low_signal` when the scored repeats disagree. The job's `mean_reward` is the
mean of the task means; `pass_at_k` is the mean of the per-task pass@k.

`--compare <job>` pairs each task present and scored in both jobs: `delta = variant mean -
baseline mean`. The report gives `paired_delta_mean`, a percentile bootstrap 95% interval over
tasks (`random.Random(20261016)`, 2000 resamples), `significant` when the interval excludes
zero, win/loss/tie counts, the low-signal tasks, and `smoke_signal: true` when fewer than 30
tasks were paired.

## Budget

`Budget.can_dispatch()` refuses the next trial when `committed + estimate > cap`. A finished
session counts at its cost reading (the estimate when it has none); a running session counts
at the larger of its reading and the estimate, because it is still spending. The estimate is
the fallback until three finished sessions have readings, then the larger of the fallback and
their mean (`cost_estimate_usd` in the summary). Running sessions are re-read before every
dispatch decision. With the cost signal present the cap is enforced in dollars; without it
(`cost-cap status` denied or no cost rows yet) the cap degrades to `floor(cap / fallback)`
trials: 200 triage trials or 15 fixer trials for a 300 USD cap at the default estimates.
The summary says which (`cost_signal`). Costs are re-read when a trial finishes and once more
at the end of the job, so `cost_usd` is the latest reading, not the dispatch-time one. Trials
already in flight when the cap binds still finish, so the spend can pass the cap by what they
cost beyond the estimate.

## Verifier contract (triage)

From the bank's README: `AGENT_OUTPUT` is the answer (`{subsystem, severity, next_step,
labels}`), `REWARD_DIR` receives `reward.txt` and `summary.json`, the script exits 0 whatever
the score. The runner also sets `REWARD_PATH`, `TASK_DIR` and `TASK_ID` for verifiers that
want them. A verifier that writes no reward and prints no number leaves the trial `unknown`.
An answer of the form `{"error": "..."}` is an `error` trial with reward 0 (the eval copy
could not do the task; it is not a timeout).

## Shadow decision judge (review)

With `NANOCLAW_DECISIONS=shadow` in the runner's container, every judged review trial also goes
to the group's decision model, pair by pair, through `container/hooks/lib/decide.sh`
(workflow `review-judge`, question `same_defect`): each (human thread, finding) pair the judge
matched and each unmatched pair on the same file, with the judge's `match` / `no-match` as the
current outcome. A detached child makes the calls, so scoring does not wait for them, and no
reward reads the answers. `scripts/decisions-report.ts` on the host compares the two judges.

## Report schema

`latest.json` and the head of `job.json` (schema 2):

```
job_id, kind, variant, group, trial_repos, bank, repeats, started_at, finished_at, duration_sec,
tasks, trials, dispatched, scored, unknown, timeouts, errors, skipped,
mean_reward, trial_mean_reward, pass_at_k, pass_rate, low_signal_tasks,
cost_usd, cost_known_sessions, cost_signal, cost_committed_usd, budget_usd, stopped_for_budget,
concurrency, compare, retry_from, compare_result (without rows), frozen {group, skills, judge_model, guidance, reset, shared_mentions, bank},
guidance_drift (only when the guidance changed mid-job), status: complete | partial | stopped
```

`job.json` adds `task_results` (per task), `trial_results` (per trial) and `compare` (with
rows). `trials.jsonl` is one trial per line and is what `--compare` and `--retry-from` read.
`journal.jsonl` gets one line per dispatch and per finish while the job runs, and
`config.json` is written before the first dispatch; `--resume <job>` reads both (see
SKILL.md).
Each trial also has a Harbor-style directory `trials/<task>#r<k>__<attempt>-<hex>/` with
`config.json` (task, hidden metadata, base commit, frozen agent settings), `result.json`
(status, reward, session, PR) and `verifier/reward.txt`; `config.json` and `result.json` at
the job root describe the job the same way.

## Stop

`eval_run.py stop <job id> [--reports DIR] [--reason TEXT]` writes `<job>/STOP`
(`{at, reason}`). `EvalJob.run_all` reads it before each dispatch round. When the marker is
present, the undispatched trials are `skipped`, the running ones end `unknown` (they still
finish in the eval group), and the summary carries `operator_stop` with status `stopped`.
`main` refuses `--resume` and a fresh run of a job with the marker, so a driver whose
prompt allows a restart cannot revive it.

## Exit codes

`0` every trial scored; `1` some trial timed out, errored or is unknown; `2` the job stopped
for budget or because the guidance changed mid-job, or no task was selected, or the eval
group's directory is not mounted, or a planned triage answer path already held a file
before dispatch, or the workspace held leftovers of an earlier job or guidance other than
`--expect-guidance`, or a `--resume` did not match the job, or the job was stopped with `eval_run.py stop` (the job did not start). A
`--resume` or `--retry-from` skips the leftover check, because the job's own answers are
expected there; a resume still refuses guidance other than the job started with.

## Clean slate

`scripts/eval_reset.py` runs on the host between jobs. It lists, and with `--reset` moves to
`<root>/eval-quarantine/<folder>-<UTC time>/`, everything an earlier job left where a trial
can read it: the workspace leftovers the runner checks (`LEFTOVER_GLOBS`; in a fix-trial
group, which has the eval-base-only overlay, every top-level entry outside `BASE_ONLY_SEED`,
the group checkout included, because each trial clones its own repository), Claude Code's
state in `data/v2-sessions/<group id>/.claude-shared` (`CLAUDE_STATE_GLOBS`: transcripts,
task lists, plans, file history, shell snapshots, `.claude.json` backups) and the shared
learnings the eval group wrote. Extra branches of its checkouts go into a bundle, tracked
changes into a patch, untracked files are moved. CMake build trees (a folder holding
`CMakeCache.txt`) are deleted rather than moved: a fixer job builds 5 to 8 GB per trial, and
its commits can make that output again. It then drops the `memory/index.md` lines
that name a note no longer in `memory/` (the original goes to the quarantine), because a
trial reads the index first. It writes `.eval-reset.json`, which the runner requires
before a new job. No container of the group, found by the host's `nanoclaw-group-folder`
label, may run during the moves: it would let Claude Code write its exit metadata
(`last-prompt`, `ai-title`, `cost-state`) back into a moved transcript. A trial's container
outlives its answer until the host's heartbeat ceiling (`CONTAINER_TIMEOUT`, 3 hours on
prod), and the worktree-gc session's container never ages out, because its hourly fire
refreshes the heartbeat. `--reset` therefore `docker stop`s the group's running containers first, but
only when every one is idle (`idle_container_problems`): a task session of this group (by
its `nanoclaw-group` and `nanoclaw-session` labels and `data/v2.db`) with no `processing`
claim, no running tool, no pending message due within 5 minutes that lacks a terminal ack,
a heartbeat older than 10 minutes, and no detached run under `eval/` or `runs/` with a `pid`
but no `exit-status`. Otherwise, or when `docker ps` fails, it refuses and moves nothing.
The host sees a stopped container exit as it sees any container that exits on its own, and
closes a spent task session on its next sweep. The worktree-gc series is not paused: its
next fire starts a new container. Without `--reset`, the script lists each running
container as idle or busy.
Auto-memory is off for every group (`autoMemoryEnabled: false`,
`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`); each trial is a new one-shot session that resumes
nothing.

## Tests

`python3 -m unittest discover -s container/skills/eval-runner/scripts -p 'test_*.py'` runs
on fakes only (eval_reset.py's tests use a real git checkout and sqlite file): a recording dispatcher, a dict-backed cost reader, canned `gh` JSON, a real
`tests/test.sh` written into a temporary bank, and a fake clock. CI runs the same command.
