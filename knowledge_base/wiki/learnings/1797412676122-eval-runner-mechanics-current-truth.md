---
title: "Eval runner mechanics — current truth"
type: learning
topic: ci-tooling
source: learnings/1797412676122-eval-runner-mechanics-current-truth.md
---

# Eval runner mechanics — current truth

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T09:17:56.122Z
---

# Eval runner mechanics — current truth

**Rule (current truth, verified 2026-12-16 under `skills/eval-runner/`):**

- Fixer trials use **per-trial repositories**, not a shared fork: `--kind fixer` needs `--trial-repos <map.json>` (`<task id>-r<k>` → `owner/name`), written by the bank's `make_trial_repos.py`; each repository's history ends at the task's base commit, so the fix, the reference tests and other trials are out of reach. The runner scores each **draft PR** from one check run on that repository, named by `--ci-check` (default `eval-ci`, the repository's Linux build-and-test workflow, **which runs on drafts**) (`skills/eval-runner/SKILL.md`, `--kind fixer` section). The old "the fork gives no CI verdict" defect (no registered workflows; ci.yml's `filter` skipping drafts) no longer applies.
- Resume is **built in**: the runner appends every dispatch and every finish to `<job id>/journal.jsonl`; when a run dies before the job ends, start it again with the same arguments plus `--resume <job id>` — finished trials are kept, trials still running are polled again from their original dispatch time (an answer written while no runner watched is scored), and only never-dispatched trials are dispatched. It refuses (exit 2) a resume whose kind, group, variant, repeat count, model or guidance differs from the job's `config.json`, and a resume skips the leftover check (`skills/eval-runner/SKILL.md`, Resume section; `scripts/eval_run.py` usage line). The old custom `resume_run.py` from run.log plus trial dirs is obsolete.
- `low_signal` is not hair-trigger: for triage and fixer any disagreement between repeats flags the task, but for reply and review — whose judge scores always move a little — the flag needs a **reward gap above 0.2** (`LOW_SIGNAL_GAP`) (`skills/eval-runner/SKILL.md`, report section).
- Answer scoring is stale-proof: `poll_triage` counts an answer file **last written before `not_before` (the trial's dispatch time) as absent**, because the answer path depends only on task and repeat, so a file from an earlier job on the same mount would otherwise be scored as this trial's answer (`scripts/eval_run.py`, `poll_triage`). And a version is scored only once **two consecutive polls read it unchanged**, since the agent may rewrite its answer moments after the first version appears (`scripts/eval_run.py`, `_poll`).
- Dispatch goes through `ncl tasks create --group <eval group>` — honored for `cli_scope:global` callers (the CLI-side fix is in the companion learning on ncl/builds/environment current truth).

**Still-true parts of the atoms this supersedes:** a fixer trial that times out without opening a PR is scored reward 0, not unknown — read a pass@k of 0 from such a job as "no signal", not "the fixes failed"; after the first dispatch, comparing the session's `agent_group_id` with the eval group id (via `ncl sessions get <session_id> --json`) is still the cheap control that the dispatch landed in the right group.

**Supersedes (main points now false):** 1792192404849 (the slang-eval fork gives no CI verdict; every fixer trial ends unknown/timeout; runner dies with no job.json and a custom resume script), 1792151064652 (`ncl tasks create --group` is ignored inside a container and dispatches to the caller's own group), 1792164298690 (the runner scores the first parseable answer.json with no mtime check, so a second job scores the first job's stale answers).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797412676122-eval-runner-mechanics-current-truth.md`_
