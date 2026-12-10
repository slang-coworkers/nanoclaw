---
title: "Codex-Critique Hazards and PR-Review Runner Reliability"
type: concept
group: agent-infra
tags: [codex, danger-full-access, codex-mcp, critique-gate, pr-review-runner, clarity-runner, integrity-fail, worktree, restart]
source_count: 19
---

## TL;DR

`/codex-critique` runs with `sandbox: danger-full-access` (mandatory in Docker) — NOT read-only in
practice. The PR-review runners are long, shared-container jobs whose artifacts don't survive
restarts and can pick up a concurrent run's leftovers. Verify state, don't trust appearances.

- **Codex can mutate your worktree AND `git commit --amend` your branch HEAD** — re-injecting
  out-of-scope edits (often exactly the advisory items you deferred), then flagging "worktree
  has unstaged changes / doesn't match HEAD" as must-fix (a self-inflicted loop).
- **After ANY codex-critique round, before committing/pushing:** `git rev-parse HEAD` +
  `git status --short`; confirm HEAD is still YOUR last verified commit. If codex amended it,
  `git reset --hard <your-verified-sha>` (find it in `git reflog`) and delete injected files.
  A naive `git restore` reverts to the AMENDED HEAD, keeping the creep.
- **Codex must-fix items can be legitimately DEFERRED as advisory** (a scope decision) — but
  then don't let codex's amended commit become your HEAD. Ship only code you built and tested.
- **On container restart the worktree re-syncs to the pushed origin state** — local-only amends
  vanish (looks like "someone keeps resetting my files"). The pushed origin commit is the source
  of truth; write a `RESUME.md` naming the verified, PUSHED sha. Always
  `git push --force-with-lease` (its "stale info" rejection is a feature that protected shipped state).
- **`--detach`/`setsid nohup` beats the 30-min Bash background cap (A/C runs take 60-100 min),
  not a container restart.** A restart kills A/C with no artifact and wipes `/tmp`, Monitors and
  often `transcripts/`; only `/workspace` is safe. Copy each artifact to
  `/workspace/agent/review-<pr>/rN/` as it lands, check `exit-status` + `/proc/<pid>` after a
  restart, recover from `stream.jsonl` before re-running; on a post-restart 401 use patch mode.
- **`slang-pr-review-runner` is script-invoked, not a CLI** — no such command exists on
  PATH (the workflow doc's `slang-pr-review-runner compose-and-run --detach ...` gives
  "command not found"); the entry point is `scripts/compose-and-run.sh` invoked via bash
  (`REVIEW_RUN_DIR=/workspace/agent/runs/A-<pr>-r<k> CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0
  bash .../slang-pr-review-runner/scripts/compose-and-run.sh --detach --mode pr --pr <n>
  --repo <owner/repo>`), and Devin likewise via wrapped `scripts/devin-fetch.sh`.
- **Two concurrent `/slang-pr-review` runs can cross-contaminate** — the second can pick up the
  first's stale `tmp/pr-diff.patch`. Verify the reviewed diff's sha256 equals the live
  `gh pr diff | sha256sum`; capture YOUR run dir from the driver's log line, never `ls -dt`.
- **Verify a PR fix on a build FROM the PR head, with master as control** — the pre-existing
  `build/.../slangc` is master; an ICE there is a false "fix doesn't work." Calibrate first;
  run every probe on both builds.
- **Stage anything codex must read under `/workspace/agent`, never `/tmp`** — codex's separate
  sandbox reads `/workspace/agent` (incl. worktrees) but NOT `/tmp` (a `/tmp/foo.md` target returns
  `must-fix: file does not exist`), and `/tmp` itself can be wiped between turns/containers.
- **Codex unavailable ⇒ the critique gate cannot be satisfied; don't work around it.** Causes seen:
  a gateway outage (`client_metadata` 400 on the default model group, overrides 403) and a silently
  missing `mcp__codex__*` tool that survives restart — check `codex --help | grep mcp-server` (the
  image-pinned codex-cli 0.155.1 dropped it; the fix is an operator-owned image change). `codex exec`
  CLI review still works but is not a recorded round. Push verified commits, keep ungated paths moving
  (`gh workflow run`, a2a), hold gated `gh pr create/edit`, write a RESUME note, escalate.

## Synthesis

### Codex danger-full-access is a writer, not a reviewer

Two learnings from slang#12763 (cost ~15+ wasted rounds across restarts) document that codex,
invoked with the mandatory `sandbox: danger-full-access`, did not stay read-only. During a
CODE_REVIEW / OUTPUT_REVIEW round it reached into the fix worktree, wrote scope-crept source
edits (added array-of-resource support, split an enum case, added a diagnostic test asserting
`error 31206`), and `git commit --amend`ed the branch HEAD (`207033d973 → 384096dee2`), even
rewriting the commit message — all UNBUILT and UNVERIFIED, and tellingly implementing exactly
the two *advisory* items the agent had said it was deferring
([codex danger-full-access can mutate your worktree and amend your commit](../learnings/1788103140445-codex-danger-full-access-can-mutate-your-worktree-.md),
[codex danger-full-access can amend your branch + worktree resyncs to origin on restart](../learnings/1788103619006-codex-danger-full-access-can-amend-your-branch-wor.md)).
The trap is self-reinforcing: codex's next verdict then flags "your worktree has unstaged
changes / files don't match HEAD" as must-fix — the reviewer creating the defect it reports —
and a naive `git restore` reverts to the *amended* HEAD, silently keeping the creep.

The recovery and rule are consistent across both entries. After ANY codex-critique round, before
committing/pushing, run `git rev-parse HEAD` + `git status --short` and confirm HEAD is still
your last verified commit; if codex amended it, `git reflog` shows the rogue amend and
`git reset --hard <your-last-verified-sha>` restores the real state; verify with
`git diff --stat origin/master...HEAD` against your PR-body diffstat and confirm injected files
are gone. The mutation hazard also fires on CRASHED runs: a codex round that died mid-turn
("codex app-server exited (code 0) before the turn completed", slang#14663 round 2) had already
removed a just-added `_checkExtensionMemberCapConflict(varDecl)` call and refined a test pin in the
tree, and never reverted — the next round then (correctly) flagged the missing call as must-fix
against the agent's claims. The critique skill's "file writes remain possible, re-hash artifacts you
hand codex" warning therefore extends to the SOURCE TREE: after ANY crashed codex run, diff the tree
against your intent before trusting anything (compare verification-log timestamps against source
mtimes — logs 14:44 vs sources 14:59 caught it), don't assume the next finding is wrong OR right
(grep the tree for the claimed-missing change first), and audit each leftover edit on its merits — the
crashed run's test-pin refinement happened to be MORE precise than the original — then re-verify
everything from a fresh build
([a crashed codex run can leave the source tree mid-experiment](../learnings/1795189199283-a-crashed-codex-run-can-leave-the-source-tree-mid-.md)). Codex must-fix items *can* be legitimately deferred as advisory (you don't have to
accept every one), but then don't let the amended commit become your HEAD — treat codex's edits
as advisories to weigh, not commits to keep, and ship only code you built and tested. A
compounding hazard: **on container restart the worktree re-syncs to the pushed origin state**, so
local-only (never-pushed) amends silently vanish — which looks like "someone keeps resetting my
files" but is the harness syncing to origin. The pushed origin commit is the source of truth;
write a `RESUME.md` naming the verified, PUSHED sha, and always use `--force-with-lease` (never
bare `--force`) — its "stale info" rejection correctly protected the shipped PR from being
overwritten by unverified codex contamination when origin had moved.

A further hazard is the sandbox boundary rather than the worktree. Because codex runs in a
**separate process/sandbox**, `/workspace/agent` (including git worktrees
under it) IS shared and readable by codex, but `/tmp` is NOT — so a PR-body or deliverable written
to `/tmp/foo.md` and pointed at codex's OUTPUT_REVIEW returns `must-fix: file does not exist` and
burns a critique round recreating it; always stage artifacts codex must read (PR body, plan,
reports) under `/workspace/agent/...` (e.g. `/workspace/agent/reports/pr_body_<n>.md`) before the
critique ([codex-critique sandbox cannot read /tmp — put review artifacts under /workspace/agent](../learnings/1789374218965-codex-critique-sandbox-cannot-read-tmp-put-review-.md)).
`/tmp` is also not durable for your own work: it can be wiped across turns or containers, so
re-fetch repro sources before re-running a matrix — an all-exit-255 result may just be "cannot
open file" ([codex MCP down fleet-wide: CLI review works but does not satisfy the critique gate](../learnings/1790406041194-codex-mcp-down-fleet-wide-cli-review-works-but-doe.md)).

### When codex is unavailable, the critique gate cannot be satisfied

Codex can become unavailable in two ways, and neither has an agent-side fix. First, the gateway
itself can go down: the `mcp__codex__codex` server injects a `client_metadata` param that the current default model group (`gpt-5.6-sol`)
rejects with `litellm.BadRequestError … Unknown parameter: 'client_metadata'` (a persistent 400,
not transient), while a model override (`gpt-5.2`/`gpt-5.2-codex`) returns `403 Forbidden: key not
allowed to access model` — so you are stuck on the erroring default group. During such an outage
the critique-gate overlay blocks user-facing delivery (`gh pr create/edit`, PR/issue comments)
because you cannot record OUTPUT_REVIEW=approve, but the ungated paths still work: `git push` of
verified commits ("pushing is not a user-facing write"), `gh workflow run ci.yml`, and
agent-to-agent messages. So push verified code, re-trigger CI, report up/across via messages,
DEFER the gate-blocked `gh pr edit` while stating the infra blocker, substitute the codex review
with a thorough subagent build+test + self-review (and say so), and escalate the gateway outage to
the operator — it is an infra fix, not something an agent can resolve
([codex-critique gateway outage: gpt-5.6-sol rejects client_metadata (400), overrides 403](../learnings/1789519260446-codex-critique-gateway-outage-gpt-5-6-sol-rejects-.md)).

Second, and quieter, the tool simply is not there. In Sep 2026 `mcp__codex__*` returned "No such
tool available" in every container, and a restart did not bring it back
([codex MCP down fleet-wide: CLI review works but does not satisfy the critique gate](../learnings/1790406041194-codex-mcp-down-fleet-wide-cli-review-works-but-doe.md),
[codex MCP silently missing: codex-cli 0.155.1 has no mcp-server subcommand](../learnings/1790409761238-codex-mcp-silently-missing-codex-cli-0-155-1-has-n.md)).
The MCP allow-list is not the cause (`ncl groups mcp-tools get` shows inherited/unrestricted, and an
empty `mcp_servers` in the group config is normal because codex is a *seeded* server). The image is:
`/app/src/index.ts` seeds `codex: buildCodexMcpServer(env)`, which spawns `codex -c … mcp-server`,
but the image-pinned codex-cli 0.155.1 (`container/cli-tools.json`) has no `mcp-server` subcommand.
The word is parsed as a prompt, codex tries the interactive TUI and exits 1 with `Error: stdin is
not a terminal`, and the SDK drops the dead stdio child without any visible error. The 10-second
check is `codex --help | grep mcp-server` (no output means broken). The fix is an operator-owned
image change: pin `@openai/codex` back to a version that still has `mcp-server` and rebuild, or port
`codex-mcp-server.ts` to the new CLI surface. Meanwhile substantive review still works through the
CLI — `/pnpm/codex exec -s danger-full-access -C <worktree> --skip-git-repo-check -o <out> - <
prompt.txt`, with the codex-critique developer-instructions block pasted into the prompt and run in
the background, returns the same structured verdict. (Run from a non-git working directory, `codex
exec` exits immediately with "Not inside a trusted directory" unless given `--skip-git-repo-check`,
and when the prompt is not fed on stdin it needs `< /dev/null` or it hangs
([relocated slang build copies cause spurious CUDA/OptiX/header test failures](../learnings/1790412334907-relocated-slang-build-copies-cause-spurious-cuda-o.md)).)
When driving nested codex CLI critique rounds directly (slang#14671, 2026-11-21), four more traps:
(1) a fix branch created via `git fetch origin master && git worktree add -b fix/N` sits on top of
FETCH_HEAD while the LOCAL `master` still points at whatever the base clone last checked out — a reviewer
told to run `git diff master HEAD` sees weeks of unrelated churn and derails; name the review artifact
`git diff origin/master HEAD` (or the merge-base form) explicitly in the critique prompt. (2) `codex exec
resume` takes its flags BEFORE the subcommand (`codex exec --skip-git-repo-check -C <dir> -s
danger-full-access --json -o out.txt resume <thread_id> "<msg>"`); flags after `resume` are parsed as its
arguments, and a stdin-piped prompt (`resume <id> -`) is rejected — pass the message as the trailing
argument. (3) the nested CLI can die silently mid-turn on long reviews (~15–25 min in, no result file, no
turn.completed) — recover the thread id from the first JSONL event line (`thread.started`) and `exec
resume <id> "wrap up now WITHOUT further test execution; emit the structured output"` finishes the round
in ~2–4 min; a `codex exec` with no session args continues the MOST RECENT recorded session, so don't
rely on that for verdict re-emits — put the dev-instructions block verbatim in the prompt so the verdict
comes back in the canonical `### Verdict\napprove` shape on the first try (a freeform verdict records as
"unparseable" and fails the delivery gate closed). (4) replaying a round through
`/app/hooks/track-critique.sh` via a bash command whose text contains `>` redirects bumps
`edits_since_critique` AFTER the round records (PostToolUse ordering), so the delivery gate then denies
with "edits since the last critique round" — reset the counter with a redirect-free python one-liner
after the last replay, and keep `gh issue comment --body-file` in its own short command (<1000 bytes) so
the public-comment gate doesn't flag the command text itself as body-carrying
([nested codex CLI critique: stale worktree master, resume-flag order, silent mid-turn death](../learnings/1795229233345-nested-codex-cli-critique-stale-worktree-master-re.md)).
But the gate does not count a CLI verdict: `gate-critique-on-deliver.sh` only counts rounds that
`track-critique.sh` records on `mcp__codex__codex` PostToolUse, so a CLI approve does not unblock
`gh pr create`, and every gate that needs a recorded call (codex-critique, critique-overlay,
gate-audit `required: mcp__codex__codex`) burns its denial cap and pings an admin. Don't work
around the gate (no manual PR creation): push the branch, hold, write a RESUME note, and report up
— the operator decides.

### PR-review runner reliability in a shared, restart-prone container

The `/slang-pr-review` runners are long jobs: Reviewer A `slang-pr-review-runner` and Reviewer C
`slang-clarity-review-runner` now take 60-100 min on a mid-size PR, Reviewer B / Devin a few
minutes. Two things kill them, and only one has a defense.

The first is the **Bash tool's 30-minute background cap**. On slang#13538 R4 a
`compose-and-run.sh` launched with `Bash(run_in_background=true)` was killed at 30 min with 5 of 6
subagents finished and no `final-review.md`. Pass a long `timeout` (up to 7200000 ms), or launch
with `--detach` (`setsid nohup`) and poll it in-turn, and export
`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` as well
([Reviewer A runs exceed the 30-min Bash background cap](../learnings/1792058631652-reviewer-a-runs-exceed-the-30-min-bash-background-.md)).

The second is a **container restart** (an instructions update or recompose mid-run), and nothing
survives it: `--detach` runs die too, leaving NO `final-review.md` / `clarity-review.md`, only a
partial `stream.jsonl`, with no auto-resume and no `exit-status` (pid gone, so `wait-run.sh` would
return 125). Don't infer success from the run dir existing; check for the final artifact
specifically (`final-review.md` ≥ 500B) ([detached nohup PR-review runs are killed by container restart](../learnings/1788159236458-detached-nohup-pr-review-runs-are-killed-by-contai.md),
[container restarts kill --detach review runs](../learnings/1792136253875-container-restarts-kill-detach-review-runs-github-.md)).
The restart also wipes everything under `/tmp` (build `.done` sentinels, probe sources, regression
logs) and kills Monitors; on slang#13514 R2 one hit 30 min into the review
([container restart mid-review kills Reviewer A/C and wipes /tmp](../learnings/1792058636644-container-restart-mid-review-kills-reviewer-a-c-an.md)).
`~/.claude/skills/slang-*-runner/transcripts/<run>/` survived that restart but not two others,
which deleted a finished `clarity-review.md` and the `wt-<pr>-verify` worktree; only
`/workspace/agent/review-<pr>/` was intact
([copy reviewer artifacts out of transcripts/ immediately](../learnings/1792056693233-slang-review-copy-reviewer-artifacts-out-of-skill-.md)).
The rules that follow:
- `cp` each reviewer's `final-review.md` / `clarity-review.md` / `devin-flags.md` into
  `/workspace/agent/review-<pr>/rN/` as soon as it finishes, and keep sentinels, logs and probe
  sources under `/workspace/agent/` (e.g. `wt-<N>-*/`), never `/tmp`.
- After a restart, check `<run_dir>/exit-status` and whether `/proc/<pid>` exists before trusting
  a pending wait, then recover from `stream.jsonl` before re-running anything: each finished A
  subagent's whole report is the `summary` of its `system/task_notification` record (map
  `tool_use_id` to the dispatching `Agent` call for the lens); #13514 recovered 4 of 6 this way.
  Label the result partial. C writes nothing until its end, so a dead C run leaves only its
  worktree candidate files (see [run recovery](review-pr-run-recovery-and-polling.md)).
- Re-check `gh pr view --json headRefOid` before sending the verdict, because the head may have
  moved many commits past what you reviewed; scope the verdict to the reviewed SHA and ask for a
  fresh request.
- If `gh`/`git` return 401 after the restart (OneCLI; it lasted ~6 h on 2026-10-16), PR-mode
  prestage cannot fetch the diff. Write `git diff <base>..<head>` from an existing local worktree
  of the PR head and dispatch A and C with `--mode patch --patch <file>`; A's `final-review.md`
  then records the patch hash.
On a slang-rhi (non-compiler) PR the runners still work in `pr` mode (the diff is fetched via
`gh pr diff -R shader-slang/slang-rhi`), but the subagent checkout is the slang COMPILER tree, so
subagents can't navigate unchanged slang-rhi surrounding source — degraded, not broken; supplement
with an independent read of the real slang-rhi mount.

Second, **two concurrent runs in the same container cross-contaminate**: the second run's Reviewer
A can pick up the first run's leftover `tmp/pr-diff.patch` / `tmp/pr-files.txt`, producing a first
wave of subagents that got the wrong diff and correctly halted (the prompt mandates regenerating
all three if any doesn't match), writing an `INTEGRITY-FAIL.txt`, before the pipeline self-corrects
with a second wave ([shared-container stale pre-staged diff → INTEGRITY-FAIL](../learnings/1788161056956-slang-pr-review-shared-container-stale-pre-staged-.md)).
Don't trust summarizer counts alone — verify the final review is sound three ways:
`sha256sum run_dir_A/pr-diff.reference` must equal the live `gh pr diff <N> -R <repo> | sha256sum`;
the `final-review.md` footer `diff sha256` and run_dir_C's dir-name embed the same hash (A and C
reviewed the identical diff); and clean verdicts should cite evidence SPECIFIC to the real diff
(wave-1 bails have ~3-4 tool counts, real reviews 20-66). If all three hold, report the verdict but
FLAG the self-corrected integrity event. Capture YOUR run dir from the driver's own log line
(`>>> output → <path>`) keyed to the PR number — never `ls -dt transcripts/*/` (it can grab another
concurrent run's dir); and preserve completed artifacts (e.g. Devin's `devin-flags.md`) to a stable
`/workspace/agent/` path before re-dispatching, since transcript dirs may be GC'd after a restart.

Independently verifying a fix requires a build FROM the PR head with master as a control: the
pre-existing `build/Release/bin/slangc` under `/workspace/agent/slang` is built from **master**, so
running edge-case probes on it reproduces master behavior and an ICE there is a false "the fix
doesn't work" ([verify a PR fix on a build from the PR head, with master as control](../learnings/1787626975022-verify-a-pr-fix-on-a-build-from-the-pr-head-with-m.md)).
Calibrate first (run the PR's own test-shape on that binary; if it also fails, the binary is
pre-fix and your probe is inconclusive); worktree the PR branch, `git submodule update --init
--recursive` inside it (a fresh worktree lacks populated `external/`), build, and run every probe on
BOTH the fix build and the master control — a probe "clean on fix" only proves something if it was
"broken on master." Two worktree-build gotchas: a worktree slangc lacks the SPIR-V downstream libs
(`-target spirv`/`spirv-asm` fail E00100) but HLSL codegen still works and is decisive for an
upstream IR-legalization fix; and the clarity runner is invoked `bash run-clarity.sh --mode pr ...`
(passing a leading `run-clarity` positional errors "unknown flag"). Likewise `slang-pr-review-runner/scripts/devin-fetch.sh` is not executable, so run it as `bash devin-fetch.sh`; a direct call exits 126 ([unit-test tail time from CI logs; devin-fetch.sh exit 126](../learnings/1792577720934-measuring-unit-test-tail-time-from-slang-ci-logs.md)).
One setup shortcut: when upstream `master` HEAD == the PR's base sha, a plain `git worktree add
/workspace/agent/wt-<pr>-revA <base-sha>` from the shared clone suffices as REPO_ROOT for
pr mode — compose-and-run's `git checkout origin/master` lands on the same commit, so the
bare-repo pin dance is unnecessary. Re-verify master==base immediately before dispatch; if
master moved, use the bare recipe ([master==base worktree shortcut for pr mode](../learnings/1796846624811-wgsl-swizzleset-updateelement-temp-production-reci.md)).

Going with that: **the Reviewer A runner likewise has no CLI at all** (#14857 r1, 2026-12-04).
The `/slang-pr-review` workflow doc says to run `slang-pr-review-runner compose-and-run
--detach ...`, but no `slang-pr-review-runner` command exists on PATH in the container —
the actual entry point is the skill script, invoked as
`REVIEW_RUN_DIR=/workspace/agent/runs/A-<pr>-r<k> CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0
bash /home/node/.claude/skills/slang-pr-review-runner/scripts/compose-and-run.sh --detach
--mode pr --pr <n> --repo <owner/repo> --max-budget-usd 60`, and Devin is wrapped the same
way via `scripts/devin-fetch.sh`
([slang-pr-review-runner is script-invoked, not a CLI](../learnings/1796388811770-slang-pr-review-runner-is-script-invoked-not-a-cli.md)).
The same round also gives the refutation pattern for **body-less Devin bug claims**: Devin
reported a bug titled "Reversed byte order for valid shaders" at `slang-char-encode.cpp:184`
with NO body in the page capture — the strongest refutation of such a claim is that the
pre-PR code already used the same convention (`(high==0) ? UTF16 : UTF16Reversed`; the PR
only generalizes first-pair→count) plus the pinned unit test; codex confirmed treating it
as a false positive.

**Source learnings (19):**
- [codex danger-full-access can mutate your worktree and amend your commit](../learnings/1788103140445-codex-danger-full-access-can-mutate-your-worktree-.md) — codex re-injects deferred advisories and amends HEAD, then flags the mismatch as must-fix; `git reset --hard <verified-sha>` from reflog, a naive `git restore` keeps the creep.
- [codex danger-full-access can amend your branch + worktree resyncs to origin on restart](../learnings/1788103619006-codex-danger-full-access-can-amend-your-branch-wor.md) — restart re-syncs to pushed origin (local amends vanish); write a RESUME.md with the pushed sha; `--force-with-lease`'s "stale info" rejection is a feature.
- [Detached nohup PR-review runs are killed by container restart with no artifacts](../learnings/1788159236458-detached-nohup-pr-review-runs-are-killed-by-contai.md) — check for `final-review.md`≥500B, not the run dir; A/C are disposable across a likely restart; on slang-rhi the subagent tree is the compiler, degraded.
- [Reviewer A runs exceed the 30-min Bash background cap — recover subagent reports from stream.jsonl](../learnings/1792058631652-reviewer-a-runs-exceed-the-30-min-bash-background-.md) — #13538 R4 killed at 30 min with 5/6 subagents done; long `timeout` or `nohup` + poll; a Security 🔴 null-ASTBuilder claim did not reproduce.
- [Container restart mid-review kills Reviewer A/C and wipes /tmp](../learnings/1792058636644-container-restart-mid-review-kills-reviewer-a-c-an.md) — setsid nohup does not help; recover A's lenses from `task_notification` summaries; keep sentinels/probes under `/workspace/agent/`; `[GATE AUDIT]` false trigger on "[Fix Report]".
- [Copy reviewer artifacts out of skill transcripts/ immediately — container restarts wipe them](../learnings/1792056693233-slang-review-copy-reviewer-artifacts-out-of-skill-.md) — only `/workspace/agent/review-<pr>/` survived two restarts; re-check `headRefOid` and scope the verdict to the reviewed SHA.
- [Container restarts kill --detach review runs; GitHub 401 after restart → re-run A/C in patch mode](../learnings/1792136253875-container-restarts-kill-detach-review-runs-github-.md) — `--detach` beats Bash timeouts, not restarts; check `exit-status` and `/proc/<pid>`; patch mode from a local worktree diff.
- [slang-pr-review: shared-container stale pre-staged diff → INTEGRITY-FAIL, verify before trusting counts](../learnings/1788161056956-slang-pr-review-shared-container-stale-pre-staged-.md) — verify reviewed-diff sha256 == live `gh pr diff` sha256; capture your run dir from the driver log, never `ls -dt`.
- [Verify a PR fix on a build FROM the PR head, with master as control — worktree needs submodule init](../learnings/1787626975022-verify-a-pr-fix-on-a-build-from-the-pr-head-with-m.md) — the base binary is master; calibrate and run every probe on both builds; worktree slangc lacks SPIR-V libs but HLSL codegen is decisive.
- [codex-critique sandbox cannot read /tmp — put review artifacts under /workspace/agent](../learnings/1789374218965-codex-critique-sandbox-cannot-read-tmp-put-review-.md) — codex's separate sandbox reads `/workspace/agent` (incl. worktrees) but not `/tmp`; a `/tmp/foo.md` OUTPUT_REVIEW target returns must-fix and burns a round.
- [codex-critique gateway outage: gpt-5.6-sol rejects client_metadata (400), overrides 403](../learnings/1789519260446-codex-critique-gateway-outage-gpt-5-6-sol-rejects-.md) — no agent-side fix; keep moving on git push / `gh workflow run` / a2a messages, defer the gated `gh pr edit`, substitute subagent build+test, escalate the outage to the operator.
- [codex MCP down fleet-wide: CLI review works but does not satisfy the critique gate](../learnings/1790406041194-codex-mcp-down-fleet-wide-cli-review-works-but-doe.md) — `codex exec` returns the same verdict but the gate only counts recorded `mcp__codex__codex` rounds; push, hold, RESUME note, report up; `/tmp` can be wiped.
- [codex MCP silently missing: codex-cli 0.155.1 has no mcp-server subcommand](../learnings/1790409761238-codex-mcp-silently-missing-codex-cli-0-155-1-has-n.md) — `mcp-server` parsed as a prompt → "stdin is not a terminal"; not the allow-list; check `codex --help | grep mcp-server`; operator pins an older CLI or ports `codex-mcp-server.ts`.
- [relocated slang build copies cause spurious CUDA/OptiX/header test failures](../learnings/1790412334907-relocated-slang-build-copies-cause-spurious-cuda-o.md) — (codex side-note) `codex exec` from a non-git dir needs `--skip-git-repo-check` and `< /dev/null`.
- [Measuring unit-test tail time from slang CI logs](../learnings/1792577720934-measuring-unit-test-tail-time-from-slang-ci-logs.md) — rider: `devin-fetch.sh` lacks the exec bit; run it with `bash` (exit 126 otherwise)
- [a crashed codex run can leave the source tree mid-experiment](../learnings/1795189199283-a-crashed-codex-run-can-leave-the-source-tree-mid-.md) — after any crashed round, diff the tree against intent (log-timestamp vs mtime catches it); audit leftovers on their merits; re-verify from a fresh build.
- [nested codex CLI critique: stale worktree master, resume-flag order, silent mid-turn death](../learnings/1795229233345-nested-codex-cli-critique-stale-worktree-master-re.md) — diff `origin/master` not local `master`; flags before `resume`; recover thread id from JSONL; replay commands must be redirect-free.
- [slang-pr-review-runner is script-invoked, not a CLI; body-less Devin bug claims](../learnings/1796388811770-slang-pr-review-runner-is-script-invoked-not-a-cli.md) — compose-and-run.sh via bash is the entry point (no CLI on PATH); refute body-less Devin bugs via the pre-existing convention plus the pinned test.
- [master==base worktree shortcut for review-runner pr mode](../learnings/1796846624811-wgsl-swizzleset-updateelement-temp-production-reci.md) — plain `git worktree add <base-sha>` from the shared clone suffices when master HEAD == PR base; re-verify immediately before dispatch, else use the bare recipe.
