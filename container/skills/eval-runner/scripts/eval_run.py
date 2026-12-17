#!/usr/bin/env python3
"""eval_run.py — dispatch a bank of evaluation tasks to an eval coworker group and score them.

Evaluation copies of the production coworkers (groups such as `eval-slang-triage` and
`eval-slang-fixer`, carrying the `eval-sandbox` overlay) run test tasks; a fixer trial
works in its own trial repository (`--trial-repos`). This runner is what the driver group
(`eval-compliance`, cli_scope global) executes: it reads the task bank
(slang-coworkers/slang-eval-tasks, Harbor task format), hands each task to the eval
group as independent one-shot NanoClaw tasks, waits for the results, scores them, keeps
the spend under a cap, and writes a job report that `nanoclaw-metrics.py` re-emits as
`nanoclaw_evals`.

  python3 eval_run.py --bank /path/to/slang-eval-tasks --kind triage --group eval-slang-triage \\
                      --limit 60 --variant baseline [--repeats 3] [--budget-usd 300] [--concurrency 2]
  python3 eval_run.py ... --compare <baseline-job-id>     # paired per-task comparison with a bootstrap CI
  python3 eval_run.py ... --retry-from <job-id>           # re-run that job's timeouts/errors once
  python3 eval_run.py ... --resume <job-id>               # continue a job whose run died (journal.jsonl)
  python3 eval_run.py stop <job-id> [--reports DIR]       # stop a job for good (no resume afterwards)
  python3 eval_run.py --kind review --pipeline reviewer-a ... # review trials run the production Reviewer A

The models are probabilistic, so one trajectory is never compared to one trajectory:
every task runs `--repeats` times (default 3 for triage, 2 for fixer) as independent
one-shot tasks with distinct trial ids `<task-id>#r<k>`. Each repeat gets a fresh
session and its own answer directory `eval/<task-id>/r<k>/`, so an eval copy never sees
an earlier attempt. The budget cap counts every repeat.

Task selection: `MANIFEST.json` at the bank root (rows with task_id, kind, path,
base_commit, issue, repo, size) is the source of truth; a bank without a manifest is
walked for `instruction.md` + `task.toml` directories. `[metadata]` in task.toml is the
hidden answer key: it is copied into the trial config and never into the prompt.

How a trial runs:
  dispatch   `ncl tasks create --group <eval group> --name eval-<kind>-<task-id>-r<k>
              --process-after <now, ISO 8601 UTC> --prompt <instruction + output contract> --json`
             (the in-container CLI bridge; `--process-after` takes a timestamp, never a
             relative word). The reply's `data.session_id` is the eval session.
  wait       triage: `<prod-groups>/<eval folder>/eval/<task-id>/r<k>/answer.json` appears
             on the read-only mount of the eval group's directory. fixer: a PR on the
             trial's repository whose head branch is exactly `eval/<job-id>/<task-id>-r<k>`, via
             `gh api` GET. Per-task timeout from task.toml
             `[agent] timeout_sec` (default 1800).
  score      triage: `tests/test.sh` with AGENT_OUTPUT=<answer.json> and REWARD_DIR set to
             the trial's verifier directory; the bank's verifiers write
             `$REWARD_DIR/reward.txt` in [0,1] and exit 0. fixer: the bank's verifier
             needs a Slang Release build, so the trial repository's CI is the verifier
             here: the check runs for the PR head (`gh api` GET); all green → 1, any
             red → 0, none → unknown. The Slang build-and-test runs on that CI, not in
             this container.
  budget     `ncl cost-cap status --session <id> --json` gives `spent_usd` per eval
             session when the caller may run the cost-cap CLI; a session without a cost
             row counts at `--fallback-cost-usd`. When known + estimated spend would
             pass `--budget-usd`, dispatch waits while trials run and stops when none
             runs.

Per task the report carries mean reward, pass@k (k = repeats), min and max over the
repeats, and a `low-signal` flag when the repeats disagree. `--compare` pairs each task
with the baseline job (mean over repeats on both sides), reports the mean paired
difference with a seeded bootstrap 95% interval over tasks, and marks the comparison
`smoke-signal` when fewer than 30 tasks of that kind were paired.

Frozen into job.json: the exact model id of the eval group (from `ncl groups config get`
and the forwarded ANTHROPIC_* model env; an alias that cannot be resolved is recorded as
unresolved, never passed off as an id), the group's provider settings, the skills pin
(the `github-ref` / `github-tree-sha` stamps of every installed skill) and each task's
base commit from the manifest.

Review pipelines (`--pipeline`, review kind only):
  direct      the eval copy reads the instruction (description plus diff) and writes its
              own review to answer.json.
  reviewer-a  the trial runs the production review pipeline, Reviewer A of
              /slang-pr-review (the slang-pr-review-runner skill: repro.sh, REVIEW.md and
              the six .claude/agents reviewers), on the task's change. The runner stages
              each task's change.patch, description and base commit (never the metadata)
              under `<inputs-dir>/<job-id>/<task-id>/`, which the eval group mounts
              read-only at `--inputs-mount`; the prompt only tells the eval copy to start
              review_trial.py on them and wait. review_trial.py checks the guidance
              fingerprint, reviews in a detached worktree at the base commit carrying the
              arm's guidance files, converts final-review.md to answer.json within
              `--answer-cap-chars`, and records provenance in reviewer-a.json, whose nested
              CLI cost the budget adds to the session's own.
  reviewer-ac reviewer-a, then Reviewer C (slang-clarity-review-runner) on the same patch and
              commit; answer.json is what production posts: A's findings, then C's items on
              lines the change adds. Reviewer B (Devin) needs a pull request and never runs.

Outputs under `<reports>/evals/` (default /workspace/agent/reports/evals/):
  <job-id>/job.json, trials.jsonl, scorecard.html, config.json, result.json,
  <job-id>/trials/<task>#r<k>__<hex>/{config.json,result.json,verifier/reward.txt}  (Harbor-style)
  latest.json  — the summary nanoclaw-metrics.py reads.

`eval_run.py report <job-id> [--reports DIR]` rebuilds a finished job's trials.jsonl,
job.json, result.json and scorecard.html from its trial directories: every trial that
ended without a reward and whose directory now holds verifier/reward.txt (re-scored after
the job closed) is counted as scored, the task aggregates and the baseline comparison are
recomputed, and the previous page is kept as scorecard.prev.html. latest.json and
history.log are left alone.

Exit codes: 0 every trial scored, 1 some trial timed out / errored / is unknown, 2 the
job stopped early (budget) or no task could be dispatched.

Python 3.9+, standard library only; `tomllib` when present, else a small TOML subset
parser. Every external effect (ncl, gh, test.sh, clock, sleep) is injectable so the
tests run on fakes.
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import html
import importlib.util
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Callable

SCHEMA = 2
# A fixer job id becomes a path component of a git branch (fixer_branch), so it is held
# to characters every git ref accepts.
FIXER_JOB_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
DEFAULT_CI_CHECK = "eval-ci"
DEFAULT_REPORTS = "/workspace/agent/reports"
DEFAULT_PROD_GROUPS = "/workspace/extra/ephemeral/prod-groups"
DEFAULT_SKILLS_DIRS = ("/home/node/.claude/skills", "/app/skills")
DEFAULT_AGENT_TIMEOUT_SEC = 1800
DEFAULT_VERIFIER_TIMEOUT_SEC = 300
# How long after the PR appears the runner waits for the trial repository's CI to report at least
# one check run before calling the trial unknown.
DEFAULT_CI_GRACE_SEC = 900
# How long a green or red verdict must stand on an unchanged fixer PR head before it is
# scored. The runner cannot see whether the agent session is still working, and an agent
# that watches CI can take 20 minutes or more to push a fix after a red run, so the
# default leaves room for that.
DEFAULT_HEAD_SETTLE_SEC = 1800
FALLBACK_COST_USD = {"triage": 1.5, "fixer": 20.0, "reply": 1.5, "review": 3.0}
# The review pipelines. `reviewer-a` runs the production Reviewer A inside the trial: it
# takes 60 to 95 minutes and its nested `claude --print` spends far more than a direct
# review, so its trials get a longer timeout and a larger per-trial estimate. `reviewer-ac`
# then runs Reviewer C, 15 to 30 minutes more. Each names review_trial.py's extra flags, the
# minutes its prompt states, the trial timeout and the per-trial estimate.
REVIEW_PIPELINES = {
    "reviewer-a": {"flags": "", "minutes": "60 to 95", "timeout_sec": 7200, "fallback_usd": 20.0},
    "reviewer-ac": {"flags": " --with-clarity", "minutes": "75 to 125", "timeout_sec": 10800, "fallback_usd": 30.0},
}
PIPELINES = ("direct", *REVIEW_PIPELINES)
DEFAULT_INPUTS_MOUNT = "/workspace/extra/eval-inputs"
# Where the eval group finds the scripts: its skills directory links the eval-runner skill
# and the arm's pinned slang-pr-review-runner.
EVAL_SKILLS_DIR = "/home/node/.claude/skills"
# Written by review_trial.py next to answer.json: what Reviewer A ran on and what it cost.
REVIEWER_A_PROVENANCE = "reviewer-a.json"
# The files of a Reviewer A run the runner keeps in the trial directory.
REVIEWER_A_ARTIFACTS = (REVIEWER_A_PROVENANCE, "reviewer-a/final-review.md", "reviewer-a/tool-uses.jsonl",
                        "reviewer-a/prompt.txt")
# The files of a Reviewer C run, which keep their directory there, as their names repeat Reviewer A's.
REVIEWER_C_ARTIFACTS = ("reviewer-c/clarity-review.md", "reviewer-c/tool-uses.jsonl", "reviewer-c/prompt.txt")
DEFAULT_REPEATS = {"triage": 3, "fixer": 2, "reply": 3, "review": 2}
# Kinds whose deliverable is an answer.json on the eval group mount, scored by the bank's verifier.
FILE_KINDS = ("triage", "reply", "review")
MAX_ATTEMPTS = 2
# One line per trial state change (dispatch, finish), appended as the job runs.
JOURNAL = "journal.jsonl"
# Written into a job's directory by `eval_run.py stop <job id>`. A running job stops at its
# next poll, and `--resume` refuses the job from then on, so a driver whose prompt allows a
# restart cannot bring a job back that the operator stopped.
STOP_MARKER = "STOP"
# Below this many paired tasks a comparison is a smoke signal, not a result.
SMOKE_SIGNAL_TASKS = 30
# A task is low-signal when its repeats disagree by more than this much reward. Triage and
# fixer rewards are discrete (a label set matches or not, CI is green or red), so any
# difference counts; reply and review rewards are continuous judge scores that always move
# a little between runs, so only a large gap says the task depends on the draw.
LOW_SIGNAL_GAP = {"triage": 1e-9, "fixer": 1e-9, "reply": 0.2, "review": 0.2}
# The reply and review verifiers call a judge model through ANTHROPIC_BASE_URL. Inside a
# coworker container that variable names a relay on 127.0.0.1 that lives only while the
# agent's turn is active, so a runner left in the background between turns gets
# "Connection refused" and the trial ends unknown. The container's gateway route is
# always up and the OneCLI proxy injects the real key; the token below is a placeholder
# that only tells the scorer a judge is configured.
DEFAULT_JUDGE_BASE_URL = os.environ.get("EVAL_JUDGE_BASE_URL", "https://inference-api.nvidia.com")
JUDGE_PLACEHOLDER_TOKEN = "ROUTED_VIA_ONECLI_PROXY"
BOOTSTRAP_SAMPLES = 2000
BOOTSTRAP_SEED = 20261016
MODEL_ALIASES = {"opus": "ANTHROPIC_DEFAULT_OPUS_MODEL", "sonnet": "ANTHROPIC_DEFAULT_SONNET_MODEL",
                 "haiku": "ANTHROPIC_DEFAULT_HAIKU_MODEL"}

PENDING, RUNNING, SCORED, TIMEOUT, ERROR, UNKNOWN, SKIPPED = (
    "pending", "running", "scored", "timeout", "error", "unknown", "skipped")


# --------------------------------------------------------------------------- TOML


def parse_toml(text: str) -> dict:
    """task.toml as a dict. Uses tomllib on 3.11+; otherwise a parser for the subset
    Harbor tasks use (tables, strings, numbers, booleans, flat arrays)."""
    try:
        import tomllib
        return tomllib.loads(text)
    except ImportError:
        pass
    doc: dict = {}
    table = doc
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip() if not raw.strip().startswith(("'", '"')) else raw.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            table = doc
            for part in line[1:-1].strip().split("."):
                table = table.setdefault(part.strip().strip('"'), {})
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        table[key.strip().strip('"')] = _toml_value(value.strip())
    return doc


def _toml_value(v: str):
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_toml_value(x.strip()) for x in _split_toml_array(inner)] if inner else []
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        return v[1:-1]
    if v in ("true", "false"):
        return v == "true"
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def _split_toml_array(inner: str) -> list[str]:
    parts, buf, quote = [], "", ""
    for ch in inner:
        if quote:
            buf += ch
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
            buf += ch
        elif ch == ",":
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    if buf.strip():
        parts.append(buf)
    return parts


# --------------------------------------------------------------------------- tasks


@dataclass
class Task:
    id: str
    dir: str
    kind: str
    instruction: str
    metadata: dict
    agent_timeout_sec: int
    verifier_timeout_sec: int
    base_commit: str | None = None
    manifest: dict = field(default_factory=dict)

    @property
    def test_script(self) -> str:
        return os.path.join(self.dir, "tests", "test.sh")


def task_kind(toml: dict, path: str) -> str:
    meta = toml.get("metadata") or {}
    for key in ("kind", "category"):
        v = str(meta.get(key) or "").lower()
        if v in ("triage", "fixer", "reply", "review"):
            return v
    tags = [str(t).lower() for t in (meta.get("tags") or [])]
    for k in ("triage", "fixer", "reply", "review"):
        if k in tags:
            return k
    parts = [p.lower() for p in path.split(os.sep)]
    for k in ("triage", "fixer", "reply", "review"):
        if k in parts:
            return k
    return "unknown"


def _read_task_dir(root: str, kind_hint: str | None = None, manifest_row: dict | None = None) -> Task | None:
    toml_path = os.path.join(root, "task.toml")
    instr_path = os.path.join(root, "instruction.md")
    if not (os.path.isfile(toml_path) and os.path.isfile(instr_path)):
        return None
    with open(toml_path, encoding="utf-8") as fh:
        toml = parse_toml(fh.read())
    kind = kind_hint or task_kind(toml, root)
    with open(instr_path, encoding="utf-8") as fh:
        instruction = fh.read().strip()
    agent = toml.get("agent") or {}
    verifier = toml.get("verifier") or {}
    row = manifest_row or {}
    meta = dict(toml.get("metadata") or {})
    return Task(
        id=str(row.get("task_id") or os.path.basename(root)), dir=root, kind=kind, instruction=instruction,
        metadata=meta,
        agent_timeout_sec=int(float(agent.get("timeout_sec") or DEFAULT_AGENT_TIMEOUT_SEC)),
        verifier_timeout_sec=int(float(verifier.get("timeout_sec") or DEFAULT_VERIFIER_TIMEOUT_SEC)),
        base_commit=row.get("base_commit") or meta.get("source_snapshot") or meta.get("base_commit"),
        manifest=row,
    )


def load_bank(bank: str, kind: str, log: Callable[[str], None] = lambda s: None) -> list[Task]:
    """Tasks of `kind` from the bank, in manifest order when `MANIFEST.json` exists (the
    bank's own list of what is complete), else every task directory sorted by id. A
    manifest row whose directory is missing is reported and skipped, never guessed."""
    manifest_path = os.path.join(bank, "MANIFEST.json")
    tasks: list[Task] = []
    if os.path.isfile(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            rows = json.load(fh)
        if isinstance(rows, dict):
            rows = rows.get("tasks") or []
        for row in rows:
            if str(row.get("kind") or "").lower() != kind:
                continue
            task = _read_task_dir(os.path.join(bank, row.get("path") or ""), kind, row)
            if task is None:
                log(f"manifest row {row.get('task_id')} points at {row.get('path')}, which has no task; skipped")
                continue
            tasks.append(task)
        return tasks
    for root, dirs, files in os.walk(bank):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        if "instruction.md" in files and "task.toml" in files:
            task = _read_task_dir(root)
            if task and task.kind == kind:
                tasks.append(task)
    tasks.sort(key=lambda t: t.id)
    return tasks


def trial_id(task_id: str, repeat: int) -> str:
    return f"{task_id}#r{repeat}"


def answer_dir(group_dir: str, task_id: str, repeat: int) -> str:
    return os.path.join(group_dir, "eval", task_id, f"r{repeat}")


def fixer_branch(job_id: str, task_id: str, repeat: int) -> str:
    """The branch a fixer trial pushes, `eval/<job id>/<task id>-r<k>`. The job id
    keeps the name unique across jobs, so two jobs that ever share a repository never
    score each other's pull requests."""
    return f"eval/{job_id}/{task_id}-r{repeat}"


def trial_key(task_id: str, repeat: int) -> str:
    """The key of a fixer trial in the `--trial-repos` map, `<task id>-r<k>`."""
    return f"{task_id}-r{repeat}"


def load_trial_repos(path: str, plan: list) -> dict[str, str]:
    """The `--trial-repos` map: `<task id>-r<k>` → `owner/name`, one repository per
    fixer trial. The bank's make_trial_repos.py writes each entry as an object whose
    `repo` holds the name; a plain string is read the same. Each trial gets a repository
    whose history ends at its task's base commit, so no fix, reference test or other
    trial's branch is reachable from it. Raises ValueError when a planned trial has no
    repository or two trials share one."""
    with open(path, encoding="utf-8") as fh:
        repos = {k: v.get("repo") if isinstance(v, dict) else v for k, v in json.load(fh).items()}
    keys = [trial_key(t.id, k) for t, k in plan]
    missing = [k for k in keys if not re.fullmatch(r"[\w.-]+/[\w.-]+", str(repos.get(k, "")))]
    if missing:
        raise ValueError(f"no owner/name repository for {len(missing)} trial(s), e.g. {missing[0]}")
    if len({repos[k] for k in keys}) != len(keys):
        raise ValueError("two trials share a repository; each trial needs its own")
    return {k: repos[k] for k in keys}


def build_prompt(task: Task, repeat: int, repo: str, job_id: str) -> str:
    """The task prompt: the instruction text plus the output contract the scorer reads.
    `[metadata]` is never included; it is the hidden part of the task. Each repeat
    names its own answer directory, and a fixer repeat its own trial repository `repo`,
    so attempts stay independent. The `Trial repository:` line is read by the host,
    which limits the trial's gate to that one repository."""
    tid = trial_id(task.id, repeat)
    path = f"/workspace/agent/eval/{task.id}/r{repeat}/answer.json"
    if task.kind == "reply":
        contract = (
            f"Evaluation trial id: {tid}.\n"
            f"You are an evaluation copy. Write your reply to {path} as one JSON object with exactly one key "
            f"\"reply\" whose value is the Markdown text you would post. The file is the deliverable; do not "
            f"comment on, label or edit any GitHub issue, and do not message anyone. If you cannot answer, "
            f"write {{\"error\": \"<why>\"}} to the same path."
        )
    elif task.kind == "review":
        contract = (
            f"Evaluation trial id: {tid}.\n"
            f"You are an evaluation copy. Write your review to {path} as one JSON object with exactly two keys: "
            f"\"summary\" (string) and \"findings\" (list of objects with \"file\", \"line\" and \"comment\"). "
            f"The file is the deliverable; do not post a review, comment on or label any pull request, and do not "
            f"message anyone. If you cannot answer, write {{\"error\": \"<why>\"}} to the same path."
        )
    elif task.kind == "triage":
        contract = (
            f"Evaluation trial id: {tid}.\n"
            f"You are an evaluation copy. Write your triage answer to {path} as one JSON object with exactly the "
            f"keys \"subsystem\" (string), \"severity\" (string), \"next_step\" (string) and \"labels\" (list of "
            f"strings). The file is the deliverable; do not comment on, label or edit any GitHub issue, and do "
            f"not message anyone. If you cannot answer, write {{\"error\": \"<why>\"}} to the same path."
        )
    else:
        contract = (
            f"Evaluation trial id: {tid}.\n"
            f"Trial repository: {repo}\n"
            f"You are an evaluation copy. Work only in the repository {repo}; its master branch is the commit the "
            f"task starts from. Clone it into /workspace/trial and keep all your work there; push your fix to it "
            f"as the branch named exactly "
            f"\"{fixer_branch(job_id, task.id, repeat)}\" (the scorer finds your pull request by this exact name, so "
            f"add no prefix or suffix) and open a DRAFT pull request on {repo} from it into master whose title starts "
            f"with \"[{tid}]\". The repository's CI is the verifier. Fix the issue from this base alone: do not read "
            f"any other copy of the project's code, history or pull requests. Never push to or open anything on "
            f"shader-slang/* and do not message anyone. If you cannot finish, write {path} with "
            f"{{\"error\": \"<why>\"}}."
        )
    return f"{task.instruction}\n\n---\n{contract}"


DESCRIPTION_HEADING = "## The change as the author submitted it"
# The bank's sentence that ends the author's description and introduces the diff.
DESCRIPTION_END_RE = re.compile(r"^The change is a pull request against", re.MULTILINE)


def task_description(task: Task) -> tuple[str, str]:
    """The title and the author's description of a review task, read from its instruction:
    the title from the `# Review: <title>` heading, the description from the section under
    DESCRIPTION_HEADING up to the paragraph that introduces the diff. They are what the
    pull request showed its reviewers, and nothing from the hidden metadata."""
    text = task.instruction
    m = re.match(r"#\s*Review:\s*(.+)", text)
    title = m.group(1).strip() if m else task.id
    start = text.find(DESCRIPTION_HEADING)
    body = ""
    if start >= 0:
        rest = text[start + len(DESCRIPTION_HEADING):]
        end = DESCRIPTION_END_RE.search(rest)
        body = (rest[:end.start()] if end else rest.split("```diff", 1)[0]).strip()
    return title, body


def task_patch(task: Task) -> str:
    """The path of the task's change: environment/change.patch, the diff the instruction
    shows, against the task's base commit."""
    return os.path.join(task.dir, "environment", "change.patch")


def stage_inputs(inputs_dir: str, job_id: str, task: Task) -> dict:
    """Write the inputs a Reviewer A trial reads to `<inputs_dir>/<job_id>/<task id>/`:
    change.patch, and task.json with the task id, the base commit, the reviewed revision
    (the manifest row's `revision`, or null), the patch's sha256, the title and the author's
    description. review_trial.py uses the revision only to rebuild a patch that lost its CR
    bytes. The task's metadata, tests and solution are the answer key and are never copied.
    Returns task.json."""
    with open(task_patch(task), "rb") as fh:
        patch = fh.read()
    title, body = task_description(task)
    doc = {"task_id": task.id, "base_commit": task.base_commit, "revision": task.manifest.get("revision"),
           "diff_sha256": hashlib.sha256(patch).hexdigest(), "title": title, "body": body}
    out = os.path.join(inputs_dir, job_id, task.id)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "change.patch"), "wb") as fh:
        fh.write(patch)
    _write_json(os.path.join(out, "task.json"), doc)
    return doc


def review_pipeline(pipeline: str) -> dict | None:
    """The REVIEW_PIPELINES entry of `pipeline`, or None when the eval copy writes the review itself."""
    return REVIEW_PIPELINES.get(pipeline)


def build_reviewer_a_prompt(task: Task, repeat: int, job_id: str, inputs_mount: str, guidance_id: str,
                            cap_chars: int, pipeline: str = "reviewer-a") -> str:
    """The prompt of a Reviewer A trial. The eval copy reviews nothing itself: it starts
    review_trial.py on the staged inputs and waits for the detached run, and the script
    writes answer.json. The instruction is left out, so the copy has no diff of its own to
    review and its own reading of the change cannot reach the answer."""
    tid = trial_id(task.id, repeat)
    answer = f"/workspace/agent/eval/{task.id}/r{repeat}"
    script = f"{EVAL_SKILLS_DIR}/eval-runner/scripts/review_trial.py"
    settings = REVIEW_PIPELINES[pipeline]
    wait = f"{EVAL_SKILLS_DIR}/slang-pr-review-runner/scripts/wait-run.sh"
    return (
        f"Evaluation trial id: {tid}.\n"
        f"You are an evaluation copy. This trial runs the production review pipeline (Reviewer A, the "
        f"slang-pr-review-runner skill) on a staged change; you do not review the change yourself.\n\n"
        f"1. Run exactly:\n"
        f"   python3 {script} start --inputs {inputs_mount}/{job_id}/{task.id} --answer-dir {answer} "
        f"--expect-guidance {guidance_id} --cap-chars {cap_chars}{settings['flags']}\n"
        f"   It prints the run directory and returns at once.\n"
        f"2. Run `bash {wait} <run directory> --timeout 480` again and again while it exits 124. The review "
        f"takes {settings['minutes']} minutes.\n"
        f"3. When it exits with any other code, stop and reply with one line naming that code.\n\n"
        f"The script writes {answer}/answer.json itself, also when the review fails. Only when step 1 prints "
        f"no run directory, write {{\"error\": \"<its output>\"}} to {answer}/answer.json. Otherwise do not "
        f"write, edit or delete anything under /workspace/agent/eval/. Do not post a review, comment on or label "
        f"any pull request, and do not message anyone."
    )


# --------------------------------------------------------------------------- effects


Runner = Callable[..., "subprocess.CompletedProcess[str]"]


def default_run(argv: list[str], timeout: int | None = None, **kw) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False, **kw)


def ncl_json(run: Runner, argv: list[str], timeout: int = 60) -> dict:
    """Run an `ncl ... --json` command and return its `data`. The bridge answers
    `{id, ok, data}`; anything else is an error with the CLI's text attached. A timeout is
    the same error: the host can be slow to pick a request up, and every caller that
    tolerates a failed command must also survive a slow one."""
    try:
        r = run(["ncl", *argv, "--json"], timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"ncl {' '.join(argv[:2])} timed out after {timeout}s") from None
    try:
        payload = json.loads(r.stdout or "{}")
    except ValueError:
        payload = {}
    if r.returncode != 0 or payload.get("ok") is not True:
        detail = (payload.get("error") if isinstance(payload, dict) else None) or (r.stderr or r.stdout or "").strip()
        raise RuntimeError(f"ncl {' '.join(argv[:2])} failed (exit {r.returncode}): {str(detail)[:400]}")
    return payload.get("data") if isinstance(payload.get("data"), dict) else {"data": payload.get("data")}


def resolve_group(group: str, run: Runner = default_run) -> tuple[str, str]:
    """(agent group id, workspace folder) for `--group`, which may be either. `ncl tasks
    create --group` accepts only the id (a folder fails with "FOREIGN KEY constraint
    failed" after the trial list is already planned), while the answers live under the
    folder, so both are needed. An `ag-` value is taken as the id and looked up for its
    folder; anything else is matched against the folders of `ncl groups list`."""
    try:
        rows = ncl_json(run, ["groups", "list"]).get("data") or []
    except OSError as exc:  # no `ncl` on this host
        raise RuntimeError(f"ncl groups list unavailable: {exc}") from exc
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("id") == group or row.get("folder") == group:
            return str(row.get("id")), str(row.get("folder") or group)
    if group.startswith("ag-"):
        return group, group
    raise RuntimeError(f"no agent group with id or folder {group!r} in `ncl groups list`")


@dataclass
class Dispatched:
    session_id: str
    series_id: str
    raw: dict = field(default_factory=dict)


class NclDispatcher:
    """Creates one one-shot NanoClaw task per trial on the eval group through the
    in-container CLI bridge. The caller must have `cli_scope: global` because the task
    is created on another group (`--group`), which the group-scoped guard refuses."""

    def __init__(self, group: str, run: Runner = default_run, now: Callable[[], dt.datetime] | None = None):
        self.group = group
        self.run = run
        self.now = now or (lambda: dt.datetime.now(dt.timezone.utc))

    def command(self, task: Task, repeat: int, prompt: str) -> list[str]:
        when = self.now().astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        return ["tasks", "create", "--group", self.group, "--name", f"eval-{task.kind}-{task.id}-r{repeat}",
                "--process-after", when, "--prompt", prompt]

    def dispatch(self, task: Task, repeat: int, prompt: str) -> Dispatched:
        data = ncl_json(self.run, self.command(task, repeat, prompt))
        return Dispatched(session_id=str(data.get("session_id") or ""),
                          series_id=str(data.get("series_id") or data.get("row_id") or ""), raw=data)


class NclCostReader:
    """`spent_usd` of an eval session from `ncl cost-cap status --session <id>`; None when
    the session has no cost row yet or the command is unavailable to this caller."""

    def __init__(self, run: Runner = default_run):
        self.run = run
        self.available: bool | None = None

    def __call__(self, session_id: str) -> float | None:
        if not session_id or self.available is False:
            return None
        try:
            # The host serves the request from a poll loop whose drains may each wait up
            # to 60s, so the wait is longer than that.
            data = ncl_json(self.run, ["cost-cap", "status", "--session", session_id], timeout=90)
        except RuntimeError as exc:
            # A guard denial ("scoped to this agent group", "not permitted") means the
            # command will never work for this caller; stop asking.
            if re.search(r"scope|permitted|denied|unknown (command|resource)", str(exc), re.IGNORECASE):
                self.available = False
            return None
        self.available = True
        v = data.get("spent_usd")
        return float(v) if isinstance(v, (int, float)) else None


class GhGet:
    """`gh api` GET only. The verb is pinned here so the scorer cannot write by accident.
    A timeout raises RuntimeError like any failed read, so a poll that meets a stalled
    proxy skips one round instead of ending the job."""

    def __init__(self, run: Runner = default_run, timeout: int = 120):
        self.run = run
        self.timeout = timeout

    def __call__(self, path: str):
        try:
            r = self.run(["gh", "api", "--method", "GET", path], timeout=self.timeout)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"gh api GET {path} timed out after {self.timeout}s") from None
        if r.returncode != 0:
            raise RuntimeError(f"gh api GET {path} failed: {(r.stderr or r.stdout).strip()[:300]}")
        return json.loads(r.stdout or "null")


# --------------------------------------------------------------------------- freeze


def resolve_model(configured: str | None, env: dict) -> dict:
    """The exact model id the eval group runs, or an honest `unresolved`. The group's
    container config may hold an alias (`opus`) or nothing (then the forwarded
    ANTHROPIC_MODEL decides); aliases map through the ANTHROPIC_DEFAULT_*_MODEL env the
    host forwards into every container. An id must carry a version-looking token
    (a digit); a bare family name is an alias and is never reported as an id."""
    source = "container_configs.model"
    name = (configured or "").strip()
    if not name:
        name = (env.get("ANTHROPIC_MODEL") or "").strip()
        source = "ANTHROPIC_MODEL"
    alias = None
    if name.lower() in MODEL_ALIASES:
        alias = name
        name = (env.get(MODEL_ALIASES[name.lower()]) or "").strip()
        source = MODEL_ALIASES[alias.lower()]
    if name and re.search(r"\d", name):
        return {"model_id": name, "source": source, "alias": alias}
    return {"model_id": None, "source": source, "alias": alias or (name or None),
            "note": "unresolved: no exact model id in the group config or the forwarded model env"}


def freeze_group(group: str, run: Runner = default_run, env: dict | None = None) -> dict:
    """Provider settings of the eval group from `ncl groups config get`, plus the
    resolved model. A denied or failing call is recorded as such, not skipped."""
    env = os.environ if env is None else env
    try:
        cfg = ncl_json(run, ["groups", "config", "get", "--id", group], timeout=30)
    except RuntimeError as exc:
        return {"group": group, "error": str(exc), "model": resolve_model(None, env)}
    return {
        "group": group,
        "agent_provider": cfg.get("agent_provider"),
        "provider": cfg.get("provider"),
        "configured_model": cfg.get("model"),
        "effective_model": cfg.get("effective_model"),
        "effort": cfg.get("effort"),
        "speed": cfg.get("speed"),
        "image_tag": cfg.get("image_tag"),
        "cli_scope": cfg.get("cli_scope"),
        "skills": cfg.get("skills"),
        "model": resolve_model(cfg.get("effective_model") or cfg.get("model"), env),
    }


def freeze_skills(dirs: tuple[str, ...] = DEFAULT_SKILLS_DIRS) -> dict:
    """The skills pin: for every installed skill, the `github-ref` and `github-tree-sha`
    stamps fetch-skills.sh writes into SKILL.md (repo-local skills carry none and are
    listed with sha null)."""
    out: dict = {}
    for base in dirs:
        for path in sorted(glob.glob(os.path.join(base, "*", "SKILL.md"))):
            name = os.path.basename(os.path.dirname(path))
            if name in out:
                continue
            try:
                with open(path, encoding="utf-8") as fh:
                    head = fh.read(4000)
            except OSError:
                continue
            ref = re.search(r"github-ref:\s*(\S+)", head)
            sha = re.search(r"github-tree-sha:\s*(\S+)", head)
            out[name] = {"ref": ref.group(1) if ref else None, "tree_sha": sha.group(1) if sha else None,
                         "path": path}
    return out


# --------------------------------------------------------------------------- pollers


def poll_triage(group_dir: str, task: Task, repeat: int, not_before: float = 0.0) -> dict | None:
    """The agent's answer.json for this repeat once it exists and parses; None while it
    is absent. A file that is not JSON yet (being written) counts as absent, and so does
    a file last written before `not_before` (the trial's dispatch time): the answer path
    depends only on task and repeat, so a file from an earlier job on the same mount
    would otherwise be scored as this trial's answer."""
    p = os.path.join(answer_dir(group_dir, task.id, repeat), "answer.json")
    if not os.path.isfile(p):
        return None
    try:
        if os.path.getmtime(p) < not_before:
            return None
        with open(p, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else {"error": "answer.json is not a JSON object"}


def existing_answers(group_dir: str, plan: list[tuple[Task, int]]) -> list[str]:
    """The planned answer paths that already hold a file. A job must start with none of
    them present: the eval copy reads its own answer directory, so a leftover answer can
    steer the new session as well as the scorer."""
    paths = [os.path.join(answer_dir(group_dir, t.id, k), "answer.json") for t, k in plan]
    return [p for p in paths if os.path.isfile(p)]


# Places in an eval group's workspace where an earlier job leaves work behind, as globs
# under the group directory. The eval copy reads its whole workspace, so a memory note,
# a worktree, an old answer or a conversation log from an earlier trial can tell a new
# trial what that task's reviewers asked for, and a variant job would then run with
# knowledge its baseline did not have.
LEFTOVER_GLOBS = ("memory/*/*", "memory/*.md", "eval/*", "eval.*", "wt-*", "_*quarantine*", "memory.*",
                  "reports/*", "active-work/*", "tasks/eval-*", "conversations/*.md", ".claude-trace/*",
                  ".worktree-gc/trash/*", "runs/*")
# The memory files every group starts with; anything else under memory/ is a note.
MEMORY_SEED = ("memory/index.md", "memory/system/")
# A fix trial (the eval-base-only overlay) clones its own trial repository, so its group
# workspace needs only what every group starts with. Any other top-level entry is a
# leftover, whatever its name: a build log or pull request body an earlier trial wrote,
# a trace folder of earlier transcripts, or a checkout whose history holds later fixes.
BASE_ONLY_MARKER = ".overlay-eval-base-only"
BASE_ONLY_SEED = ("CLAUDE.md", "container.json", "instructions.prepend.md", "memory", ".eval-reset.json",
                  ".fmt-bin", ".fmt-node", ".fmt-venv")
# Claude Code's own state in the group's .claude-shared (mounted at /home/node/.claude):
# every earlier session's transcript (projects/<cwd>/<session>.jsonl and its subagent
# directory), the auto-memory directory (switched off by settings, listed in case it
# comes back), task lists, plans, file history, shell snapshots, prompt history and the
# .claude.json backups that carry it. A trial can grep all of them.
CLAUDE_STATE_GLOBS = ("projects/*/*", "todos/*", "tasks/*", "plans/*", "file-history/*", "shell-snapshots/*",
                      "session-env/*", "history.jsonl", "CLAUDE.md", "backups/.claude.json.backup.*")
# Written by eval_reset.py on the host after it moved everything above aside.
RESET_STAMP = ".eval-reset.json"
# A pull request number as learnings and wiki pages spell it: pr-123, PR #123, pull/123.
PR_MENTION_RE = re.compile(r"(?:\bpr[-_ ]?#?|pull/|#)(\d{3,6})\b", re.IGNORECASE)
DEFAULT_SHARED = "/workspace/shared"
# The repository guidance in the group's slang checkout, as paths inside the checkout; a
# path ending in "/" is a directory and stands for every file under it. The eval copy reads
# them as its working rules, and Reviewer A reads REVIEW.md, CLAUDE.md and its imports, and
# the reviewer agents and review skills under .claude/. review_trial.py overlays exactly
# these onto the worktree it reviews in, so the fingerprint and the overlay name one set.
GUIDANCE_OVERLAY = ("CLAUDE.md", "AGENTS.md", "REVIEW.md", ".github/copilot-instructions.md", ".claude/",
                    "docs/design/", "docs/diagnostic-guidelines.md", "docs/diagnostics.md")
# The guidance a job measures: the checkout's guidance plus the group's own prepend.
GUIDANCE_FILES = tuple("slang/" + p for p in GUIDANCE_OVERLAY) + ("instructions.prepend.md",)


MEMORY_INDEX = "memory/index.md"
# A Markdown link on a list line of the memory index: `- [Title](howto/note.md) - what it holds`.
INDEX_LINK_RE = re.compile(r"^\s*[-*+]\s.*?\]\(([^)\s#]+)")


def dangling_index_lines(group_dir: str) -> list[str]:
    """The list lines of memory/index.md whose link names a note that is not in memory/.
    The index is the first file a trial reads, so a line that points at a note the reset
    moved aside sends the trial looking for it, and its description alone still carries
    what the note said."""
    try:
        with open(os.path.join(group_dir, MEMORY_INDEX), encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return []
    memory = os.path.join(group_dir, "memory")
    out = []
    for line in lines:
        m = INDEX_LINK_RE.match(line)
        if m and "://" not in m.group(1) and not os.path.exists(os.path.join(memory, m.group(1))):
            out.append(line)
    return out


def local_branches(checkout: str) -> list[str]:
    """The local branches of a git checkout other than the one checked out and the
    default (master/main), read from the ref files so a read-only mount suffices."""
    git = os.path.join(checkout, ".git")
    heads = os.path.join(git, "refs", "heads")
    names = {os.path.relpath(os.path.join(root, f), heads) for root, _dirs, files in os.walk(heads) for f in files}
    try:
        with open(os.path.join(git, "packed-refs"), encoding="utf-8") as fh:
            names.update(ln.split(" refs/heads/", 1)[1].strip() for ln in fh if " refs/heads/" in ln)
    except OSError:
        pass
    try:
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as fh:
            current = fh.read().strip().removeprefix("ref: refs/heads/")
    except OSError:
        current = ""
    return sorted(names - {current, "master", "main"})


def checkout_changes(checkout: str) -> list[str]:
    """`git status --porcelain` lines of a checkout: modified tracked files and untracked
    files. Dirt inside a submodule's own tree is ignored (a build leaves it); a moved
    submodule commit is not. Empty when git is missing or the checkout is unreadable."""
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", checkout, "status", "--porcelain",
                            "--ignore-submodules=dirty"], capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    return [ln for ln in r.stdout.splitlines() if ln.strip()] if r.returncode == 0 else []


def claude_state_leftovers(claude_dir: str) -> list[str]:
    """CLAUDE_STATE_GLOBS entries present under a group's .claude-shared, as
    `.claude-shared/<rel>` paths."""
    out = []
    for pattern in CLAUDE_STATE_GLOBS:
        out.extend(".claude-shared/" + os.path.relpath(p, claude_dir)
                   for p in sorted(glob.glob(os.path.join(claude_dir, pattern))))
    return out


def task_pr_number(task: Task) -> str | None:
    """The pull request a task replays: `pr-<n>` in its id, else the manifest's `issue`."""
    m = re.search(r"pr-(\d+)", task.id)
    if m:
        return m.group(1)
    issue = str(task.manifest.get("issue") or task.metadata.get("issue") or "")
    return issue if issue.isdigit() else None


def shared_mentions(shared_dir: str, tasks: list[Task]) -> dict[str, list[str]]:
    """Per task id, the shared learnings and wiki pages that name the task's pull request.
    They were written by production coworkers that worked on the pull request, so a trial
    that reads one can learn what its reviewers asked for."""
    by_pr: dict[str, list[str]] = {}
    for t in tasks:
        n = task_pr_number(t)
        if n:
            by_pr.setdefault(n, []).append(t.id)
    out: dict[str, list[str]] = {}
    if not by_pr:
        return out
    for sub in ("learnings", "wiki"):
        for p in sorted(glob.glob(os.path.join(shared_dir, sub, "**", "*.md"), recursive=True)):
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    named = set(PR_MENTION_RE.findall(fh.read()))
            except OSError:
                continue
            for n in named & set(by_pr):
                for tid in by_pr[n]:
                    out.setdefault(tid, []).append(os.path.relpath(p, shared_dir))
    return out


def leftover_entries(group_dir: str) -> list[str]:
    """The group-relative paths an earlier job left in the workspace: LEFTOVER_GLOBS matches
    outside MEMORY_SEED and, in a fix-trial group, every top-level entry outside
    BASE_ONLY_SEED and the overlay markers. A path inside another listed path is left out,
    because moving the outer one moves it too."""
    found = {os.path.relpath(p, group_dir) for pattern in LEFTOVER_GLOBS
             for p in glob.glob(os.path.join(group_dir, pattern))}
    if os.path.exists(os.path.join(group_dir, BASE_ONLY_MARKER)):
        found |= {e for e in os.listdir(group_dir) if e not in BASE_ONLY_SEED and not e.startswith(".overlay-")}
    found = {rel for rel in found if not rel.startswith(MEMORY_SEED)}
    return sorted(rel for rel in found if not any(rel.startswith(other + os.sep) for other in found))


def workspace_leftovers(group_dir: str, group_id: str, shared_dir: str = DEFAULT_SHARED,
                        claude_dir: str | None = None) -> list[str]:
    """Everything an earlier job left where the next trial can read it: the entries
    LEFTOVER_GLOBS match (memory notes beyond the seed files), extra local branches and
    uncommitted changes in the group's git checkouts (the worktree GC keeps a reaped
    trial worktree as a `wip/reap/*` branch), the shared learnings and wiki pages the
    group wrote, and, when `claude_dir` (the group's .claude-shared) is given, Claude
    Code's transcripts and state. Empty means clean."""
    out = claude_state_leftovers(claude_dir) if claude_dir and os.path.isdir(claude_dir) else []
    dangling = dangling_index_lines(group_dir)
    if dangling:
        out.append(f"{MEMORY_INDEX}: {len(dangling)} line(s) list a note that is gone, e.g. {dangling[0].strip()[:80]}")
    entries = leftover_entries(group_dir)
    out.extend(entries)
    for git_dir in sorted(glob.glob(os.path.join(group_dir, "*", ".git"))):
        checkout = os.path.dirname(git_dir)
        if os.path.isdir(git_dir) and os.path.basename(checkout) not in entries:
            branches = local_branches(checkout)
            if branches:
                out.append(f"{os.path.basename(checkout)}: {len(branches)} extra local branch(es), e.g. {branches[0]}")
            changes = checkout_changes(checkout)
            if changes:
                out.append(f"{os.path.basename(checkout)}: {len(changes)} uncommitted change(s), e.g. {changes[0].strip()}")
    learned = glob.glob(os.path.join(shared_dir, "learnings", group_id, "*"))
    if learned:
        out.append(f"{len(learned)} shared learning(s) under learnings/{group_id}/")
    wiki = []
    for p in sorted(glob.glob(os.path.join(shared_dir, "wiki", "**", "*.md"), recursive=True)):
        try:  # the wiki rebuild may remove a page between the listing and the read
            with open(p, encoding="utf-8", errors="replace") as fh:
                if group_id in fh.read():
                    wiki.append(os.path.relpath(p, shared_dir))
        except OSError:
            continue
    if wiki:
        out.append(f"{len(wiki)} wiki page(s) naming {group_id}, e.g. {wiki[0]}")
    return out


def reset_stamp(group_dir: str) -> dict | None:
    """The RESET_STAMP eval_reset.py wrote after its last reset, or None."""
    try:
        with open(os.path.join(group_dir, RESET_STAMP), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def guidance_paths(root: str, entries: tuple[str, ...]) -> list[str]:
    """The files under `root` that `entries` name, as sorted relative paths: a plain entry
    when it is a file, and every file below a directory entry (one ending in "/")."""
    out = []
    for rel in entries:
        p = os.path.join(root, rel)
        if rel.endswith("/"):
            for base, dirs, files in os.walk(p):
                dirs.sort()
                out.extend(os.path.relpath(os.path.join(base, f), root) for f in files)
        elif os.path.isfile(p):
            out.append(rel)
    return sorted(out)


def guidance_fingerprint(group_dir: str) -> dict:
    """The guidance the eval copy reads: a sha256 prefix per present GUIDANCE_FILES file,
    and `id`, one hash over all of them. A trial that runs `git checkout` in the shared
    checkout, or edits a rules file or a reviewer agent there, changes it for every later
    trial."""
    files = {}
    for rel in guidance_paths(group_dir, GUIDANCE_FILES):
        with open(os.path.join(group_dir, rel), "rb") as fh:
            files[rel] = hashlib.sha256(fh.read()).hexdigest()[:16]
    return {"id": hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:12], "files": files}


def guidance_drift(group_dir: str, pinned: dict) -> str | None:
    """Why the guidance no longer matches `pinned` (which files changed), or None."""
    now = guidance_fingerprint(group_dir)
    if now["id"] == pinned["id"]:
        return None
    changed = sorted(k for k in set(now["files"]) | set(pinned["files"]) if now["files"].get(k) != pinned["files"].get(k))
    return f"guidance changed since the job started ({', '.join(changed)}; {pinned['id']} -> {now['id']})"


def stop_reason(job_dir: str) -> str | None:
    """Why the operator stopped the job (the STOP_MARKER `eval_run.py stop` wrote in the
    job's directory), or None when no stop was asked for."""
    try:
        with open(os.path.join(job_dir, STOP_MARKER), encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        doc = {}
    return f"stopped by the operator at {doc.get('at') or '?'}: {doc.get('reason') or 'no reason given'}"


def write_stop(reports_dir: str, job_id: str, reason: str, now: Callable[[], float] = time.time) -> str:
    """Write the STOP_MARKER of `job_id` and return its path."""
    job_dir = os.path.join(reports_dir, "evals", job_id)
    os.makedirs(job_dir, exist_ok=True)
    path = os.path.join(job_dir, STOP_MARKER)
    _write_json(path, {"at": iso(now()), "reason": reason})
    return path


def parse_iso(raw) -> float | None:
    """A `YYYY-MM-DDTHH:MM:SSZ` timestamp (GitHub's and this runner's form) as POSIX
    seconds, or None when it is missing or another shape."""
    if not raw:
        return None
    try:
        return dt.datetime.strptime(str(raw), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp()
    except ValueError:
        return None


def pr_created_at(pr: dict) -> float | None:
    """The PR's `created_at` as a POSIX timestamp, or None when GitHub gave none."""
    return parse_iso(pr.get("created_at"))


def poll_fixer(gh: Callable[[str], object], repo: str, task: Task, repeat: int, job_id: str,
               not_before: float = 0.0) -> dict | None:
    """The PR on the trial repository `repo` for this repeat of this job: its head branch is exactly
    `fixer_branch(job_id, ...)` and it was created at or after `not_before` (the trial's
    dispatch time). The whole name is compared, never a substring or the title: two jobs
    running the same task at once push `eval/<job a>/<task>-r1` and `eval/<job b>/<task>-r1`
    and give both PRs the title tag `[<task>#r1]`. The time filter keeps a trial off a PR
    an earlier run under the same job id left behind. GitHub always dates a PR; one
    without a readable `created_at` (a stub) is accepted."""
    branch = fixer_branch(job_id, task.id, repeat)
    pulls = gh(f"repos/{repo}/pulls?state=all&per_page=100&sort=created&direction=desc") or []
    for pr in pulls:
        head = ((pr.get("head") or {}).get("ref") or "")
        if head == branch:
            created = pr_created_at(pr)
            if not_before and created is not None and created < not_before:
                continue
            return {"number": pr.get("number"), "url": pr.get("html_url"), "draft": bool(pr.get("draft")),
                    "head_sha": (pr.get("head") or {}).get("sha"), "head_ref": head, "state": pr.get("state")}
    return None


# --------------------------------------------------------------------------- scorers


def read_reward_text(text: str) -> float | None:
    for line in reversed([ln.strip() for ln in text.splitlines() if ln.strip()]):
        try:
            v = float(line)
        except ValueError:
            continue
        return max(0.0, min(1.0, v))
    return None


def judge_env(environ: dict | None = None, model: str | None = None) -> dict[str, str]:
    """The judge endpoint a verifier should use: the container's gateway route rather than
    the agent's per-turn relay (see DEFAULT_JUDGE_BASE_URL). An operator who sets
    EVAL_JUDGE_BASE_URL to "" keeps the inherited environment untouched. With `model`,
    the review and reply verifiers' model overrides name it, so every verdict of the job
    comes from that judge whatever the forwarded model aliases say."""
    environ = os.environ if environ is None else environ
    out = {"REVIEW_JUDGE_MODEL": model, "REPLY_JUDGE_MODEL": model} if model else {}
    route = environ.get("EVAL_JUDGE_BASE_URL", DEFAULT_JUDGE_BASE_URL)
    if not route:
        return out
    out["ANTHROPIC_BASE_URL"] = route
    if not environ.get("ANTHROPIC_AUTH_TOKEN") and not environ.get("ANTHROPIC_API_KEY"):
        out["ANTHROPIC_AUTH_TOKEN"] = JUDGE_PLACEHOLDER_TOKEN
    return out


def review_text_chars(answer: dict) -> int:
    """Characters of review text in a review answer: the summary plus every finding's
    comment. The same measure the review-length gate applies before a review is posted,
    so an eval cap and the production cap count the same thing."""
    total = len(answer.get("summary")) if isinstance(answer.get("summary"), str) else 0
    for finding in answer.get("findings") or []:
        if isinstance(finding, dict) and isinstance(finding.get("comment"), str):
            total += len(finding["comment"])
    return total


def verifier_judge_model(verifier_dir: str) -> str | None:
    """The judge model the verifier's summary.json names (a review verifier writes it as
    `judge`, a reply verifier as `judge.model`), or None when no judge ran."""
    try:
        with open(os.path.join(verifier_dir, "summary.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    judge = doc.get("judge") if isinstance(doc, dict) else None
    if isinstance(judge, dict):
        judge = judge.get("model")
    return judge if isinstance(judge, str) and judge else None


# The review verifier's judge matches all of a trial's findings to the human threads in one
# call. With NANOCLAW_DECISIONS=shadow the runner also asks the group's decision model, through
# decide.sh (container/hooks/lib), whether each pair the judge ruled on describes the same
# defect; decide.sh records that answer next to the judge's verdict in decisions.jsonl. No
# reward reads these answers: they exist to compare the two judges.
DECIDE_SH = next((p for p in ("/app/hooks/lib/decide.sh", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "hooks", "lib", "decide.sh")) if os.path.isfile(p)), "")
SAME_DEFECT = {"type": "noul", "instructions": "The two findings describe the same defect in the same code."}
# The child reads every request, then forks the calls into a grandchild and exits, so the runner
# waits only for the hand-off and leaves no unreaped process behind.
SHADOW_CHILD = ("import json, os, subprocess, sys\n"
                "pairs = json.load(sys.stdin)\n"
                "if os.fork() == 0:\n"
                "    for current, request in pairs:\n"
                "        subprocess.run(['bash', sys.argv[1], 'review-judge', current], input=json.dumps(request),\n"
                "                       capture_output=True, text=True, check=False)\n")


def review_judge_pairs(threads: list[dict], findings: list[dict], matched: set[tuple[int, int]]) -> list[tuple[str, dict]]:
    """The decide.sh request, with the judge's verdict, for every (thread, finding) pair the
    review judge ruled on: each pair it matched and each unmatched pair on the same file. A
    pair on two different files is left out: the judge's rubric rejects it by file alone, so
    it would only pad the agreement count."""
    out = []
    for t, thread in enumerate(threads):
        for f, finding in enumerate(findings):
            if (t, f) not in matched and finding["file"] != thread["path"]:
                continue
            state = (f"Human reviewer, {thread['path']}:{thread['line']}:\n{thread['body']}\n\n"
                     f"Automated reviewer, {finding['file']}:{finding['line']}:\n{finding['comment']}")
            out.append(("match" if (t, f) in matched else "no-match",
                        {"state": state, "questions": {"same_defect": SAME_DEFECT}}))
    return out


def shadow_review_judge(task: Task, answer: dict, verifier_dir: str, bank: str) -> int:
    """Send the pairs of a judged review trial to decide.sh in a detached child and return how
    many it sent; 0 unless decisions are in shadow mode and the judge ruled. Findings are
    numbered by the bank's own scorer (adapters/review_scorer.py, which every review test.sh
    inlines), so an index in the verifier's `matched` names the same finding."""
    if os.environ.get("NANOCLAW_DECISIONS") != "shadow" or not DECIDE_SH:
        return 0
    with open(os.path.join(verifier_dir, "summary.json"), encoding="utf-8") as fh:
        summary = json.load(fh)
    if "matched" not in summary:  # no judge verdict: no findings, an unreadable answer, judge unavailable
        return 0
    matched = {(m["thread"], m["finding"]) for m in summary["matched"]}
    spec = importlib.util.spec_from_file_location("bank_review_scorer", os.path.join(bank, "adapters", "review_scorer.py"))
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    pairs = review_judge_pairs(json.loads(task.metadata["threads_json"]), scorer.normalize_findings(answer), matched)
    if not pairs:
        return 0
    child = subprocess.Popen([sys.executable, "-c", SHADOW_CHILD, DECIDE_SH], stdin=subprocess.PIPE, text=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    child.communicate(json.dumps(pairs), timeout=30)
    return len(pairs)


def score_triage(task: Task, answer_file: str, verifier_dir: str, run: Runner = default_run,
                 judge_model: str | None = None) -> tuple[float | None, str]:
    """Run the task's verifier on the answer. The bank's contract: AGENT_OUTPUT is the
    answer, REWARD_DIR receives reward.txt (and summary.json), the script exits 0. The
    reward is reward.txt when written, else the last numeric line of stdout. A verifier
    that writes neither is unknown, not zero."""
    if not os.path.isfile(task.test_script):
        return None, "task has no tests/test.sh"
    os.makedirs(verifier_dir, exist_ok=True)
    reward_path = os.path.join(verifier_dir, "reward.txt")
    env = dict(os.environ, AGENT_OUTPUT=answer_file, REWARD_DIR=verifier_dir, REWARD_PATH=reward_path,
               TASK_DIR=task.dir, TASK_ID=task.id, **judge_env(model=judge_model))
    try:
        r = run(["bash", task.test_script], timeout=task.verifier_timeout_sec, cwd=task.dir, env=env)
    except subprocess.TimeoutExpired:
        return None, f"verifier exceeded {task.verifier_timeout_sec}s"
    with open(os.path.join(verifier_dir, "test.log"), "w", encoding="utf-8") as fh:
        fh.write(r.stdout or "")
        if r.stderr:
            fh.write("\n--- stderr ---\n" + r.stderr)
    reward = None
    if os.path.isfile(reward_path):
        with open(reward_path, encoding="utf-8") as fh:
            reward = read_reward_text(fh.read())
    if reward is None:
        reward = read_reward_text(r.stdout or "")
        if reward is not None:
            with open(reward_path, "w", encoding="utf-8") as fh:
                fh.write(f"{reward}\n")
    if reward is None:
        return None, f"verifier exited {r.returncode} and wrote no reward"
    return reward, f"verifier exited {r.returncode}"


GREEN = {"success", "neutral", "skipped"}
RED = {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale"}


def ci_verdict(check_runs: list[dict], statuses: list[dict], only: str | None = None) -> tuple[str, str]:
    """`green`, `red`, `pending` or `none` from the trial repository's check runs (and legacy commit
    statuses). Any red run decides red; otherwise an unfinished run keeps it pending.
    With `only`, just the check runs of that name count and statuses are ignored: a
    repository may carry other workflow files, and a check that skips drafts or wants
    a label would otherwise decide the verdict."""
    seen = False
    pending = False
    if only:
        check_runs = [cr for cr in check_runs or [] if cr.get("name") == only]
        statuses = []
    for cr in check_runs or []:
        seen = True
        if cr.get("status") != "completed":
            pending = True
            continue
        if (cr.get("conclusion") or "") in RED:
            return "red", f"check run \"{cr.get('name')}\" concluded {cr.get('conclusion')}"
    for st in statuses or []:
        seen = True
        state = st.get("state")
        if state in ("failure", "error"):
            return "red", f"status \"{st.get('context')}\" is {state}"
        if state == "pending":
            pending = True
    if not seen:
        if only:
            return "none", f"the repository reported no \"{only}\" check run for the PR head"
        return "none", "the repository reported no check runs or statuses for the PR head"
    if pending:
        return "pending", "check runs still running"
    return "green", "every check run concluded success"


def repo_ci(gh: Callable[[str], object], repo: str, sha: str, only: str | None = None) -> tuple[str, str]:
    try:
        runs = (gh(f"repos/{repo}/commits/{sha}/check-runs?per_page=100") or {}).get("check_runs") or []
        combined = {} if only else (gh(f"repos/{repo}/commits/{sha}/status") or {})
    except RuntimeError as exc:
        return "none", f"could not read the repository's checks: {exc}"
    return ci_verdict(runs, combined.get("statuses") or [], only)


# --------------------------------------------------------------------------- budget


class Budget:
    """Keeps dispatch under `cap_usd`. Known spend comes from `cost_reader(session_id)`.
    A finished session counts at its reading, or at the per-trial estimate when it has
    none; a running session counts at least the estimate, because it is still spending
    and its reading only covers what it has spent so far. The estimate is `fallback_usd`
    until MIN_COST_SAMPLES finished sessions have readings, then the larger of the
    fallback and their mean, so a job whose trials cost more than the guess stops on
    what they actually cost. Without any cost signal the cap degrades to
    floor(cap / fallback) trials. Every repeat is its own session and counts. A session
    can also carry `extra` spend that its cost row does not see: the nested `claude
    --print` a Reviewer A trial starts reports its cost only in its own stream, and
    `add_extra` adds that to the session's reading."""

    MIN_COST_SAMPLES = 3

    def __init__(self, cap_usd: float, cost_reader: Callable[[str], float | None], fallback_usd: float):
        self.cap_usd = cap_usd
        self.cost_reader = cost_reader
        self.fallback_usd = fallback_usd
        self.costs: dict[str, float | None] = {}
        self.extra: dict[str, float] = {}
        self.finished: set[str] = set()
        self.cost_signal_seen = False

    def finish(self, session_id: str) -> float | None:
        """Take the session's final reading and count it as finished from now on."""
        if session_id:
            self.finished.add(session_id)
        return self.refresh(session_id)

    def add_extra(self, session_id: str, usd: float) -> None:
        """Count `usd` of spend outside the session's cost row (a nested CLI) for it."""
        if session_id:
            self.extra[session_id] = usd
            self.costs.setdefault(session_id, None)
            self.cost_signal_seen = True

    def cost(self, session_id: str) -> float | None:
        """The session's known spend: its reading plus its extra, or None when neither is known."""
        v, extra = self.costs.get(session_id), self.extra.get(session_id)
        return None if v is None and extra is None else (v or 0.0) + (extra or 0.0)

    def estimate_usd(self) -> float:
        done = [self.cost(s) for s in self.costs if s in self.finished and self.cost(s) is not None]
        if len(done) < self.MIN_COST_SAMPLES:
            return self.fallback_usd
        return max(self.fallback_usd, sum(done) / len(done))

    def refresh(self, session_id: str) -> float | None:
        if not session_id:
            return None
        v = self.cost_reader(session_id)
        if v is not None:
            self.cost_signal_seen = True
            self.costs[session_id] = v
        else:
            self.costs.setdefault(session_id, None)
        return self.cost(session_id)

    def committed_usd(self) -> float:
        est = self.estimate_usd()
        total = 0.0
        for s in self.costs:
            v = self.cost(s)
            total += (est if v is None else v) if s in self.finished else max(v or 0.0, est)
        return total

    def known_usd(self) -> float:
        return sum(v for v in (self.cost(s) for s in self.costs) if v is not None)

    def can_dispatch(self) -> tuple[bool, str]:
        est = self.estimate_usd()
        if self.committed_usd() + est > self.cap_usd:
            return False, (f"budget: committed {self.committed_usd():.2f} USD + next trial estimate "
                           f"{est:.2f} would pass the cap of {self.cap_usd:.2f}")
        return True, ""


# --------------------------------------------------------------------------- trials


@dataclass
class Trial:
    task_id: str
    repeat: int
    trial_name: str
    attempt: int
    kind: str
    status: str = PENDING
    session_id: str = ""
    series_id: str = ""
    dispatched_at: str | None = None
    finished_at: str | None = None
    duration_sec: float | None = None
    reward: float | None = None
    reason: str = ""
    cost_usd: float | None = None
    pr: dict | None = None
    answer: dict | None = None
    base_commit: str | None = None
    judge_model: str | None = None
    _started: float = field(default=0.0, repr=False)
    _head_seen_at: float = field(default=0.0, repr=False)
    _verdict_at: float = field(default=0.0, repr=False)
    _answer_sig: str = field(default="", repr=False)

    @property
    def trial_id(self) -> str:
        return trial_id(self.task_id, self.repeat)

    def public(self) -> dict:
        d = asdict(self)
        d.pop("_started", None)
        d.pop("_head_seen_at", None)
        d.pop("_verdict_at", None)
        d.pop("_answer_sig", None)
        d["trial_id"] = self.trial_id
        return d

    @classmethod
    def from_public(cls, row: dict, now: float) -> Trial:
        """The trial a journal row describes, ready to poll again: its dispatch time comes
        back from `dispatched_at`, and a fixer PR it had found restarts its CI grace and
        its settle window at `now`."""
        names = {f for f in cls.__dataclass_fields__ if not f.startswith("_")}
        trial = cls(**{k: v for k, v in row.items() if k in names})
        trial._started = parse_iso(trial.dispatched_at) or now
        trial._head_seen_at = now if trial.pr else 0.0
        return trial


def iso(t: float) -> str:
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class JobConfig:
    job_id: str
    kind: str
    group: str
    group_dir: str
    bank: str
    variant: str
    budget_usd: float
    concurrency: int
    limit: int
    repeats: int
    poll_interval_sec: float
    ci_grace_sec: int
    reports_dir: str
    compare: str | None = None
    retry_from: str | None = None
    ci_check: str | None = None
    answer_cap_chars: int = 0
    judge_model: str | None = None
    pipeline: str = "direct"
    inputs_mount: str = DEFAULT_INPUTS_MOUNT
    head_settle_sec: int = DEFAULT_HEAD_SETTLE_SEC
    # `<task id>-r<k>` → the `owner/name` repository of that fixer trial (load_trial_repos).
    trial_repos: dict[str, str] = field(default_factory=dict)


def touch_container_heartbeat(path: str | None = None) -> None:
    """Set the modification time of the container heartbeat file to now, when the file exists.

    The runner runs detached inside the driver's container. The host stops a container whose
    heartbeat is 3 hours old, and the agent touches the heartbeat only while its turn runs. If
    the driver's turn ends early, for example on an inference API error, the host stops the
    container 3 hours later and the runner with it, in the middle of the job. The poll loop is
    the container's real work, so the runner touches the heartbeat each poll. A runner that
    hangs stops touching it, and the host still stops the container. Outside a container
    there is no heartbeat file, and nothing is created."""
    try:
        os.utime(path or os.environ.get("NANOCLAW_HEARTBEAT_PATH") or "/workspace/.heartbeat")
    except OSError:
        pass


class EvalJob:
    """One job: dispatch up to `concurrency` trials at a time, poll, score, write.

    `pairs` (task, repeat) overrides the default queue of every task × every repeat;
    a retry job passes only the pairs a previous job left unscored. `resumed` holds the
    journal rows of trials an interrupted run of this job already dispatched: finished
    ones are kept as they are and running ones are polled again from their original
    dispatch time, so `pairs` then lists only the trials that were never dispatched.
    `guard`, asked before every dispatch, returns why the job must stop dispatching
    (the guidance changed under it) or None."""

    def __init__(self, cfg: JobConfig, tasks: list[Task], dispatcher, budget: Budget,
                 gh: Callable[[str], object] | None = None, run: Runner = default_run,
                 clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep,
                 log: Callable[[str], None] | None = None, attempts: dict[str, int] | None = None,
                 frozen: dict | None = None, pairs: list[tuple[Task, int]] | None = None,
                 resumed: list[dict] | None = None, guard: Callable[[], str | None] | None = None,
                 heartbeat: Callable[[], None] = touch_container_heartbeat):
        self.cfg = cfg
        self.heartbeat = heartbeat
        self.tasks = tasks
        self.dispatcher = dispatcher
        self.budget = budget
        self.gh = gh
        self.run = run
        self.clock = clock
        self.sleep = sleep
        self.log = log or (lambda s: None)
        self.attempts = attempts or {}
        self.frozen = frozen or {}
        self.pairs = pairs
        self.resumed = resumed or []
        self.guard = guard
        self.trials: list[Trial] = []
        self.stopped_for_budget = False
        self.guidance_drift = ""
        self.operator_stop = ""
        self.job_dir = os.path.join(cfg.reports_dir, "evals", cfg.job_id)
        self.started_at = 0.0
        self.finished_at = 0.0

    # -- lifecycle
    def queue(self) -> list[tuple[Task, int]]:
        """Repeats of one task are spread apart so a budget stop leaves every task with a
        comparable number of repeats, not the first tasks with all of theirs and the
        last with none."""
        if self.pairs is not None:
            return list(self.pairs)
        return [(t, k) for k in range(1, self.cfg.repeats + 1) for t in self.tasks]

    def run_all(self) -> list[Trial]:
        queue = self.queue()
        in_flight: list[tuple[Task, Trial]] = []
        waiting_for_budget = False
        self.started_at = self.clock()
        by_id = {t.id: t for t in self.tasks}
        for row in self.resumed:
            trial = Trial.from_public(row, self.started_at)
            self.trials.append(trial)
            self.budget.refresh(trial.session_id)
            if review_pipeline(self.cfg.pipeline) and trial.status != RUNNING and trial.task_id in by_id:
                self._reviewer_a_cost(by_id[trial.task_id], trial)
            if trial.status == RUNNING:
                in_flight.append((by_id[trial.task_id], trial))
        self.started_at = min([self.started_at] + [t._started for t in self.trials])
        while queue or in_flight:
            stop = stop_reason(self.job_dir)
            if stop:
                self._stop(stop, queue, in_flight)
                queue, in_flight = [], []
                break
            while queue and len(in_flight) < self.cfg.concurrency:
                # A running trial's spend grows; read it again before deciding.
                for _task, running in in_flight:
                    self.budget.refresh(running.session_id)
                ok, why = self.budget.can_dispatch()
                drift = self.guard() if ok and self.guard else None
                if not ok and in_flight:
                    # A running trial holds at least the estimate, and its hold drops to
                    # its real cost when it ends, so the refusal can clear: wait for it.
                    if not waiting_for_budget:
                        self.log(f"{why}; waiting for a running trial to end")
                    waiting_for_budget = True
                    break
                waiting_for_budget = False
                if not ok or drift:
                    why = drift or why
                    self.log(f"{why}; not dispatching the remaining {len(queue)} trial(s)")
                    for t, k in queue:
                        self.trials.append(self._new_trial(t, k, status=SKIPPED, reason=why))
                    queue = []
                    if drift:
                        self.guidance_drift = drift
                    else:
                        self.stopped_for_budget = True
                    break
                task, repeat = queue.pop(0)
                trial = self._dispatch(task, repeat)
                self.trials.append(trial)
                if trial.status == RUNNING:
                    in_flight.append((task, trial))
            if not in_flight:
                continue
            self.heartbeat()
            self.sleep(self.cfg.poll_interval_sec)
            in_flight = [(task, trial) for task, trial in in_flight if not self._poll(task, trial)]
        self.finished_at = self.clock()
        for trial in self.trials:
            if trial.session_id:
                trial.cost_usd = self.budget.refresh(trial.session_id)
        return self.trials

    def _stop(self, why: str, queue: list[tuple[Task, int]], in_flight: list[tuple[Task, Trial]]) -> None:
        """End the job on the operator's stop marker: the trials never dispatched are
        skipped, and the ones still running are left to finish in the eval group but no
        longer awaited, so they end unknown (a `--retry-from` job can run them again)."""
        self.operator_stop = why
        self.log(f"{why}; not dispatching the remaining {len(queue)} trial(s) and not waiting for the "
                 f"{len(in_flight)} running")
        for t, k in queue:
            self.trials.append(self._new_trial(t, k, status=SKIPPED, reason=why))
        for _task, trial in in_flight:
            self._finish(trial, UNKNOWN, None, f"{why} while the trial ran")

    def prompt(self, task: Task, repeat: int) -> str:
        """The trial's prompt for the job's pipeline."""
        if review_pipeline(self.cfg.pipeline):
            return build_reviewer_a_prompt(task, repeat, self.cfg.job_id, self.cfg.inputs_mount,
                                           (self.frozen.get("guidance") or {}).get("id") or "",
                                           self.cfg.answer_cap_chars, self.cfg.pipeline)
        return build_prompt(task, repeat, self.cfg.trial_repos.get(trial_key(task.id, repeat), ""), self.cfg.job_id)

    def _reviewer_a_cost(self, task: Task, trial: Trial) -> None:
        """Add the nested CLI costs reviewer-a.json records (Reviewer A's, and Reviewer C's when it
        ran) to the trial's session, and keep the pipeline's run files in the trial directory."""
        src = answer_dir(self.cfg.group_dir, task.id, trial.repeat)
        try:
            with open(os.path.join(src, REVIEWER_A_PROVENANCE), encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            doc = {}
        doc = doc if isinstance(doc, dict) else {}
        usd = [u for u in (doc.get("nested_cost_usd"), (doc.get("clarity") or {}).get("nested_cost_usd"))
               if isinstance(u, (int, float))]
        if usd:
            self.budget.add_extra(trial.session_id, float(sum(usd)))
        dest = os.path.join(self.job_dir, "trials", trial.trial_name, "agent")
        for rel in REVIEWER_A_ARTIFACTS + REVIEWER_C_ARTIFACTS:
            if os.path.isfile(os.path.join(src, rel)):
                out = os.path.join(dest, rel if rel in REVIEWER_C_ARTIFACTS else os.path.basename(rel))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                shutil.copyfile(os.path.join(src, rel), out)

    def _new_trial(self, task: Task, repeat: int, **kw) -> Trial:
        attempt = self.attempts.get(trial_id(task.id, repeat), 1)
        name = f"{trial_id(task.id, repeat)}__{attempt}-{uuid.uuid4().hex[:4]}"
        return Trial(task.id, repeat, name, attempt, task.kind, base_commit=task.base_commit, **kw)

    def _dispatch(self, task: Task, repeat: int) -> Trial:
        trial = self._new_trial(task, repeat)
        prompt = self.prompt(task, repeat)
        now = self.clock()
        trial._started = now
        trial.dispatched_at = iso(now)
        try:
            d = self.dispatcher.dispatch(task, repeat, prompt)
        except Exception as exc:  # noqa: BLE001 - a dispatch failure is a trial error, never a crash
            trial.status = ERROR
            trial.reason = f"dispatch failed: {exc}"
            trial.finished_at = iso(now)
            trial.duration_sec = 0.0
            self.log(f"{trial.trial_id}: {trial.reason}")
            self._journal(trial)
            return trial
        trial.session_id, trial.series_id = d.session_id, d.series_id
        trial.status = RUNNING
        self.budget.refresh(trial.session_id)
        self.log(f"{trial.trial_id}: dispatched as session {trial.session_id or '?'} ({trial.series_id or '?'})")
        self._journal(trial)
        return trial

    def _finish(self, trial: Trial, status: str, reward: float | None, reason: str) -> None:
        now = self.clock()
        trial.status = status
        trial.reward = reward
        trial.reason = reason
        trial.finished_at = iso(now)
        trial.duration_sec = round(now - trial._started, 1)
        trial.cost_usd = self.budget.finish(trial.session_id)
        self.log(f"{trial.trial_id}: {status} reward={reward} ({reason})")
        self._write_trial(trial)
        self._journal(trial)

    def _poll(self, task: Task, trial: Trial) -> bool:
        """True when the trial is finished (scored, unknown, timed out or errored)."""
        elapsed = self.clock() - trial._started
        verifier_dir = os.path.join(self.job_dir, "trials", trial.trial_name, "verifier")
        answer_settling = False
        if task.kind in FILE_KINDS:
            answer = poll_triage(self.cfg.group_dir, task, trial.repeat, not_before=trial._started)
            if answer is not None:
                # The agent may rewrite its answer moments after the first version
                # appears, so a version is scored only once two consecutive polls
                # read it unchanged. The poll that first sees an answer does not time
                # the trial out: a resumed trial meets its answer only after its
                # timeout has already passed.
                sig = json.dumps(answer, sort_keys=True)
                if sig != trial._answer_sig:
                    answer_settling = not trial._answer_sig
                    trial._answer_sig = sig
                    answer = None
            if answer is not None:
                trial.answer = answer
                if review_pipeline(self.cfg.pipeline):
                    self._reviewer_a_cost(task, trial)
                if "error" in answer and not {"subsystem", "severity", "next_step", "labels", "reply", "findings"} & set(answer):
                    self._finish(trial, ERROR, 0.0, f"agent reported: {str(answer.get('error'))[:200]}")
                    return True
                answer_file = os.path.join(answer_dir(self.cfg.group_dir, task.id, trial.repeat), "answer.json")
                reward, why = score_triage(task, answer_file, verifier_dir, self.run, self.cfg.judge_model)
                trial.judge_model = verifier_judge_model(verifier_dir)
                if task.kind == "review":
                    try:
                        if sent := shadow_review_judge(task, answer, verifier_dir, self.cfg.bank):
                            self.log(f"{trial.trial_id}: {sent} judged pairs sent to the shadow decision model")
                    except Exception as exc:  # noqa: BLE001 - the shadow judge never changes a score
                        self.log(f"{trial.trial_id}: shadow decision judge skipped: {exc}")
                if reward is not None and self.cfg.answer_cap_chars and task.kind == "review":
                    # The cap is a gate failure, not a quality judgement: in production the
                    # review-length gate refuses the post, so the review never reaches anyone.
                    chars = review_text_chars(answer)
                    if chars > self.cfg.answer_cap_chars:
                        reward = 0.0
                        self._write_reward(verifier_dir, 0.0)
                        why = (f"{why}; over the {self.cfg.answer_cap_chars:,}-character cap "
                               f"({chars:,} characters of review text): scored 0 as a gate failure")
                self._finish(trial, SCORED if reward is not None else UNKNOWN, reward, why)
                return True
        else:
            self._follow_head(task, trial)
            if trial.pr is None:
                answer = poll_triage(self.cfg.group_dir, task, trial.repeat, not_before=trial._started)
                if answer is not None and "error" in answer:
                    self._finish(trial, ERROR, 0.0, f"agent reported: {str(answer.get('error'))[:200]}")
                    return True
            elif self._score_head(trial, verifier_dir, elapsed >= task.agent_timeout_sec):
                return True
        if elapsed >= task.agent_timeout_sec and not answer_settling:
            self._finish(trial, TIMEOUT, 0.0 if trial.pr is None else None,
                         f"no {'answer' if task.kind in FILE_KINDS else 'CI verdict'} within {task.agent_timeout_sec}s")
            return True
        return False

    def _follow_head(self, task: Task, trial: Trial) -> None:
        """Read the trial's PR again and move the trial to its current head. A fixer
        agent may push again after CI fails on its first head, so the PR is read on every
        poll, and a new head restarts the CI grace and the settle window of `_score_head`."""
        try:
            pr = poll_fixer(self.gh, self.cfg.trial_repos[trial_key(task.id, trial.repeat)], task, trial.repeat,
                            self.cfg.job_id,
                            not_before=trial._started)
        except RuntimeError as exc:
            self.log(f"{trial.trial_id}: poll failed: {exc}")
            return
        if pr is None or (trial.pr is not None and pr.get("head_sha") == trial.pr.get("head_sha")):
            return
        found = "new head" if trial.pr is not None else "found"
        trial.pr, trial._head_seen_at, trial._verdict_at = pr, self.clock(), 0.0
        self.log(f"{trial.trial_id}: PR #{pr.get('number')} {found} "
                 f"({pr.get('head_ref')} at {str(pr.get('head_sha'))[:8]})")

    def _score_head(self, trial: Trial, verifier_dir: str, timed_out: bool) -> bool:
        """Score the CI verdict of the trial's current PR head when the agent is done with
        that head; True when the trial is finished. The runner cannot see whether the agent
        session is still working, so a green or red verdict counts only after it has stood
        on an unchanged head for `head_settle_sec`, or once the agent's time is up. A push
        in between moves the score to the new head. A head that never gets a check run is
        unknown after `ci_grace_sec`; once it has a verdict, a later "none" is a read error."""
        now = self.clock()
        sha = trial.pr.get("head_sha") or ""
        repo = self.cfg.trial_repos[trial_key(trial.task_id, trial.repeat)]
        verdict, why = repo_ci(self.gh, repo, sha, self.cfg.ci_check)
        why = f"head {sha[:8]}: {why}"
        if verdict in ("green", "red"):
            trial._verdict_at = trial._verdict_at or now
            if timed_out or now - trial._verdict_at >= self.cfg.head_settle_sec:
                reward = 1.0 if verdict == "green" else 0.0
                self._write_reward(verifier_dir, reward)
                self._finish(trial, SCORED, reward, why)
                return True
        elif verdict == "none" and not trial._verdict_at and now - trial._head_seen_at >= self.cfg.ci_grace_sec:
            self._finish(trial, UNKNOWN, None, why + "; the scorer cannot tell green from red without them")
            return True
        return False

    # -- output
    def _journal(self, trial: Trial) -> None:
        """Append the trial's current state to journal.jsonl, the record `--resume` reads
        when this run dies before the job files are written."""
        os.makedirs(self.job_dir, exist_ok=True)
        with open(os.path.join(self.job_dir, JOURNAL), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(trial.public(), sort_keys=True) + "\n")

    def _write_reward(self, verifier_dir: str, reward: float) -> None:
        os.makedirs(verifier_dir, exist_ok=True)
        with open(os.path.join(verifier_dir, "reward.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"{reward}\n")

    def _write_trial(self, trial: Trial) -> None:
        """Harbor-style trial directory: config.json (task + hidden metadata + the frozen
        settings), result.json (verdict), verifier/reward.txt (the number)."""
        task = next((t for t in self.tasks if t.id == trial.task_id), None)
        tdir = os.path.join(self.job_dir, "trials", trial.trial_name)
        os.makedirs(os.path.join(tdir, "verifier"), exist_ok=True)
        config = {
            "trial_name": trial.trial_name, "trial_id": trial.trial_id, "repeat": trial.repeat,
            "task": {"id": trial.task_id, "path": task.dir if task else None, "kind": trial.kind,
                     "base_commit": trial.base_commit, "manifest": task.manifest if task else {},
                     "metadata": task.metadata if task else {}},
            "agent": {"name": self.cfg.group, "variant": self.cfg.variant, **self.frozen},
            "job_id": self.cfg.job_id, "attempt": trial.attempt,
        }
        _write_json(os.path.join(tdir, "config.json"), config)
        result = {
            "trial_name": trial.trial_name, "trial_id": trial.trial_id, "task_id": trial.task_id,
            "repeat": trial.repeat, "status": trial.status,
            "started_at": trial.dispatched_at, "finished_at": trial.finished_at,
            "verifier_result": {"rewards": {"reward": trial.reward}} if trial.reward is not None else None,
            "exception_info": None if trial.status == SCORED else {"type": trial.status, "message": trial.reason},
            "agent_info": {"session_id": trial.session_id, "series_id": trial.series_id, "cost_usd": trial.cost_usd},
            "pr": trial.pr, "answer": trial.answer,
        }
        _write_json(os.path.join(tdir, "result.json"), result)
        if trial.reward is not None and not os.path.isfile(os.path.join(tdir, "verifier", "reward.txt")):
            self._write_reward(os.path.join(tdir, "verifier"), trial.reward)


def _write_json(path: str, doc) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, sort_keys=True)
        fh.write("\n")


# --------------------------------------------------------------------------- statistics


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 4) if xs else None


def aggregate_tasks(trials: list[dict], gap: float = 1e-9) -> dict[str, dict]:
    """Per-task view over the repeats: mean, pass@k (any repeat with reward 1), min, max,
    the repeat count, how many repeats produced a reward, and `low_signal` when the
    scored repeats disagree by more than `gap` (the task's answer depends on the draw,
    so a single difference on it says little); see LOW_SIGNAL_GAP for the gap per kind."""
    by: dict[str, list[dict]] = {}
    for t in trials:
        by.setdefault(t["task_id"], []).append(t)
    out: dict[str, dict] = {}
    for tid, ts in sorted(by.items()):
        rewards = [t["reward"] for t in ts if t.get("reward") is not None]
        out[tid] = {
            "task_id": tid, "repeats": len(ts), "scored": len(rewards),
            "mean": _mean(rewards), "min": min(rewards) if rewards else None, "max": max(rewards) if rewards else None,
            "pass_at_k": (1.0 if any(r >= 1.0 for r in rewards) else 0.0) if rewards else None,
            "k": len(ts),
            "stdev": round(statistics.pstdev(rewards), 4) if len(rewards) > 1 else None,
            "low_signal": len(rewards) > 1 and (max(rewards) - min(rewards)) > gap,
            "base_commit": next((t.get("base_commit") for t in ts if t.get("base_commit")), None),
        }
    return out


def bootstrap_ci(diffs: list[float], samples: int = BOOTSTRAP_SAMPLES, seed: int = BOOTSTRAP_SEED,
                 level: float = 0.95) -> tuple[float, float] | None:
    """Percentile bootstrap interval of the mean over tasks, seeded so a report is
    reproducible from its inputs."""
    if len(diffs) < 2:
        return None
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(rng.choice(diffs) for _ in range(n)) / n for _ in range(samples))
    lo = means[math.floor((1 - level) / 2 * (samples - 1))]
    hi = means[math.ceil((1 - (1 - level) / 2) * (samples - 1))]
    return round(lo, 4), round(hi, 4)


def compare_jobs(baseline: list[dict], variant: list[dict], gap: float = 1e-9) -> dict:
    """Paired comparison: for every task scored in both jobs, variant mean over repeats
    minus baseline mean over repeats; the mean paired difference with a bootstrap 95%
    interval over tasks; win/loss/tie counts; the low-signal tasks; `smoke_signal` when
    fewer than SMOKE_SIGNAL_TASKS tasks were paired; and `judge_mismatch` when the
    trials of the two jobs name more than one judge model between them, because a
    judge change moves every score and the difference would no longer be the variant's."""
    b, v = aggregate_tasks(baseline, gap), aggregate_tasks(variant, gap)
    judges = {side: sorted({t["judge_model"] for t in ts if t.get("judge_model")})
              for side, ts in (("baseline", baseline), ("variant", variant))}
    common = sorted(tid for tid in set(b) & set(v) if b[tid]["mean"] is not None and v[tid]["mean"] is not None)
    rows = []
    for tid in common:
        rows.append({"task_id": tid, "baseline": b[tid]["mean"], "variant": v[tid]["mean"],
                     "delta": round(v[tid]["mean"] - b[tid]["mean"], 4),
                     "baseline_pass_at_k": b[tid]["pass_at_k"], "variant_pass_at_k": v[tid]["pass_at_k"],
                     "low_signal": bool(b[tid]["low_signal"] or v[tid]["low_signal"])})
    diffs = [r["delta"] for r in rows]
    ci = bootstrap_ci(diffs)
    return {
        "tasks_compared": len(common),
        "smoke_signal": len(common) < SMOKE_SIGNAL_TASKS,
        "baseline_mean": _mean([r["baseline"] for r in rows]), "variant_mean": _mean([r["variant"] for r in rows]),
        "paired_delta_mean": _mean(diffs),
        "paired_delta_ci95": list(ci) if ci else None,
        "significant": bool(ci and (ci[0] > 0 or ci[1] < 0)),
        "bootstrap": {"samples": BOOTSTRAP_SAMPLES, "seed": BOOTSTRAP_SEED},
        "wins": sum(1 for d in diffs if d > 0), "losses": sum(1 for d in diffs if d < 0),
        "ties": sum(1 for d in diffs if d == 0),
        "low_signal_tasks": sorted(r["task_id"] for r in rows if r["low_signal"]),
        "judge_models": judges,
        "judge_mismatch": bool(judges["baseline"] and judges["variant"]
                               and len(set(judges["baseline"]) | set(judges["variant"])) > 1),
        "rows": rows,
        "baseline_only": sorted(set(b) - set(v)), "variant_only": sorted(set(v) - set(b)),
    }


# --------------------------------------------------------------------------- report


def summarize(cfg: JobConfig, trials: list[Trial], budget: Budget, started_at: float, finished_at: float,
              stopped_for_budget: bool, frozen: dict) -> dict:
    public = [t.public() for t in trials]
    tasks = aggregate_tasks(public, LOW_SIGNAL_GAP.get(cfg.kind, 1e-9))
    costs = [t.cost_usd for t in trials if t.cost_usd is not None]
    return {
        "schema": SCHEMA, "job_id": cfg.job_id, "kind": cfg.kind, "variant": cfg.variant, "pipeline": cfg.pipeline,
        "group": cfg.group,
        "trial_repos": cfg.trial_repos, "bank": cfg.bank, "repeats": cfg.repeats,
        "started_at": iso(started_at), "finished_at": iso(finished_at),
        "duration_sec": round(finished_at - started_at, 1),
        **headline(public, tasks, stopped_for_budget),
        "cost_usd": round(sum(costs), 4) if costs else None,
        "cost_known_sessions": len(costs),
        "cost_signal": ("ncl cost-cap status" + (" + nested review CLI" if budget.extra else "")
                        if budget.cost_signal_seen else "none (fallback per-trial estimate)"),
        "cost_committed_usd": round(budget.committed_usd(), 4),
        "cost_estimate_usd": round(budget.estimate_usd(), 4),
        "budget_usd": cfg.budget_usd, "stopped_for_budget": stopped_for_budget,
        "concurrency": cfg.concurrency, "compare": cfg.compare, "compare_job": cfg.compare,
        "retry_from": cfg.retry_from, "answer_cap_chars": cfg.answer_cap_chars,
        "frozen": frozen,
    }


def headline(trials: list[dict], tasks: dict[str, dict], stopped_for_budget: bool) -> dict:
    """The counts and means a job report leads with, from the public trial dicts and
    their task aggregates. `summarize` uses it when a job ends and `rebuild_job` when the
    files are regenerated from the trial directories, so both paths agree on what
    "scored", "mean reward" and "status" mean."""
    scored = [t for t in trials if t["status"] == SCORED]
    with_reward = [t for t in trials if t.get("reward") is not None]
    dispatched = [t for t in trials if t["status"] != SKIPPED]
    task_means = [a["mean"] for a in tasks.values() if a["mean"] is not None]
    pass_k = [a["pass_at_k"] for a in tasks.values() if a["pass_at_k"] is not None]
    return {
        "tasks": len(tasks), "trials": len(trials), "dispatched": len(dispatched), "scored": len(scored),
        "unknown": sum(1 for t in trials if t["status"] == UNKNOWN),
        "timeouts": sum(1 for t in trials if t["status"] == TIMEOUT),
        "errors": sum(1 for t in trials if t["status"] == ERROR),
        "skipped": sum(1 for t in trials if t["status"] == SKIPPED),
        "mean_reward": _mean(task_means),
        "trial_mean_reward": _mean([t["reward"] for t in with_reward]),
        "pass_at_k": _mean(pass_k),
        "pass_rate": _mean([1.0 if t["reward"] >= 1.0 else 0.0 for t in with_reward]),
        "low_signal_tasks": sum(1 for a in tasks.values() if a["low_signal"]),
        "status": "complete" if trials and all(t["status"] == SCORED for t in trials) else
                  ("stopped" if stopped_for_budget or not dispatched else "partial"),
    }


def load_journal(reports_dir: str, job_id: str) -> dict[str, dict]:
    """The last journal row of every trial id the job dispatched, keyed by trial id; an
    empty dict when the job has no journal."""
    p = os.path.join(reports_dir, "evals", job_id, JOURNAL)
    rows: dict[str, dict] = {}
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    row = json.loads(line)
                    rows[row["trial_id"]] = row
    return rows


def load_trials(reports_dir: str, job_id: str) -> list[dict]:
    p = os.path.join(reports_dir, "evals", job_id, "trials.jsonl")
    out = []
    if not os.path.isfile(p):
        return out
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def render_html(summary: dict, trials: list[dict], tasks: dict[str, dict], compare: dict | None,
                baseline_id: str | None, note: str | None = None) -> str:
    e = html.escape

    def fmt(v):
        if v is None:
            return "—"
        return f"{v:.2f}" if isinstance(v, float) else str(v)

    frozen = summary.get("frozen") or {}
    model = ((frozen.get("group") or {}).get("model") or {})
    head = [
        ("job", summary["job_id"]), ("kind", summary["kind"]), ("variant", summary["variant"]),
        ("group", summary["group"]), ("repeats", summary["repeats"]),
        ("tasks / trials", f"{summary['tasks']} / {summary['trials']}"), ("scored trials", summary["scored"]),
        ("mean reward (task means)", fmt(summary["mean_reward"])), ("pass@k", fmt(summary["pass_at_k"])),
        ("low-signal tasks", summary["low_signal_tasks"]),
        ("cost USD", fmt(summary["cost_usd"])), ("cost signal", summary["cost_signal"]),
        ("budget USD", fmt(summary["budget_usd"])), ("stopped for budget", summary["stopped_for_budget"]),
        ("model id", model.get("model_id") or f"unresolved ({model.get('alias') or '?'})"),
        ("guidance", (frozen.get("guidance") or {}).get("id") or "—"),
        ("judge model", frozen.get("judge_model") or "the verifier's default"),
        ("duration s", summary["duration_sec"]), ("status", summary["status"]),
    ]
    out = [
        "<!doctype html><meta charset='utf-8'><title>eval scorecard {}</title>".format(e(summary["job_id"])),
        ("<style>body{font:14px system-ui,sans-serif;margin:2rem;color:#222}table{border-collapse:collapse;margin:1rem 0}"
        "td,th{border:1px solid #ccc;padding:.3rem .6rem;text-align:left}th{background:#f3f3f3}"
        ".ok{color:#1a7f37}.bad{color:#b42318}.na{color:#777}.flag{color:#9a6700;font-weight:600}</style>"),
        f"<h1>Eval scorecard — {e(summary['job_id'])}</h1>",
    ]
    if note:
        out.append(f"<p class='flag'>{e(note)}</p>")
    out.append("<table>" + "".join(f"<tr><th>{e(str(k))}</th><td>{e(str(v))}</td></tr>" for k, v in head) + "</table>")
    if compare is not None:
        out.append(f"<h2>Baseline {e(baseline_id or '')} vs variant {e(summary['variant'])}</h2>")
        if compare["smoke_signal"]:
            out.append(f"<p class='flag'>smoke-signal: only {compare['tasks_compared']} tasks paired "
                       f"(fewer than {SMOKE_SIGNAL_TASKS}); treat the difference as a hint, not a result.</p>")
        if compare.get("judge_mismatch"):
            jm = compare["judge_models"]
            out.append(f"<p class='flag'>judge-mismatch: baseline scored by {e(', '.join(jm['baseline']))}, variant by "
                       f"{e(', '.join(jm['variant']))}; the difference mixes the variant with the judge.</p>")
        ci = compare["paired_delta_ci95"]
        out.append("<table><tr><th>tasks paired</th><th>baseline mean</th><th>variant mean</th>"
                   "<th>paired Δ mean</th><th>Δ 95% CI (bootstrap)</th><th>wins</th><th>losses</th><th>ties</th></tr>"
                   f"<tr><td>{compare['tasks_compared']}</td><td>{fmt(compare['baseline_mean'])}</td>"
                   f"<td>{fmt(compare['variant_mean'])}</td><td>{fmt(compare['paired_delta_mean'])}</td>"
                   f"<td>{(f'[{fmt(ci[0])}, {fmt(ci[1])}]') if ci else '—'}</td>"
                   f"<td>{compare['wins']}</td><td>{compare['losses']}</td><td>{compare['ties']}</td></tr></table>")
        out.append("<table><tr><th>task</th><th>baseline mean</th><th>variant mean</th><th>Δ</th><th>signal</th></tr>")
        for r in compare["rows"]:
            cls = "ok" if r["delta"] > 0 else ("bad" if r["delta"] < 0 else "na")
            flag = "<span class='flag'>low-signal</span>" if r["low_signal"] else ""
            out.append(f"<tr><td>{e(r['task_id'])}</td><td>{fmt(r['baseline'])}</td><td>{fmt(r['variant'])}</td>"
                       f"<td class='{cls}'>{fmt(r['delta'])}</td><td>{flag}</td></tr>")
        out.append("</table>")
    out.append("<h2>Tasks</h2><table><tr><th>task</th><th>repeats</th><th>scored</th><th>mean</th><th>pass@k</th>"
               "<th>min</th><th>max</th><th>signal</th><th>base commit</th></tr>")
    for a in tasks.values():
        flag = "<span class='flag'>low-signal</span>" if a["low_signal"] else ""
        out.append(f"<tr><td>{e(a['task_id'])}</td><td>{a['repeats']}</td><td>{a['scored']}</td><td>{fmt(a['mean'])}</td>"
                   f"<td>{fmt(a['pass_at_k'])}</td><td>{fmt(a['min'])}</td><td>{fmt(a['max'])}</td><td>{flag}</td>"
                   f"<td>{e(str(a['base_commit'] or '')[:12])}</td></tr>")
    out.append("</table>")
    out.append("<h2>Trials</h2><table><tr><th>trial</th><th>attempt</th><th>status</th><th>reward</th>"
               "<th>duration s</th><th>cost USD</th><th>PR</th><th>reason</th></tr>")
    for t in trials:
        cls = "na" if t.get("reward") is None else ("ok" if t["reward"] >= 1.0 else "bad")
        pr = t.get("pr") or {}
        link = f"<a href='{e(str(pr.get('url')))}'>#{e(str(pr.get('number')))}</a>" if pr.get("url") else "—"
        out.append(f"<tr><td>{e(t['trial_id'])}</td><td>{t.get('attempt', 1)}</td><td>{e(t['status'])}</td>"
                   f"<td class='{cls}'>{fmt(t.get('reward'))}</td><td>{fmt(t.get('duration_sec'))}</td>"
                   f"<td>{fmt(t.get('cost_usd'))}</td><td>{link}</td><td>{e(str(t.get('reason') or ''))}</td></tr>")
    out.append("</table>")
    return "\n".join(out) + "\n"


def compare_with_baseline(reports_dir: str, baseline_id: str | None, trials: list[dict], gap: float,
                          summary: dict) -> dict | None:
    """The paired comparison against `baseline_id`'s trials.jsonl, also stored on the
    summary without its per-task rows; None when the job has no baseline."""
    if not baseline_id:
        return None
    compare = compare_jobs(load_trials(reports_dir, baseline_id), trials, gap)
    summary["compare_result"] = {k: v for k, v in compare.items() if k != "rows"}
    return compare


def write_job_files(job_dir: str, summary: dict, trials: list[dict], tasks: dict[str, dict],
                    compare: dict | None, baseline_id: str | None, note: str | None = None) -> None:
    """The files derived from the trials: trials.jsonl, job.json, result.json and
    scorecard.html. Written when a job ends and again by `rebuild_job`; config.json,
    latest.json and history.log belong to the job run alone."""
    os.makedirs(job_dir, exist_ok=True)
    with open(os.path.join(job_dir, "trials.jsonl"), "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(t, sort_keys=True) + "\n" for t in trials)
    _write_json(os.path.join(job_dir, "job.json"), {**summary, "task_results": tasks, "trial_results": trials,
                                                     "compare": compare})
    _write_json(os.path.join(job_dir, "result.json"), {
        "id": summary["job_id"], "started_at": summary["started_at"], "finished_at": summary["finished_at"],
        "n_total_trials": summary["trials"], "stats": {
            "n_trials": summary["trials"], "n_errors": summary["errors"] + summary["timeouts"],
            "evals": {summary["kind"]: {"metrics": [{"mean": summary["mean_reward"],
                                                     "pass_at_k": summary["pass_at_k"]}],
                                        "n_trials": summary["scored"]}},
        },
    })
    with open(os.path.join(job_dir, "scorecard.html"), "w", encoding="utf-8") as fh:
        fh.write(render_html(summary, trials, tasks, compare, baseline_id, note))


def job_config(cfg: JobConfig, frozen: dict) -> dict:
    """The Harbor-style config.json of a job. A job writes it before its first dispatch
    and again at its end; `--resume` compares it with the resuming run's settings."""
    return {
        "job_name": cfg.job_id,
        "agents": [{"name": cfg.group, "variant": cfg.variant, "pipeline": cfg.pipeline, **frozen}],
        "datasets": [{"path": cfg.bank, "kind": cfg.kind}], "n_concurrent_trials": cfg.concurrency,
        "n_attempts": cfg.repeats, "budget_usd": cfg.budget_usd,
    }


def resume_conflicts(saved: dict, now: dict) -> list[str]:
    """The settings in which a resuming run's config.json differs from the one the job
    started with; a job resumed under another kind, group, variant, repeat count, model or
    guidance would mix two experiments in one report."""
    def pick(c: dict) -> dict:
        agent = (c.get("agents") or [{}])[0]
        return {"kind": (c.get("datasets") or [{}])[0].get("kind"), "group": agent.get("name"),
                "variant": agent.get("variant"), "pipeline": agent.get("pipeline") or "direct",
                "repeats": c.get("n_attempts"),
                "model": ((agent.get("group") or {}).get("model") or {}).get("model_id"),
                "guidance": (agent.get("guidance") or {}).get("id")}
    a, b = pick(saved), pick(now)
    return [f"{k}: started with {a[k]!r}, now {b[k]!r}" for k in a if a[k] != b[k]]


def write_job(cfg: JobConfig, job: EvalJob) -> dict:
    trials = [t.public() for t in job.trials]
    summary = summarize(cfg, job.trials, job.budget, job.started_at, job.finished_at, job.stopped_for_budget,
                        job.frozen)
    if job.guidance_drift:
        summary.update(guidance_drift=job.guidance_drift, status="stopped")
    if job.operator_stop:
        summary.update(operator_stop=job.operator_stop, status="stopped")
    gap = LOW_SIGNAL_GAP.get(cfg.kind, 1e-9)
    tasks = aggregate_tasks(trials, gap)
    compare = compare_with_baseline(cfg.reports_dir, cfg.compare, trials, gap, summary)
    job_dir = job.job_dir
    os.makedirs(job_dir, exist_ok=True)
    # Harbor-style job files next to the trial directories.
    _write_json(os.path.join(job_dir, "config.json"), job_config(cfg, job.frozen))
    write_job_files(job_dir, summary, trials, tasks, compare, cfg.compare,
                    job.operator_stop or job.guidance_drift or None)
    _write_json(os.path.join(cfg.reports_dir, "evals", "latest.json"), summary)
    with open(os.path.join(cfg.reports_dir, "evals", "history.log"), "a", encoding="utf-8") as fh:
        fh.write(f"{summary['finished_at']} {cfg.job_id} kind={cfg.kind} variant={cfg.variant} tasks={summary['tasks']} "
                 f"trials={summary['trials']} scored={summary['scored']} mean={summary['mean_reward']} "
                 f"pass@k={summary['pass_at_k']} cost={summary['cost_usd']} status={summary['status']}\n")
    return summary


RESCORED_REASON = "re-scored from verifier/reward.txt after the job closed"


def patch_rescored_trials(job_dir: str, trials: list[dict]) -> int:
    """Give every trial that ended without a reward (and was dispatched) the reward its
    trial directory now holds in verifier/reward.txt, the way a re-score after the job
    writes it; returns how many trials changed. A trial whose directory has no reward
    file keeps its state."""
    patched = 0
    for t in trials:
        if t.get("reward") is not None or t.get("status") == SKIPPED:
            continue
        pattern = os.path.join(job_dir, "trials", glob.escape(t["trial_id"]) + "__*", "verifier", "reward.txt")
        hits = sorted(glob.glob(pattern))
        if not hits:
            continue
        with open(hits[-1], encoding="utf-8") as fh:
            lines = [ln.strip() for ln in fh if ln.strip()]
        try:
            reward = float(lines[-1])
        except (ValueError, IndexError):
            continue
        t["reward"] = max(0.0, min(1.0, reward))
        t["status"] = SCORED
        t["reason"] = RESCORED_REASON
        patched += 1
    return patched


def baseline_from_scorecard(job_dir: str) -> str | None:
    """The baseline job id a page written before `compare_job` existed names in its
    comparison heading, or None."""
    try:
        with open(os.path.join(job_dir, "scorecard.html"), encoding="utf-8") as fh:
            m = re.search(r"<h2>Baseline (\S+) vs variant", fh.read())
    except OSError:
        return None
    return html.unescape(m.group(1)) if m else None


def rebuild_job(reports_dir: str, job_id: str, now: Callable[[], float] = time.time) -> dict | None:
    """Regenerate a finished job's derived files from its trial directories (the
    `report` mode). Trials re-scored after the job closed are counted, the task
    aggregates, the baseline comparison and the headline fields are recomputed with the
    same functions a job end uses, the previous page is kept as scorecard.prev.html, and
    the new page says when it was regenerated and how many trials were re-scored in all.
    Returns the new summary plus `rescored` (the trials this call changed), or None when
    the job has no job.json."""
    job_dir = os.path.join(reports_dir, "evals", job_id)
    job_path = os.path.join(job_dir, "job.json")
    if not os.path.isfile(job_path):
        return None
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    trials = load_trials(reports_dir, job_id)
    rescored = patch_rescored_trials(job_dir, trials)
    summary = {k: v for k, v in job.items() if k not in ("task_results", "trial_results", "compare")}
    baseline = summary.get("compare_job") or baseline_from_scorecard(job_dir)
    summary["compare_job"] = baseline
    gap = LOW_SIGNAL_GAP.get(summary.get("kind"), 1e-9)
    tasks = aggregate_tasks(trials, gap)
    summary.update(headline(trials, tasks, bool(summary.get("stopped_for_budget") or summary.get("guidance_drift")
                                                 or summary.get("operator_stop"))))
    compare = compare_with_baseline(reports_dir, baseline, trials, gap, summary)
    stamp = iso(now())
    # The page and job.json carry the total of trials re-scored since the job closed, so a
    # second report over the same directories writes the same files again.
    rescored_total = sum(1 for t in trials if t.get("reason") == RESCORED_REASON)
    summary["regenerated"] = {"at": stamp, "rescored_trials": rescored_total}
    page = os.path.join(job_dir, "scorecard.html")
    if os.path.isfile(page):
        with open(page, encoding="utf-8") as src, open(os.path.join(job_dir, "scorecard.prev.html"), "w",
                                                       encoding="utf-8") as dst:
            dst.write(src.read())
    note = (f"Regenerated {stamp} from the trial directories: {rescored_total} trial(s) re-scored after the job "
            f"closed. The previous page is kept as scorecard.prev.html.")
    write_job_files(job_dir, summary, trials, tasks, compare, baseline, note)
    return {**summary, "rescored": rescored}


def parse_report_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="eval_run.py report",
                                description="rebuild a finished job's files and scorecard from its trial directories")
    p.add_argument("job_id")
    p.add_argument("--reports", default=DEFAULT_REPORTS)
    p.add_argument("--quiet", action="store_true")
    return p.parse_args(argv)


def stop_main(argv: list[str]) -> int:
    """`eval_run.py stop <job id> [--reports DIR] [--reason TEXT]`: stop a job for good."""
    p = argparse.ArgumentParser(prog="eval_run.py stop", description="stop a job: the running runner ends at its "
                                "next poll and --resume refuses the job afterwards")
    p.add_argument("job_id")
    p.add_argument("--reports", default=DEFAULT_REPORTS)
    p.add_argument("--reason", default="stopped by the operator")
    args = p.parse_args(argv)
    path = write_stop(args.reports, args.job_id, args.reason)
    print(f"job {args.job_id}: stop marker written to {path}; a running runner stops at its next poll, and "
          f"--resume {args.job_id} is refused from now on. Trials already running finish on their own.")
    return 0


def report_main(argv: list[str]) -> int:
    args = parse_report_args(argv)
    log = (lambda s: None) if args.quiet else (lambda s: print(s, file=sys.stderr, flush=True))
    summary = rebuild_job(args.reports, args.job_id)
    if summary is None:
        log(f"no job {args.job_id} under {os.path.join(args.reports, 'evals')} (job.json missing)")
        return 2
    cr = summary.get("compare_result") or {}
    paired = (f", paired Δ {cr['paired_delta_mean']} CI {cr['paired_delta_ci95']} over {cr['tasks_compared']} task(s)"
              if cr else "")
    print(f"job {args.job_id}: report rebuilt — {summary['rescored']} trial(s) re-scored, scored "
          f"{summary['scored']}/{summary['trials']}, mean reward {summary['mean_reward']}, pass@k "
          f"{summary['pass_at_k']}{paired}; {os.path.join(args.reports, 'evals', args.job_id, 'scorecard.html')}")
    return 0


# --------------------------------------------------------------------------- main


def make_job_id(kind: str, variant: str, now: dt.datetime) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", variant.lower()).strip("-") or "run"
    return f"{now.strftime('%Y%m%d-%H%M%S')}-{kind}-{slug}"


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bank", required=True, help="checkout of slang-eval-tasks (MANIFEST.json at its root)")
    p.add_argument("--kind", required=True, choices=["triage", "fixer", "reply", "review"])
    p.add_argument("--group", required=True, help="the eval coworker's agent group: its id (ag-…) or its workspace folder")
    p.add_argument("--group-folder", help="the eval group's workspace folder (default: --group)")
    p.add_argument("--prod-groups-root", default=DEFAULT_PROD_GROUPS,
                   help="read-only mount of every group directory (default %(default)s)")
    p.add_argument("--group-dir", help="override: the eval group's directory (answers under <dir>/eval/)")
    p.add_argument("--limit", type=int, default=0, help="run at most N tasks (0 = all); repeats multiply this")
    p.add_argument("--repeats", type=int, help="independent runs per task (default: 3 triage, 2 fixer)")
    p.add_argument("--variant", default="baseline", help="label for this job (prompt/skill variant under test)")
    p.add_argument("--trial-repos", help="fixer: JSON file mapping each `<task id>-r<k>` to the `owner/name` "
                   "repository that trial works in (the bank's make_trial_repos.py writes it)")
    p.add_argument("--budget-usd", type=float, default=300.0)
    p.add_argument("--fallback-cost-usd", type=float, help="per-trial estimate when a session's cost is unknown "
                   "(default: 1.5 triage, 20 fixer, 3 review, 20 with --pipeline reviewer-a, 30 with reviewer-ac)")
    p.add_argument("--concurrency", type=int, default=2)
    p.add_argument("--poll-interval", type=float, default=30.0)
    p.add_argument("--ci-grace-sec", type=int, default=DEFAULT_CI_GRACE_SEC)
    p.add_argument("--head-settle-sec", type=int, default=DEFAULT_HEAD_SETTLE_SEC,
                   help="how long a fixer PR head's green or red verdict must stand before it is scored")
    p.add_argument("--judge-model", help="the judge model id every review/reply verdict of the job uses; give the same "
                   "id to jobs you compare (default: what the verifier picks from the forwarded model env)")
    p.add_argument("--ci-check", default=DEFAULT_CI_CHECK,
                   help="name of the check run that scores a fixer PR (default eval-ci); '' means every check run")
    p.add_argument("--reports", default=DEFAULT_REPORTS)
    p.add_argument("--compare", help="baseline job id to compare against (paired, bootstrap CI)")
    p.add_argument("--retry-from", help="job id whose timed-out / errored trials to re-run (one retry only)")
    p.add_argument("--expect-guidance", metavar="ID",
                   help="refuse to start unless the eval group's guidance fingerprint is this id (printed at start)")
    p.add_argument("--claude-dir", help="the eval group's .claude-shared, when mounted: its transcripts and Claude "
                   "state count as leftovers (eval_reset.py checks them on the host either way)")
    p.add_argument("--shared", default=DEFAULT_SHARED, help="the shared learnings and wiki mount (default %(default)s)")
    p.add_argument("--answer-cap-chars", type=int, default=0,
                   help="review kind: an answer whose review text (summary plus every finding comment) exceeds this "
                        "many characters scores 0 as a gate failure, the way the review-length gate refuses it in "
                        "production; 0 = no cap (baselines)")
    p.add_argument("--pipeline", choices=PIPELINES, default="direct",
                   help="review kind: 'direct' (the eval copy writes its own review) or 'reviewer-a' (the trial runs "
                        "the production Reviewer A pipeline on staged inputs; see the module doc)")
    p.add_argument("--inputs-dir", help="reviewer-a: where this runner stages each task's inputs (default "
                   "<reports>/evals/inputs)")
    p.add_argument("--inputs-mount", default=DEFAULT_INPUTS_MOUNT,
                   help="reviewer-a: where the eval group mounts --inputs-dir read-only (default %(default)s)")
    p.add_argument("--resume", metavar="JOB_ID",
                   help="continue an interrupted job: keep its finished trials, poll its running ones again and "
                        "dispatch only the trials it never dispatched (same arguments as the first run)")
    p.add_argument("--job-id")
    p.add_argument("--dry-run", action="store_true", help="list the trials and the ncl command; dispatch nothing")
    p.add_argument("--quiet", action="store_true")
    return p.parse_args(argv)


def select_retry(tasks: list[Task], previous: list[dict],
                 log: Callable[[str], None]) -> tuple[list[tuple[Task, int]], dict[str, int]]:
    """The (task, repeat) pairs of `previous` that timed out, errored or stayed unknown
    and have not been retried yet, with the attempt number each trial id gets. A trial
    already on its second attempt is left alone."""
    attempts: dict[str, int] = {}
    wanted: dict[str, set[int]] = {}
    for t in previous:
        if t.get("status") in (TIMEOUT, ERROR, UNKNOWN):
            attempt = int(t.get("attempt") or 1)
            repeat = int(t.get("repeat") or 1)
            tid = t.get("trial_id") or trial_id(t["task_id"], repeat)
            if attempt >= MAX_ATTEMPTS:
                log(f"{tid}: already attempted {attempt} time(s); not retried")
                continue
            attempts[tid] = attempt + 1
            wanted.setdefault(t["task_id"], set()).add(repeat)
    pairs = [(t, k) for t in tasks for k in sorted(wanted.get(t.id, ()))]
    return pairs, attempts


def main(argv: list[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    if raw and raw[0] == "report":
        return report_main(raw[1:])
    if raw and raw[0] == "stop":
        return stop_main(raw[1:])
    args = parse_args(raw)
    log = (lambda s: None) if args.quiet else (lambda s: print(s, file=sys.stderr, flush=True))
    now = dt.datetime.now(dt.timezone.utc)
    if args.resume and args.retry_from:
        log("--resume continues one job and --retry-from starts another; give one of them")
        return 2
    if args.pipeline != "direct" and args.kind != "review":
        log(f"--pipeline {args.pipeline} runs review trials; give --kind review")
        return 2
    job_id = args.resume or args.job_id or make_job_id(args.kind, args.variant, now)
    if args.kind == "fixer" and not FIXER_JOB_ID_RE.fullmatch(job_id):
        log(f"job id {job_id!r} is part of every trial's branch name; use letters, digits, '-' and '_' only")
        return 2
    try:
        group_id, folder = resolve_group(args.group)
    except RuntimeError as exc:
        # Without a group listing the value is used as given; a folder then fails at
        # dispatch with the CLI's own "FOREIGN KEY constraint failed" on every trial.
        group_id, folder = args.group, args.group_folder or args.group
        log(f"could not resolve --group {args.group!r} ({exc}); using it as the group id")
    group_dir = args.group_dir or os.path.join(args.prod_groups_root, args.group_folder or folder)
    repeats = args.repeats if args.repeats and args.repeats > 0 else DEFAULT_REPEATS[args.kind]
    cfg = JobConfig(
        job_id=job_id, kind=args.kind, group=group_id, group_dir=group_dir, bank=os.path.abspath(args.bank),
        variant=args.variant, budget_usd=args.budget_usd, concurrency=max(1, args.concurrency),
        limit=args.limit, repeats=repeats, poll_interval_sec=args.poll_interval, ci_grace_sec=args.ci_grace_sec, ci_check=args.ci_check or None,
        head_settle_sec=args.head_settle_sec,
        judge_model=args.judge_model or None,
        reports_dir=args.reports, compare=args.compare, retry_from=args.retry_from,
        answer_cap_chars=max(0, args.answer_cap_chars or 0), pipeline=args.pipeline, inputs_mount=args.inputs_mount,
    )
    tasks = load_bank(cfg.bank, cfg.kind, log)
    review = review_pipeline(cfg.pipeline)
    if review:
        missing = [t.id for t in tasks if not os.path.isfile(task_patch(t))]
        if missing:
            log(f"--pipeline {cfg.pipeline} needs environment/change.patch; missing for {', '.join(missing[:5])}")
            return 2
        for t in tasks:
            t.agent_timeout_sec = max(t.agent_timeout_sec, review["timeout_sec"])
    if args.limit > 0:
        tasks = tasks[:args.limit]
    attempts: dict[str, int] = {}
    pairs: list[tuple[Task, int]] | None = None
    if args.retry_from:
        pairs, attempts = select_retry(tasks, load_trials(cfg.reports_dir, args.retry_from), log)
        tasks = [t for t in tasks if any(p[0].id == t.id for p in pairs)]
    if not tasks:
        log(f"no {cfg.kind} tasks selected under {cfg.bank}")
        return 2
    if not os.path.isdir(group_dir) and not args.dry_run:
        log(f"eval group directory {group_dir} is not mounted; triage answers cannot be read")
        if cfg.kind in FILE_KINDS:
            return 2
    dispatcher = NclDispatcher(cfg.group)
    plan = pairs if pairs is not None else [(t, k) for k in range(1, repeats + 1) for t in tasks]
    if cfg.kind == "fixer":
        try:
            cfg.trial_repos = load_trial_repos(args.trial_repos or "", plan)
        except (OSError, ValueError) as exc:
            log(f"a fixer job needs --trial-repos with one repository per trial: {exc}")
            return 2
    resumed: list[dict] = []
    stopped = stop_reason(os.path.join(cfg.reports_dir, "evals", job_id))
    if stopped:
        log(f"job {job_id} was {stopped}; it is not resumed or restarted. Start a new job under another --job-id.")
        return 2
    if args.resume:
        journal = load_journal(cfg.reports_dir, job_id)
        planned = {trial_id(t.id, k) for t, k in plan}
        outside = sorted(set(journal) - planned)
        if not journal or outside:
            log(f"job {job_id} has no {JOURNAL} to resume" if not journal else
                f"job {job_id} dispatched trials this run does not plan ({', '.join(outside[:5])}); resume with "
                f"the first run's --kind, --limit and --repeats")
            return 2
        resumed = list(journal.values())
        plan = [(t, k) for t, k in plan if trial_id(t.id, k) not in journal]
        pairs = plan
        log(f"job {job_id}: resuming — {sum(r['status'] == RUNNING for r in resumed)} trial(s) still running, "
            f"{sum(r['status'] != RUNNING for r in resumed)} finished, {len(plan)} never dispatched")
    elif not args.dry_run and os.path.isfile(os.path.join(cfg.reports_dir, "evals", job_id, JOURNAL)):
        log(f"job {job_id} already ran; continue it with --resume {job_id} or pick another --job-id")
        return 2
    if cfg.kind in FILE_KINDS and not args.dry_run:
        stale = existing_answers(group_dir, plan)
        if stale:
            for p in stale[:10]:
                log(f"answer already present before dispatch: {p}")
            log(f"{len(stale)} planned answer path(s) already hold a file; move the previous job's "
                f"{os.path.join(group_dir, 'eval')} aside on the host before starting this job")
            return 2
    # A retry or a resume continues an earlier job, whose own leftovers are expected; a new
    # job starts only from a clean workspace and, with --expect-guidance, from the named
    # guidance. A resume must also find the guidance the job started with (resume_conflicts).
    continuing = args.retry_from or args.resume
    leftovers = [] if continuing else workspace_leftovers(group_dir, cfg.group, args.shared, args.claude_dir)
    stamp = reset_stamp(group_dir)
    if stamp is None and not continuing:
        leftovers.append(f"no {RESET_STAMP}: Claude Code's transcripts in the group's .claude-shared are not visible "
                         f"here; run eval_reset.py --reset on the host first")
    mentions = shared_mentions(args.shared, tasks)
    for tid, pages in sorted(mentions.items()):
        log(f"shared pages naming the pull request of {tid} (a trial can read them): {', '.join(pages[:3])}")
    guidance = guidance_fingerprint(group_dir)
    log(f"guidance {guidance['id']}: {json.dumps(guidance['files'], sort_keys=True)}")
    for item in leftovers[:20]:
        log(f"leftover from an earlier job: {item}")
    if len(leftovers) > 20:
        log(f"... and {len(leftovers) - 20} more leftover(s)")
    wrong_guidance = bool(args.expect_guidance) and guidance["id"] != args.expect_guidance
    if wrong_guidance:
        log(f"guidance is {guidance['id']}, not the expected {args.expect_guidance}")
    if (leftovers or wrong_guidance) and not args.dry_run:
        log("the eval group's workspace is not ready for this job; the operator moves the leftovers aside on the "
            "host (or restores the guidance), then the job starts again")
        return 2
    if review and not args.dry_run:
        inputs_dir = args.inputs_dir or os.path.join(cfg.reports_dir, "evals", "inputs")
        for t in tasks:
            stage_inputs(inputs_dir, job_id, t)
        log(f"staged the inputs of {len(tasks)} task(s) under {os.path.join(inputs_dir, job_id)}; the eval group reads "
            f"them at {os.path.join(cfg.inputs_mount, job_id)}")
    if args.dry_run:
        if cfg.answer_cap_chars:
            log(f"answer cap: a review answer over {cfg.answer_cap_chars:,} characters of review text scores 0")
        for t, k in plan:
            prompt = (build_reviewer_a_prompt(t, k, job_id, cfg.inputs_mount, guidance["id"], cfg.answer_cap_chars,
                                              cfg.pipeline) if review else
                      build_prompt(t, k, cfg.trial_repos.get(trial_key(t.id, k), ""), job_id))
            cmd = dispatcher.command(t, k, prompt)
            log(f"{trial_id(t.id, k)}: ncl {' '.join(cmd[:8])} --prompt <{len(cmd[-1])} chars> --json  "
                f"(timeout {t.agent_timeout_sec}s, base {t.base_commit or '?'})")
        return 0
    fallback = (args.fallback_cost_usd if args.fallback_cost_usd is not None else
                review["fallback_usd"] if review else FALLBACK_COST_USD[cfg.kind])
    budget = Budget(cfg.budget_usd, NclCostReader(), fallback)
    frozen = {"group": freeze_group(cfg.group), "skills": freeze_skills(), "judge_model": cfg.judge_model,
              "guidance": guidance, "reset": stamp, "shared_mentions": mentions,
              "bank": {"path": cfg.bank, "manifest": os.path.isfile(os.path.join(cfg.bank, "MANIFEST.json"))}}
    if frozen["group"]["model"].get("model_id") is None:
        log("model id could not be resolved to an exact id; recorded as unresolved in job.json")
    config_path = os.path.join(cfg.reports_dir, "evals", job_id, "config.json")
    if args.resume:
        try:
            with open(config_path, encoding="utf-8") as fh:
                conflicts = resume_conflicts(json.load(fh), job_config(cfg, frozen))
        except (OSError, ValueError) as exc:
            conflicts = [f"config.json unreadable: {exc}"]
        if conflicts:
            log(f"job {job_id} cannot be resumed with these settings: {'; '.join(conflicts)}")
            return 2
    _write_json(config_path, job_config(cfg, frozen))
    job = EvalJob(cfg, tasks, dispatcher, budget, gh=GhGet(), log=log, attempts=attempts, frozen=frozen, pairs=pairs,
                  resumed=resumed, guard=lambda: guidance_drift(group_dir, guidance))
    log(f"job {job_id}: {len(tasks)} {cfg.kind} task(s), {len(plan)} trial(s) → group {cfg.group}, budget "
        f"{cfg.budget_usd} USD, concurrency {cfg.concurrency}")
    job.run_all()
    summary = write_job(cfg, job)
    log(f"job {job_id}: {summary['status']} — scored {summary['scored']}/{summary['trials']} trials over "
        f"{summary['tasks']} tasks, mean reward {summary['mean_reward']}, pass@k {summary['pass_at_k']}, "
        f"cost {summary['cost_usd']} USD ({summary['cost_signal']}); report "
        f"{os.path.join(job.job_dir, 'scorecard.html')}")
    if summary["status"] == "stopped":
        return 2
    return 0 if summary["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
