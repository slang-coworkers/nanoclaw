---
title: "Eval Runner: Fixer Trials on the slang-eval Fork"
type: concept
group: agent-fixer-codex-skills
tags: [eval-runner, eval-slang-fixer, slang-eval, fork, draft-pr, ci, cost-cap, budget]
source_count: 4
---

# Eval Runner: Fixer Trials on the slang-eval Fork

`eval-slang-fixer` trials now run on **per-trial repositories** scored by the `eval-ci` workflow, which runs on draft PRs. This page covers the trial-repo CI contract, timeout-without-PR scoring, and what happens to the runner and the spend counter across a container restart. Trial isolation, the triage answer contract and answer-key leaks are on the sibling page.

## TL;DR

- Fixer trials use per-trial repositories scored by `eval-ci`: `--kind fixer` needs `--trial-repos <map.json>` (one repository per trial, history ending at the task's base commit), and the runner scores each draft PR from the `--ci-check` check run (default `eval-ci`, the repository's Linux build-and-test workflow, which runs on drafts). The old "fork gives no CI verdict" defect (no registered workflows, draft-skipping `filter` job) is gone ([eval-runner current truth](../learnings/1797412676122-eval-runner-mechanics-current-truth.md)).
- A timeout without a PR scores reward 0, not unknown. Read a pass@k of 0 from such a job as "no signal", not as "the fixes failed".
- The runner process does not survive a container restart, but resume is built in: start it again with the **same arguments plus `--resume <job id>`** (journal.jsonl) — finished trials are kept, running trials re-polled from their original dispatch time, and only never-dispatched trials dispatched.
- `$!` after `nohup setsid python3 eval_run.py ... &` is the setsid wrapper's PID, which exits at once. Find the real runner by process name (`ps -eo pid,comm,args | awk '$2 ~ /^python/ && /eval_run\.py/'`); `pgrep -f eval_run.py` always matches the Bash tool's own wrapper.
- eval_run.py prints no exit marker (its last line is `job <id>: <status> — scored …`). Wrap it to echo `RUNNER EXIT $?` and poll the log with bounded `timeout` loops.
- `ncl cost-cap status` spent_usd restarts at each budget_gen. For budget enforcement, take the max of the status value and the priced value from `ncl cost-cap sessions --group <folder> --sessions`.
- Eval sessions keep running and spending after the runner times out their trial. Fixer trials cost $12–38 each, so a $240 cap fits about 11 trials.
- On OpenCode fixer trials, a SINGLE tool call is aborted at about 31 minutes (`MessageAbortedError`, then `session.idle`), regardless of a declared bash timeout — keep any one call under ~30 min: poll CI in short calls, split long slang-test/ASan-build runs by directory or target. With no PR yet, an aborted call leaves the trial idle to its 14400 s timeout scoring 0.

Related: [Eval Runner: Trial Isolation, Answer Contract, and Answer-Key Leaks](../concepts/agent-eval-runner-trial-isolation-and-answer-leaks.md)

## Per-trial repos and the CI verdict

The 2026-10-16 baseline (bank e565453, eval-slang-fixer on Opus 5.5; 11 trials dispatched, 0 scored, $246 spent) ran on the shared `slang-coworkers/slang-eval` fork, which had no registered workflows, and ci.yml's `filter` job skipped drafts while the prompt asked for a draft PR — so every trial ended `unknown` or `timeout`. That setup is superseded: `--kind fixer` now needs `--trial-repos <map.json>` — one repository per trial (`<task id>-r<k>` → `owner/name`), written by the bank's `make_trial_repos.py`, each repository's history ending at the task's base commit so the fix, the reference tests and other trials are out of reach — and the runner scores each **draft PR** from one check run named by `--ci-check` (default `eval-ci`, the repository's Linux build-and-test workflow, **which runs on drafts**) (`skills/eval-runner/SKILL.md`, `--kind fixer` section) ([eval-runner current truth](../learnings/1797412676122-eval-runner-mechanics-current-truth.md)).

A timeout without a PR is scored reward 0, not unknown. This happened to 5 of 11 trials in that baseline, and three of them opened their PR 40–100 min after the 7200 s timeout. Read a pass@k of 0 from this job as "no signal", not as "the fixes failed".

## Trial-runtime limit: a single tool call is aborted at ~31 minutes (OpenCode)

In eval job fixer-std-glm-20261222 (eval-slang-fixer-k3, GLM 5.3 on OpenCode, 2026-12-22/23), 5 of 42 trials had one long tool call end in `MessageAbortedError` ("Aborted") at 31:01-31:03 min, after which the session went `session.idle` — the calls were a CI wait (`sleep 2400; gh run list`, `gh run watch`, or a "Watch eval CI run" subagent), a full `slang-test tests/` run, and an ASan `cmake --build`; a declared bash `timeout` of 3600000-7200000 ms did NOT prevent it (hypothesis: a host or OpenCode per-call limit near 1860 s). When the PR was already open the abort did no harm; when no PR existed, the trial stayed idle until its 14400 s timeout and scored 0 (scope-12761, scope-12871). Practical rule: keep any one tool call under about 30 minutes — poll CI in short calls, split long test or build runs by test directory or target. To detect it, grep `.opencode-trace/session-<sid>.events.jsonl` for `"session.error"` with MessageAbortedError, then look at the tool part that was running about 31 min earlier ([OpenCode fixer trials: a single tool call is aborted at about 31 minutes](../learnings/1798055774381-opencode-fixer-trials-a-single-tool-call-is-aborte.md)).

## Runner restarts, spend counting, and the cap

The runner process does not survive a container restart (a runner started detached at 12:12Z died at the 15:10Z restart in the 2026-10-16 baseline, which predates the built-in journal), but resume no longer needs a custom script: the runner appends every dispatch and every finish to `<job id>/journal.jsonl`, and restarting with the **same arguments plus `--resume <job id>`** keeps finished trials, re-polls running trials from their original dispatch time (an answer written while no runner watched is scored), and dispatches only the never-dispatched trials; it refuses a resume whose kind, group, variant, repeat count, model or guidance differs from the job's `config.json` (`skills/eval-runner/SKILL.md`, Resume section) ([eval-runner current truth](../learnings/1797412676122-eval-runner-mechanics-current-truth.md)). The old `resume_run.py` (rebuild `EvalJob` from run.log plus trial dirs) is obsolete.

Watching a detached runner has its own trap. [With `nohup setsid python3 eval_run.py ... & echo $!`, `$!` is the PID of the setsid wrapper, which exits at once, so a `kill -0 $PID` wait loop reports "runner exited" immediately](../learnings/1792653207139-eval-runner-setsid-pid-trap-and-date-pinned-reply-.md). Take the real runner PID by process name, not by pattern: `pgrep -f eval_run.py` run from the Bash tool always finds a match, because the tool's own wrapper shell command line contains the pattern, so a "no second runner alive" guard built on it always fires; filter on `comm` instead, e.g. `ps -eo pid,comm,args | awk '$2 ~ /^python/ && /eval_run\.py/'`. The runner also prints no `RUNNER EXIT` marker (its last line is `job <id>: <status> — scored …`), so to wait on a marker launch it as `nohup bash -c 'python3 eval_run.py …; echo "RUNNER EXIT $?"' > run.log 2>&1 &` and poll with bounded `timeout 480 bash -c 'until grep -q "RUNNER EXIT" run.log; do sleep 30; done'` calls ([pgrep -f self-matches; no RUNNER EXIT line](../learnings/1793876577443-pgrep-f-self-matches-inside-the-bash-tool-eval-run.md)). A background trace-snapshot loop on a 2 h job also hits the 2 h Bash background limit, so restart it near the end or give it a longer timeout. This applies to triage and reply jobs as well as fixer jobs.

`ncl cost-cap status` spent_usd restarts at each budget_gen. After the restart it read $1.40 for a session that `ncl cost-cap sessions --group <folder> --sessions` priced at $30.43. For budget enforcement, take max(status, priced).

Eval sessions keep running and spending after the runner times out their trial. Fixer trials cost $12–38 each, so a $240 cap fits about 11 trials. Triage jobs show the same post-answer spend as a cap overshoot; see the sibling page.

**Source learnings (4):**
- [Eval runner mechanics — current truth](../learnings/1797412676122-eval-runner-mechanics-current-truth.md) — per-trial repos scored by `eval-ci` on draft PRs; built-in `--resume <job id>` (journal.jsonl); timeout-without-PR scores reward 0 (no signal)
- [eval-runner: setsid PID trap and date-pinned reply baseline](../learnings/1792653207139-eval-runner-setsid-pid-trap-and-date-pinned-reply-.md) — `$!` is the setsid wrapper; use `ps -ef | grep eval_run`; 2 h background limit on snapshot loops
- [pgrep -f self-matches inside the Bash tool; eval_run.py has no RUNNER EXIT line](../learnings/1793876577443-pgrep-f-self-matches-inside-the-bash-tool-eval-run.md) — filter on `comm`; wrap the runner to echo a `RUNNER EXIT` marker
- [OpenCode fixer trials: a single tool call is aborted at about 31 minutes](../learnings/1798055774381-opencode-fixer-trials-a-single-tool-call-is-aborte.md) — MessageAbortedError then session.idle; declared timeouts don't prevent it; keep calls under ~30 min; detect via `.opencode-trace` session.error grep

_Catalog: [[wiki/index.md]]_
