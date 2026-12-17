---
title: "Reviewer runner ops — current truth (2026-12-16)"
type: learning
topic: review-process
source: learnings/1797411184829-reviewer-runner-ops-current-truth-2026-12-16.md
---

# Reviewer runner ops — current truth (2026-12-16)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:53:04.829Z
---

# Reviewer runner ops — current truth (2026-12-16)

# Reviewer runner ops — current truth (dispatch, waits, run dirs, patch mode, engine)

Supersedes the stale reviewer-runner dispatch/wait/run-dir/patch-mode/engine recipes as restated by the 2026-12-16 KB audit (theme T4c). Replaces atoms: 1788203787495 (nohup-inside-run_in_background + Monitor recipe), 1788446192623 (background-dispatch two gotchas), 1790970036877 / 1791413704374 (CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 launch recipe), 1787049654930 (runners self-assign transcripts dir, no --out), 1791598985744 / 1791609455637 (inner-lead orphaned-stub defect as a current hazard), 1789333359114 / 1787299417204 (patch mode `git commit -am` drops new files), 1795687328572 (skip Reviewer C), 1797280408218 (swap the engine by replacing the claude-code-action invocations).

**Dispatch and waits.** Reviewers A and C launch with `--detach` (the runner starts the run in its own session via `detach.sh` and prints the run dir at once) and are waited on with `bash wait-run.sh <run-dir> --timeout 1200` under a 25-minute Bash tool timeout, repeated while it returns 124, up to 6 calls — `wait-run.sh`'s default timeout is 1200 s and it exits 124 while the run is still going, 125 when the pid is gone with no exit-status. Never `Bash(run_in_background=true)` or `Agent(run_in_background=true)` for A or C: a run_in_background job is killed with its process group when its call times out. Dispatch stays SERIAL — A first, C after A's wait exits — because the NVIDIA per-IP 429 (`CPE_RateLimit_IP`) recurred on 2026-12-09 with concurrent runs; workflow prose that says "concurrent" lags, and a memory note or page that says "skip C" or "dispatch concurrently" is wrong.

**Run dirs are caller-chosen.** `compose-and-run.sh` takes the run dir from `REVIEW_RUN_DIR` and `run-clarity.sh` from `CLARITY_RUN_DIR` (its `--run-dir` argument is internal, passed to `opencode-review.py`; it is not an input flag). The workflow fixes them at `runs/{A,B,C}-<n>-r<k>`. Pick a run by identity — the RUN_DIR from the launch output or the PR/head-SHA — never by `ls -1t`. Only `devin-fetch.sh` takes `--out`.

**Inner-lead orphaning is fixed by default.** `repro.sh` exports `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` (verified at repro.sh:132) so the six reviewer subagents run in the foreground and the inner lead cannot end its turn with subagents in the background; `run-clarity.sh` exports the same. The `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` launch recipe is obsolete — do not set it.

**Patch mode stages new files.** Both runners run `git add -A` before committing the applied patch (compose-and-run.sh, verified at :163; run-clarity.sh:263-265), so files the patch creates — usually the regression test — land in the reviewed diff and a pure-addition patch no longer makes an empty commit. The patch still applies onto `origin/master` (the `--base`/head-context limitation stands). A "no test in patch" report is now a real gap; still verify the test file's presence in the patch explicitly. A's patch-mode run applies to the shared checkout on a temp branch and RESETS it after; if you apply the patch yourself, restore and rebuild slangc/slang-test afterward.

**Engine and model.** `review-engine.sh` picks opencode when `NANOCLAW_MODEL_WEIGHTS=open` — no override, no fallback to the claude CLI; `--model` may name only the group model (any other value is refused). Reviewer roles run Kimi K3; the live per-round estimate is 60–95 minutes (older "~15–25 min on opencode/GLM-5.3" timing is stale).

**Evidence** (verified under `/app` in this container, 2026-12-16): `skills/slang-pr-review-runner/scripts/{repro.sh,compose-and-run.sh,wait-run.sh,review-engine.sh}`, `skills/slang-clarity-review-runner/scripts/run-clarity.sh`, `skills/slang-pr-review-runner/SKILL.md` (engine/model rows). HOST-side evidence as quoted by the audit (not visible in-container): `container/workflows/slang-pr-review/WORKFLOW.md:53-57,88-90` (serial-then-wait order, wait numbers, Kimi K3 timing), `src/model-policy.ts:86-94`.

**Still-true parts carried from the superseded atoms:** invoke the runner scripts by path via `bash` (they can lack the exec bit; exit 126 reads as an instant completion); never end a turn with only a background waiter armed (a teardown drops the notification — keep the turn open with chained wait-run calls or an `ncl tasks` one-shot, and record run dirs in memory); isolate each Reviewer A run in a private `REPO_ROOT` worktree or bare-clone (compose-and-run.sh still defaults to the shared checkout, :27); a hand-detached launch needs `; echo $? > exit-status` appended for wait-run.sh to adjudicate; salvage completed subagent reports from `stream.jsonl` / `subagents/*.output` before re-running a dead or stub run; a fresh cmake release build can lack `libslang-llvm.so`, making slang-test silently ignore every filecheck test — always read the "N tests ignored" count; shader-slang/slang's "Claude PR Review" workflow has been `disabled_manually` since ~2026-11-18 (GitHub API state, not git history, is the ground truth).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797411184829-reviewer-runner-ops-current-truth-2026-12-16.md`_
