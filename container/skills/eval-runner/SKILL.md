---
name: eval-runner
license: MIT
type: capability
description: "Run an evaluation job: dispatch tasks from the slang-eval-tasks bank to an eval copy of a coworker (eval-slang-triage, eval-slang-fixer) as repeated one-shot NanoClaw tasks, wait for the answers on the read-only group mount or for draft PRs on each fixer trial's own repository, score them with the bank's verifiers or that repository's CI, keep the spend under a cap, and deliver the scorecard. Compares a variant against a baseline job with a paired bootstrap interval. Reads production; writes only under /workspace/agent/reports/evals/."
allowed-tools: Bash(python3:*), Bash(ncl:*), Bash(gh api:*), Bash(git clone:*), Bash(git -C:*), Bash(ls:*), Bash(cat:*), Bash(date:*), Read, Write, mcp__nanoclaw__send_file, mcp__nanoclaw__send_message
---

# /eval-runner — run and score an evaluation job

You run in the `eval-compliance` group (`cli_scope: global`, read-only mount of every group
directory at `/workspace/extra/ephemeral/prod-groups/<folder>`). You are the driver: you
never solve a task yourself, you never touch `shader-slang/*`, and the only files you write
are under `/workspace/agent/reports/evals/`. The eval copies do the work; the runner scores it.

## Before a job

1. **Check out the bank.** `git clone https://github.com/slang-coworkers/slang-eval-tasks
/workspace/agent/eval-bank` (or `git -C /workspace/agent/eval-bank pull`). Its
   `MANIFEST.json` is the task list the runner reads; note the bank commit
   (`git -C /workspace/agent/eval-bank rev-parse HEAD`) for the delivery message.
2. **Confirm the eval group is an eval copy.** `ncl groups config get --id <eval group> --json`
   must show the group you expect, and `/workspace/extra/ephemeral/prod-groups/<folder>/.overlay-eval-sandbox`
   must exist. Without that marker the group is not sandboxed: stop and report, do not dispatch.
3. **Confirm the answer directory is empty for the planned trials.** A triage answer path
   depends only on task id and repeat, so `/workspace/extra/ephemeral/prod-groups/<folder>/eval/`
   must hold no `answer.json` for any trial the job will dispatch. The runner refuses to
   start (exit 2, naming the files) when one is present; the mount is read-only here, so ask
   the operator to move the previous job's `eval/` aside on the host (for example to
   `eval.<previous job id>/`), then start again.
4. **Start from a clean workspace.** The runner refuses to start a new job (exit 2) while
   the eval group's directory holds anything an earlier job left where a trial can read it:
   memory notes beyond `memory/index.md` and `memory/system/`, `eval/` and `eval.*` answers,
   `wt-*` worktrees, quarantine folders, `memory.*` copies, `reports/`, `active-work/`,
   `tasks/eval-*`, `conversations/*.md`, `.claude-trace/` files, the worktree GC's trash,
   local branches of its checkouts other than the checked-out one and master/main (the GC
   keeps a reaped trial worktree as `wip/reap/*`), uncommitted changes in those checkouts,
   shared learnings or wiki pages that name the eval group's id, and a missing
   `.eval-reset.json`. Claude Code's own transcripts and task state live in the group's
   `.claude-shared`, which this container does not mount, so the stamp is how a job knows
   they were cleared. One host command gives the group a clean slate, moving all of it to
   `<checkout>/eval-quarantine/<folder>-<UTC time>/` (no container mounts it) and writing the
   stamp; ask the operator to run it between jobs:
   `python3 container/skills/eval-runner/scripts/eval_reset.py --root <nanoclaw checkout> --folder <eval folder> --reset`
   (without `--reset` it only lists). With `--reset` it first stops the group's containers
   when every one is idle (finished trials, the worktree-gc session between fires) and refuses
   when any might be working. A `--retry-from` or `--resume` job continues its job and
   skips this check. Shared pages other coworkers wrote that name a planned task's pull
   request do not block the job; the runner logs them and records them in `job.json` as
   `frozen.shared_mentions`, so an analysis can set those tasks aside.
5. **Pin the guidance.** The runner prints `guidance <id>`, a hash of the rules files the
   eval copy reads (`slang/CLAUDE.md`, `slang/REVIEW.md`, `slang/AGENTS.md` and the group's
   `instructions.prepend.md`), and records it in `job.json`. Pass `--expect-guidance <id>`
   with the id of the guidance you mean to measure; the runner refuses to start on any other.
   When a trial changes the guidance mid-job (a `git checkout` in the shared checkout), the
   runner stops dispatching, marks the rest `skipped` and reports the job `stopped`.
6. **Preview.** Run the command below with `--dry-run` and read the trial list, the
   guidance id, any leftovers and the `ncl tasks create` invocation it prints. The trial
   count is tasks × repeats.
7. **Keep the judge reachable.** The verifiers call the judge through the container's gateway
   route (`EVAL_JUDGE_BASE_URL`, default `https://inference-api.nvidia.com`), not through the
   agent's per-turn relay on 127.0.0.1, so a runner left in the background between turns still
   scores. A trial that ends `unknown` with "judge unavailable" is re-scored by running its
   `tests/test.sh` on the saved `answer.json` with the same `REWARD_DIR`. After re-scoring,
   run `eval_run.py report <job id>` to rebuild the job's files and its scorecard from the
   trial directories (see "Rebuild a report" below); the job files do not update on their own.

## Start a job

```bash
python3 /home/node/.claude/skills/eval-runner/scripts/eval_run.py \
    --bank /workspace/agent/eval-bank --kind triage --group eval-slang-triage \
    --variant baseline --limit 60 --budget-usd 300 --concurrency 2
```

- `--group` takes the eval group's workspace folder or its `ag-…` id; the runner resolves one
  to the other through `ncl groups list`, because `ncl tasks create` accepts only the id and the
  answers live under the folder.
- `--kind triage`, `--kind reply` and `--kind review` score with the bank's `tests/test.sh`
  (`AGENT_OUTPUT`, `REWARD_DIR`); a reply or review task's verifier also needs the judge
  endpoint variables the container already carries (`ANTHROPIC_BASE_URL` and its
  credential). A review task's answer is `{"summary", "findings": [{file, line, comment}]}`
  and runs in the `eval-slang-reviewer` group.
  `--kind fixer` needs `--trial-repos <map.json>`: one repository per trial (`<task id>-r<k>`
  → `owner/name`), written by the bank's `make_trial_repos.py`. Each repository's history ends
  at the task's base commit, so the fix, the reference tests and other trials are out of reach.
  The runner scores each draft PR from one check run on that repository, the one named by
  `--ci-check` (default `eval-ci`, the repository's Linux build-and-test workflow, which runs
  on drafts). The bank's fixer verifier needs a Slang Release build that this container does
  not have.
  The score is the verdict of the PR head the agent finished with: the runner re-reads the PR
  on every poll and scores a head's verdict once it has stood for `--head-settle-sec`
  (default 1800) or the task's time is up, so a fix pushed after a red run counts.
- `--repeats` defaults to 3 for triage and reply and 2 for fixer and review. Every repeat is an independent
  one-shot task with its own session and answer directory; never set it to 1 for a job
  whose numbers you intend to compare.
- `--variant <label>` names what is under test (a prompt, a skill version). Use `baseline`
  for the reference job and a short slug for the change.
- The budget counts every repeat. While trials run, a dispatch that would pass the cap
  waits for one of them to end. When none runs and the cap would still be passed, the
  runner marks the remaining trials `skipped` and exits 2; a stopped job is reported as
  stopped, not as a score.
- The job runs for hours. Run it in the foreground of one turn when the trial count is
  small; otherwise schedule it as a one-shot task of this group with `ncl tasks create
--process-after <now>` whose prompt is this skill with the arguments, so the run has a
  session of its own. Wait for the runner with Bash calls that declare their timeout
  (10 minutes at most each), never with one long sleep: the host stops a session whose
  heartbeat is older than its longest declared call, and the runner stops with it.

## Review trials through Reviewer A

`--kind review --pipeline reviewer-a` makes every review trial run the production review
pipeline, Reviewer A of `/slang-pr-review` (the `slang-pr-review-runner` skill, REVIEW.md and
the six `.claude/agents` reviewers), instead of a review the eval copy writes itself.

```bash
python3 /home/node/.claude/skills/eval-runner/scripts/eval_run.py \
    --bank <bank> --kind review --pipeline reviewer-a --group eval-slang-reviewer \
    --variant <arm> --repeats 3 --answer-cap-chars 4000 --budget-usd 600 \
    --expect-guidance <arm's id> --judge-model <id>
```

- The runner stages each task's `change.patch` and description (never its metadata) under
  `<reports>/evals/inputs/<job id>/<task id>/`. The eval group must mount that directory
  read-only at `/workspace/extra/eval-inputs` (`--inputs-mount`); see the README.
- The prompt tells the eval copy to start `review_trial.py` and wait. That script reviews in
  a worktree at the task's base commit carrying the arm's guidance, refuses when the group's
  guidance fingerprint is not the job's, and writes `answer.json` and `reviewer-a.json`.
- A trial takes 60 to 95 minutes (timeout 7200 s) and costs far more than a direct review:
  the per-trial estimate is 20 USD, and the nested CLI's cost from `reviewer-a.json` is added
  to each session's reading. The trial directory keeps `agent/final-review.md`,
  `agent/reviewer-a.json` and `agent/tool-uses.jsonl`.
- `--pipeline reviewer-ac` adds Reviewer C (`slang-clarity-review-runner` beside the runner, patch
  mode on `--base`) on the same patch and commit; the answer is A's findings, then C's items on lines
  the change adds, tagged `"stage": "A"` or `"C"`. Timeout 10800 s, estimate 30 USD; C's exit, cost,
  counts under `clarity` in `reviewer-a.json`, files in `agent/reviewer-c/`. Reviewer B needs a PR.
- The guidance fingerprint covers the slang checkout's CLAUDE.md, AGENTS.md, REVIEW.md,
  `.github/copilot-instructions.md`, `.claude/`, `docs/design/` and the diagnostics guides, so
  `--expect-guidance` ids of the two arms differ whenever any of those differ.

## Resume

The runner appends every dispatch and every finish to `<job id>/journal.jsonl`. When the
run dies before the job ends, start it again with the same arguments plus
`--resume <job id>`: finished trials are kept, trials still running are polled again from
their original dispatch time (an answer written while no runner watched is scored), and
only the trials never dispatched are dispatched. The runner refuses (exit 2) a resume whose
kind, group, variant, repeat count, model or guidance differs from the job's `config.json`,
and a new run that reuses the id of a job that already ran. A resume skips the leftover
check: the job's own answers are expected in the workspace.

## Stop

`eval_run.py stop <job id> [--reports <dir>] [--reason <text>]` writes a `STOP` marker into
the job's directory. On the host the reports directory is
`groups/<driver folder>/reports`. The running runner stops at its next poll: it does not
dispatch the remaining trials (`skipped`), stops waiting for the running ones (`unknown`),
writes the report as `stopped` and exits 2. From then on `--resume` and a new run under
the same job id are refused. When a runner exits saying the job was stopped by the
operator, report that and end; never restart it. Trials already running finish on their
own; reset the eval group only after its containers have exited.

## Compare a variant to a baseline

Run the variant job with `--compare <baseline job id>`. The report pairs each task (mean over
repeats on both sides), gives the mean paired difference with a bootstrap 95% interval, and
marks the comparison `smoke-signal` when fewer than 30 tasks were paired. For reply and review jobs
pass the same `--judge-model <id>` to the baseline and the variant: every verifier of the job
then uses that judge, each trial records the judge its verdict names, and a comparison whose
trials name more than one judge is flagged `judge-mismatch` (the difference then mixes the
variant with the judge). Report the interval,
not just the sign: a difference whose interval contains zero is "no measurable change". Tasks
flagged `low-signal` are listed; do not cite one of them as evidence. For triage and fixer any
disagreement between repeats flags the task; for reply and review, whose judge scores always
move a little, the flag needs a reward gap above 0.2 (`LOW_SIGNAL_GAP`).

## Retry

A trial that timed out, errored or stayed unknown is retried at most once:
`--retry-from <job id>` re-dispatches exactly those trials as attempt 2 and refuses any trial
already on attempt 2. Never re-run a trial that was scored, whatever its reward, and never
retry a job a second time.

## Rebuild a report

```bash
python3 /home/node/.claude/skills/eval-runner/scripts/eval_run.py report <job id>
```

Rebuilds `trials.jsonl`, `job.json`, `result.json` and `scorecard.html` of a finished job from
its trial directories. Every trial that ended without a reward and whose
`trials/<trial>/verifier/reward.txt` now exists counts as scored; the task aggregates, the
baseline comparison and the headline numbers are recomputed; the previous page is kept as
`scorecard.prev.html` and the new page says when it was regenerated and how many trials were
re-scored. Run it after re-scoring trials by hand and before delivering the page. It dispatches
nothing and leaves `latest.json` and `history.log` alone. Exit 2 means the job has no `job.json`.

## Deliver

Send `/workspace/agent/reports/evals/<job id>/scorecard.html` with `mcp__nanoclaw__send_file`
to the task's destination, with one paragraph: the job id, kind, variant, tasks × repeats,
scored / unknown / timeout / error counts, mean reward and pass@k, cost in USD and which cost
signal produced it (`ncl cost-cap status` or the per-trial fallback estimate), the resolved
model id (or "unresolved" and the alias), and for a comparison the paired delta with its
interval and the smoke-signal flag. Say plainly when the job stopped for budget or when fixer
trials are unknown because the trial repository's CI reported nothing.

## Where things are

| Path                                                                                | What                                                                               |
| ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| `/workspace/agent/reports/evals/latest.json`                                        | the last job's summary, read by `nanoclaw-metrics.py` as `nanoclaw_evals`          |
| `/workspace/agent/reports/evals/<job id>/job.json`                                  | summary + per-task results + per-trial results + comparison + frozen settings      |
| `/workspace/agent/reports/evals/<job id>/trials.jsonl`                              | one line per trial; the input `--compare` and `--retry-from` read                  |
| `/workspace/agent/reports/evals/<job id>/scorecard.html`                            | the page to deliver                                                                |
| `/workspace/agent/reports/evals/<job id>/scorecard.prev.html`                       | the page before the last `report` run                                              |
| `/workspace/agent/reports/evals/<job id>/trials/<trial>/`                           | Harbor-style trial directory (`config.json`, `result.json`, `verifier/reward.txt`) |
| `/workspace/extra/ephemeral/prod-groups/<eval folder>/eval/<task>/r<k>/answer.json` | a triage answer, written by the eval copy, read by the runner                      |

Flags, the verifier contract, the budget model and the report schema are in
[README.md](./README.md).

## Do not

- Do not run `gh` with any verb other than `api` GET; the runner's own `gh` calls pin
  `--method GET`. Do not open, comment on or label anything on a trial repository or on production.
- Do not create tasks on any group other than the eval groups, and do not create recurring
  tasks: every dispatch is a one-shot with `--process-after`.
- Do not write into an eval group's directory; the mount is read-only and the answers are
  the eval copy's to write.
- Do not quote a single trial as a result, and do not compare two jobs with different
  repeat counts or different model ids without saying so.
