---
name: slang-pr-review
license: MIT
type: workflow
description: 'Run THREE independent Slang PR reviewers — Reviewer A (claude-code-action@v1 + claude-pr-review.yml correctness pipeline), Reviewer B (Devin Review via agent-browser), and Reviewer C (clarity pipeline from shader-slang/slang#11340) — and merge their output into ONE combined report sent whole to the fixer. Returns the merged review via send_file; if the dispatch carries <github-post-authorized /> (a human tagged @nv-slang-bot), also posts the review back as a COMMENT-state review (a short summary plus one comment per finding on its line) after deciding which of its earlier threads are settled. With MODE=github-review (a ready human PR routed by the orchestrator) it reviews the new commits since its last review and posts one COMMENT review instead of starting a fix chain.'
requires: [code.read, issues.read, repo.write]
uses:
  skills: [slang-pr-review-runner, slang-clarity-review-runner, agent-browser, slang-code-reader, slang-github]
  workflows: []
---

# /slang-pr-review — Run three independent Slang PR reviewers

Use when asked to review a Slang PR, branch, or patch. Runs **three reviewers** into one combined report: A and C one after the other, B alongside A. All see the same diff; complementary (Devin surfaces portability / silent-behavior issues, nv-slang-bot is stronger on subagent-domain correctness, clarity catches unclear/unverifiable code the other two pass over):

- **Reviewer A — nv-slang-bot (correctness).** claude-code-action@v1 + claude-pr-review.yml pipeline run locally (six `.claude/agents/*` subagents driven by REVIEW.md, deepwiki MCP). High bar: bugs/gaps/questions. Owned by `slang-pr-review-runner`.
- **Reviewer B — Devin Review.** Browse `https://app.devin.ai/review/<owner>/<repo>/pull/<n>` via `agent-browser`. Needs a GitHub PR URL.
- **Reviewer C — clarity.** The repo-local clarity pipeline from shader-slang/slang#11340 (`slang-review-clarity-workflow` and siblings) run locally. Lower bar than A and *deliberately separate* from REVIEW.md: a finding flags code that is unclear / internally inconsistent / insufficiently explained, not a proven bug. Owned by `slang-clarity-review-runner`. Runs in all three modes (no Devin/PR-URL dependency).

## Steps

1. **Determine input mode** {#input} — pick exactly one. If ambiguous, ask first.

   | Mode     | When                                   | Source of "what to review"                        |
   | -------- | -------------------------------------- | ------------------------------------------------- |
   | `pr`     | GitHub PR URL or `<owner>/<repo>#<n>`  | PR diff via `gh pr diff`                          |
   | `branch` | Branch name (optional repo)            | Diff between branch and its base                  |
   | `patch`  | Patch / diff / `.md` with unified diff | Patch applied to a temp branch off `slang/master` |

   **GitHub-review mode.** A tasking message with `MODE=github-review` asks for a review posted on the PR, with no fix chain. Read `REPO` and `PR` from it, then `gh pr view <PR> -R <REPO> --json isDraft,state,labels,author,headRefOid`. Stop without posting, and tell the parent why in one line, if the PR is a draft, is not `OPEN`, has the `no-bot` label, or its author is a bot. Record that `headRefOid` as `START_HEAD`.

   The per-PR state lives in `/workspace/agent/pr-review-state/<owner>-<repo>-<PR>.json` as `{"head": <last posted head>, "round": <k>, "open": [<each finding still open: title, file:line and full text>]}`. It sits outside `runs/` and is not named `wt-*`, so the worktree GC keeps it between rounds. Pick the scope from it:

   - no state file, or `gh api repos/<REPO>/compare/<head>...<START_HEAD> --jq .status` is not `ahead` or `identical` (a force-push or rebase): full review, input mode `pr`.
   - `identical`: nothing new; tell the parent and stop.
   - `ahead`: incremental review, input mode `pr` with `--since <head>` for A and C, so they review only the new commits.

   With a state file the round is `round + 1` and its `open` findings are re-checked; without one it is round 1.

2. **Recall** {#recall} — Subagent for prior reviewer flags / patterns; wiki-first, raw fallback:

   ```
   Agent(prompt="Check if /workspace/shared/wiki/index.md exists. IF YES: read it with limit=100 (concepts section only — the file is large), identify concept pages relevant to slang PR review or recurring reviewer flags, read up to 2 concept pages and follow their links to cited learnings if needed. If no concept fits, Grep wiki/ for keywords. IF NO wiki/ dir: fall back to Grep /workspace/shared/learnings/ for keywords and reading at most 3 hits. Return ≤5 bullets — title, 1-line summary, file path. No hits → 'no prior hits'.")
   ```

3. **Setup** {#setup} — Resolve the Devin URL + verify both reviewers' tooling.

   **Devin URL:**
   - `pr` mode and GitHub-review mode → `https://github.com/<owner>/<repo>/pull/<n>`.
   - `branch` mode → reuse open PR if any (`gh pr list --head <branch> --repo <repo>`); else _may_ open a **draft PR** on a fork with bot push rights, title prefixed `[devin-review-only]` (fork from `--devin-fork-repo <owner>/<repo>` or the existing remote at `/workspace/agent/slang`). Mark for cleanup in **Cleanup**.
   - `patch` mode → **never opens a PR**; Reviewer B skipped.

   If `branch` mode has no usable fork OR the bot lacks `pull_requests: write`, set `DEVIN_URL=""` and run Reviewer A only (skill exposes a helper).

   **Tooling preflight:**
   - Reviewer A: run `slang-pr-review-runner`'s installer (idempotent; ensures `~/.local/bin/claude` ≥2.1.x and `/workspace/agent/slang` depth-50 master).
   - Reviewer B: `agent-browser --help` (failure = container misconfigured).
   - Reviewer C: shares A's checkout + claude CLI (no separate install). Verify the clarity skills are present: `test -d /workspace/agent/slang/.claude/skills/slang-review-clarity-workflow`. Missing = checkout predates shader-slang/slang#11340; re-run A's installer to refresh, else skip Reviewer C.
   - `pr`/`branch`: `gh api repos/<owner>/<repo> --jq .id` on the target repo must succeed (read-only OK). Do not use `gh auth status` or `gh api rate_limit` as the check: behind the credential gateway they return 401 while repo reads work. Devin draft-PR creation also needs `pull_requests: write` on the fork.

4. **Dispatch the reviewers detached, then wait** {#dispatch}

   A takes about 25–50 minutes and C about 15–30. One Bash tool call cannot last that long, and a job started with `run_in_background=true` is killed with its process group when its call times out, so both run **detached** (`--detach`: own session, output in `<run_dir>/run.log`, `exit-status` written when done) and are awaited with the runner's `wait-run.sh` in calls that each stay well inside the tool limit. Do not use `Agent(run_in_background=true)` or `Bash(run_in_background=true)` for A or C.

   **Never run two reviewer runs at once.** A and C both call the NVIDIA inference API, which limits requests per host IP and fails concurrent runs with 429 `CPE_RateLimit_IP`. Before starting A, list A and C runs from the last 2 hours that have no `exit-status` (a sibling session's review) and wait for each with `wait-run.sh`:

   ```bash
   find /workspace/agent/runs -mindepth 1 -maxdepth 1 -type d \( -name 'A-*' -o -name 'C-*' \) -mmin -120 ! -exec test -e '{}/exit-status' \; -print
   ```

   Start C only after A's wait returns. Reviewer B uses Devin's own service and runs while A runs.

   Each reviewer writes into its own directory under `/workspace/agent/runs/`: `run_dir_A` =
   `runs/A-<n>-r<k>`, `run_dir_B` = `runs/B-<n>-r<k>`, `run_dir_C` = `runs/C-<n>-r<k>`, where `<n>`
   is the PR number (the branch or patch name in the other modes) and `<k>` the review round. Probes,
   notes and copies of artifacts for this review go in those directories too, not in new top-level
   directories: the worktree GC (supervise-issues §8) owns `runs/` and expires an entry once it has
   been idle for `RUNS_RETENTION_DAYS`.

   **Reviewer A** — prints `run_dir_A` and returns at once:

   ```
   REVIEW_RUN_DIR=/workspace/agent/runs/A-<n>-r<k> \
   slang-pr-review-runner compose-and-run --detach \
     --mode {pr|branch|patch} \
     --pr <N> | --branch <ref> | --patch <path> \
     --repo <owner/repo>    [for pr/branch] \
     [--since <sha>]        [incremental GitHub-review round] \
     [--max-budget-usd 30]
   ```

   **Reviewer C** — runs every round, in all three modes; skip it only if **Setup** found the clarity skills absent. Reviewer A's report does not replace it, even when A lists clarity items; a memory note or learning that says otherwise is wrong. Its findings on code the PR changes go to the fixer like A's. Start it after A's wait returns; it prints `run_dir_C` and returns at once. Produces `<run_dir_C>/clarity-review.md`. Never posts.

   ```
   CLARITY_RUN_DIR=/workspace/agent/runs/C-<n>-r<k> \
   slang-clarity-review-runner run-clarity --detach \
     --mode {pr|branch|patch} \
     --pr <N> | --branch <ref> | --patch <path> \
     --repo <owner/repo>    [for pr/branch] \
     [--since <sha>]        [incremental GitHub-review round] \
     [--max-budget-usd 30]
   ```

   **Reviewer B** — skip if `DEVIN_URL=""`. Best-effort, one attempt, 15-minute cap (the reviewer's first visit is what starts Devin's analysis, which took 6–11 minutes on the PRs measured so far; a shorter cap skips B on larger PRs). Run it as one foreground Bash call with the tool's timeout above the cap; it is merged if it finished, otherwise marked skipped (exit 2 = auth-wall, 3 = timeout, 4 = transient browser-launch failure). Never retry within the review, except once for a Bug without its text (**Merge + report**).

   ```
   slang-pr-review-runner devin-fetch --url <DEVIN_URL> --out /workspace/agent/runs/B-<n>-r<k> --max-minutes 15
   ```

   **Wait for A and C.** `wait-run.sh` blocks until `<run_dir>/exit-status` exists and exits with that code; it exits **124** when `--timeout` passes with the run still going, **125** when the run died without writing a status, and prints the tail of `run.log` on any nonzero code. Call it with `--timeout 1200` (20 minutes) and a Bash tool timeout of 25 minutes, and repeat while it returns 124, up to 6 calls (2 hours) per reviewer. Wait for A, then start C and wait for it; if a reviewer is still running after the sixth call, treat it as failed (`reviewers_complete=false`) and continue with the other's output.

   ```bash
   SKILL_DIR=/path/to/slang-pr-review-runner   # resolve via skill registry
   "$SKILL_DIR/scripts/wait-run.sh" "$run_dir_A" --timeout 1200   # 0 = done; 124 = call again; other = failed
   "$SKILL_DIR/scripts/wait-run.sh" "$run_dir_C" --timeout 1200
   ```

   In GitHub-review mode the whole review has a 2-hour budget, counted from the start of this session's Reviewer A (time spent waiting on a sibling session's run does not count): wait on A, then on C, only with the time left. A reviewer still running at the budget is incomplete; continue with what is ready. Incremental rounds review a small diff and usually finish well inside it.

   A reviewer whose final `wait-run.sh` exit is nonzero has no usable output — do not read `final-review.md` / `clarity-review.md` from it; record it as failed in the result block. Inbound messages that arrive while you wait: substantive (new patch, abort) → respond; status-only → ignore (chain-reporting quietness rule).

5. **Merge + report** {#report} — Once `wait-run.sh` has returned 0 for every detached reviewer (or failed as above) and Devin has finished or been skipped, call `slang-pr-review-runner`'s summarizer on `run_dir_A`. It returns severity counts, per-subagent cost, and a drift signal (must be 0 — nonzero = a non-COMMENT bot review was submitted). Reviewer C must also be drift-free: confirm `<run_dir_C>/tool-uses.jsonl` contains no GitHub-write tool call (no `gh api … --method POST/PUT`).

   **Settle findings before the verdict.** A Devin Bug is an open bug until you disprove it with evidence: a test, a repro, or a code citation that shows it cannot happen. If `devin-flags.md` gives a Bug's title and location without its text, run `devin-fetch` once more; if the text is still missing, keep the Bug open under its title and location. Never merge it into another finding by guess. From round 2, mark each finding the previous round left open (in GitHub-review mode, the state file's `open` list) as closed (with the evidence) or open. Rounds 3 and 4 check only those findings and the diff since the last round.

   **Build one combined report — all three reviews WHOLE, verbatim** — so the fixer gets every finding in a single file, plus a machine-readable result block at the end so the **PR-approver can parse a verdict without re-reading prose**. Concatenate in order, each section the full file contents (or an explicit `_skipped: <reason>_` line if that reviewer didn't run), then append one ` ```json ` result block:

   ```bash
   COMBINED="<run_dir_A>/combined-review.md"
   {
     echo "# Combined PR Review — <repo>#<number> (<mode>)"
     echo
     echo "## Reviewer A — Correctness (nv-slang-bot)"
     echo
     cat "<run_dir_A>/final-review.md" 2>/dev/null || echo "_skipped_"
     echo
     echo "## Reviewer B — Devin Review"
     echo
     cat "<run_dir_B>/devin-flags.md" 2>/dev/null || echo "_skipped: no Devin URL / auth-wall / timeout (15 min) / browser-launch (transient)_"
     echo
     echo "## Reviewer C — Clarity"
     echo
     cat "<run_dir_C>/clarity-review.md" 2>/dev/null || echo "_skipped: clarity skills absent in checkout_"
     echo
     echo "## Result (machine-readable)"
     echo
     echo '```json'
     echo "$RESULT_JSON"
     echo '```'
   } > "$COMBINED"
   ```

   `$RESULT_JSON` is a single object the PR-approver consumes (its `commit_match` clause + verdict parse key on it). Build it from the summarizer + the runner's diff-integrity marker — never hand-guess the fields:

   ```json
   {"verdict":"<APPROVE|APPROVE_WITH_NITS|REQUEST_CHANGES>","bugs":<N>,"gaps":<N>,"questions":<N>,"diff_hash":"<run_dir_A integrity marker: the reviewed diff/patch hash>","reviewers_complete":<true|false>}
   ```

   - `verdict` — the same verdict as the `[Review Verdict]` message below. Report formats → **Verdict vocabulary** and the rule *Review against the maintainers' ask and the repository's rules* set it from the bugs and gaps of A, B, C and every subagent, never from the round number.
   - `bugs`/`gaps`/`questions` — Reviewer A's severity counts from the summarizer (🔴 bugs, 🟡 gaps, questions).
   - `diff_hash` — the diff-integrity marker the runner recorded for what it actually reviewed (`pr` mode: the head diff hash; `patch` mode: the patch hash).
   - `reviewers_complete` — `true` only if every dispatched reviewer finished (`wait-run.sh` exit 0) and drift==0; `false` if any errored, timed out, died (`wait-run.sh` 124 after the last call, or 125), or drift was nonzero.

   **Route the combined report by the request mode**, read from **the tasking message that started this review** (it arrived via `send_message` and is in your context — do not read any file). One live shape plus patch/branch:

   - **Fix-chain / mention (live `pr` mode)** — a fixer peer-review handoff or an `@nv-slang-bot` mention. Reply to parent AND forward to the fixer.
   - **patch / branch mode** — no live PR; reply to parent only.
   - **GitHub-review mode** — no fix chain: send nothing to the fixer, post per **Post review back to GitHub**, then reply to the parent with one line: the PR, the round, the findings counts, and posted, stale or incomplete.

   ```
   # reply to the requester (parent); GitHub-review mode sends its one line instead.
   send_file(to="parent", path="<run_dir_A>/combined-review.md")
   send_message(to="parent", in_reply_to=<id-of-review-request>, text="[Review Verdict] <repo>#<number> (<mode>)\n\n- **Verdict:** <APPROVE / APPROVE_WITH_NITS / REQUEST_CHANGES>\n- **Findings:** <X bugs, Y gaps, Z questions> (A: <counts>; B: <counts or skipped>; C clarity: <counts or skipped>)\n- **Earlier findings:** <N closed, M still open, or 'round 1'>\n- **Top concern:** <one-line of the highest-severity finding, or 'no bugs'>\n- **Test gaps:** <one-line of recommended tests, or 'none'>\n- **Disagreements:** <N A/B/C disagreements — see combined-review.md, or 'none'>\n- **Sent to:** <parent + fixer | parent only>")

   # live pr mode only: fix loop.
   send_file(to="slang-fixer", path="<run_dir_A>/combined-review.md")
   ```

   Notes:
   - `combined-review.md` (with its embedded ` ```json ` result) is what the fixer and the parent receive — one artifact, everyone sees the same whole report.

6. **Post review back to GitHub (authorized only)** {#post-review-to-github} — only when **the tasking message that started this review** (in your context — do not read any file) carries the `<github-post-authorized />` marker (emitted by the orchestrator's `slang-github-webhook` skill for an `@nv-slang-bot` mention or a reviewable PR); else a no-op. That same message carries the `REPO=<owner>/<name>` and `PR=<number>` lines — read the two values from it.

   **Decide each earlier thread** first, in both modes. Run `slang-pr-review-runner`'s `scripts/thread-decisions.py list "<REPO>" "<PR>" > <run_dir_A>/threads.json`: the bot's unresolved threads with their path, line and replies. For each one, read the code at that path in the PR head and every reply, and add an entry to `<run_dir_A>/thread-decisions.json`, `{"thread": <id>, "decision": ..., "reply": ...}`:

   - `fixed`: the new code addresses the finding. Reply in one line naming the commit that fixed it.
   - `no_longer_applies`: the code it concerned is gone, or a reply shows the finding was wrong. Reply with the reason in one sentence.
   - `still_applies`: no reply, unless a reply asked something (answer it in one or two sentences) or the code moved (name the new line).

   With no threads listed, write `[]`. A finding that has an open thread gets no new line comment.

   Both a mention and GitHub-review mode post the same shape, written for the PR author: a short summary plus one short comment per finding on its line.

   - `<run_dir_A>/github-review.md`, the summary, about 15 lines at most: a heading with the round and scope (full, or `<old>..<new>` short SHAs); Reviewer A's `**Verdict**` line; two or three sentences on what the PR does and whether it is sound; the counts of bugs, gaps and clarity items; on a later round, the earlier findings closed this round (title, and fixed or no longer applicable) and those still open (title and thread URL, or the full text for an open finding that has no thread, because a review is hidden once its threads are settled); and a line naming any reviewer that was incomplete or skipped. A's editorial table and process notes are working state, and its overview, findings table and inline section repeat the line comments, so none of them go in the summary.
   - `<run_dir_A>/inline-comments.json`, an array of `{path, line, body}` (plus `start_line` for a range), one per finding that has no open thread yet: each of A's inline comments, each Devin Bug that A does not already report, and each of C's items on lines the PR changes. A `body` is a severity and a bold one-line title (`🟡 **Gap: no test for a dynamic index**`), then at most two sentences, the problem and the fix, about 300 characters, then an optional code block of at most six lines. It keeps the source finding's facts, names and code and drops its background, alternatives and asides; the fixer gets the full text in the combined report. `path` is repo-relative and `line` is on the new side of the PR.

   If no reviewer produced output, post nothing.

   In GitHub-review mode, read `headRefOid` again right before posting. If it differs from `START_HEAD`, do not post: leave the state file unchanged, so the next round also covers these commits, tell the parent the head moved, and stop. The host sends the newer head once the author stops pushing.

   Substitute `<REPO>`, `<PR>` and `<BODY>` and run this only if the tasking message contained `<github-post-authorized />`. Always pass `--decisions <run_dir_A>/thread-decisions.json` and `--inline <run_dir_A>/inline-comments.json`. `post-review.sh` moves a comment whose line is not in the PR diff into the summary.

   ```bash
   SKILL_DIR=/path/to/slang-pr-review-runner   # resolve via skill registry
   [ -s "<BODY>" ] && "$SKILL_DIR/scripts/post-back.sh" --decisions <run_dir_A>/thread-decisions.json --inline <run_dir_A>/inline-comments.json "<REPO>" "<PR>" "<BODY>"
   ```

   Report result to parent: exit 0 = posted; exit 3 = no `pull_requests:write` (fall back to `send_file`); any nonzero = failure (final-review.md already sent). `post-back.sh` = `cleanup.sh` (post the decisions' replies, resolve the settled threads, mark outdated an earlier review whose threads are all settled; the group's decision model checks each decision when decisions are on) + `post-review.sh` (POST event=COMMENT, dismiss any non-COMMENT bot review). The line comments go in the same POST as the summary. After a GitHub-review post exits 0, write the state file: `head` = `START_HEAD`, this round, and the findings still open.

7. **Cleanup** {#cleanup} — If **Setup** created a draft PR solely for a Devin URL, close it (skip if `--keep-draft-pr`; never close the requester's PR in `pr` mode):

   ```bash
   gh pr close <draft-pr-number> -R <fork-repo> --delete-branch \
     --comment "Closed automatically by slang-pr-review workflow — was opened only to obtain a Devin Review URL."
   ```

## Mode invariants

- **Inner CLI produces, outer workflow posts.** Inner `claude` CLI always writes `final-review.md` and stops; posting is decided by **Post review back to GitHub**'s marker.
- **Bot reviews are always `event=COMMENT`** — never APPROVE / CHANGES_REQUESTED. `post-review.sh` hardcodes the state and dismisses any non-COMMENT bot review.
- **Cleanup targets `nv-slang-bot` only** — production `claude` / `github-actions` auto-reviews untouched; we coexist with `claude-pr-review.yml`.
- **Later rounds decide each earlier thread.** Before posting on a PR it reviewed before, the workflow decides each open bot thread. Only a fixed or no-longer-applicable thread is resolved, with a reply saying why; an earlier review is marked outdated only once none of its threads is open; the bot's other PR comments stay as they are.
- **403 = graceful degrade.** No `pull_requests:write` → exit 3, fall back to `send_file`. Affects `slang-coworkers/*`; `shader-slang/*` are write-capable.
- **Patch mode is sandboxed** — temp branch, reviewed, reset; no leak to `slang/master`. Skips Devin (no PR URL). Reviewer C still runs (sandboxes its own temp branch).
- **Reviewer C (clarity) runs in every round and mode** — wraps the checkout's `slang-review-clarity-workflow` (shader-slang/slang#11340). The clarity runner NEVER posts: the wrapper forbids `slang-review-post-github` and any GitHub-write tool; output is `clarity-review.md` only, sent to the fixer in the combined report. The workflow posts C's items on changed lines as line comments in the one review it posts.
- **Name any ad-hoc git worktree `wt-<pr-or-issue-num>-<tag>`** under `/workspace/agent/` (e.g. `wt-11544-verify`, not `slang-11544-verify`). The supervisor's worktree GC (supervise-issues §8) reaps every per-task checkout under that prefix, a linked worktree or a standalone `git clone`, after saving its unsaved work; a checkout under any other name is never discovered. Reviewer C's isolation worktree already follows this (`wt-clarity-*`).
- **Combined report is whole.** A + B + C are concatenated verbatim into `combined-review.md` and sent to the fixer un-summarized — the fixer sees every finding, not a digest. The `[Review Verdict]` message is the only summarized artifact.
- **Reviewer C drift watch.** C reads the `slang-review-*` skills live from the checkout. If shader-slang/slang renames/restructures them, C breaks at the read step — update `slang-clarity-review-runner`'s wrapper prompt to track the new skill names.
- **Devin is best-effort.** Reviewer A and C always produce the report; a Devin timeout, auth-wall or browser failure is noted in the verdict as skipped, not investigated. The page renders for anonymous viewers, draft PRs included; the first anonymous visit is what starts Devin's analysis, and when it finishes while the page is open Devin shows an "Analysis complete / View results" card that the fetch script clicks itself; Devin re-analyzes each new head on its own and there is nothing to click to force a refresh. If `devin-error.txt` shows the done-signals false on a fully rendered page (`devin-page.txt`), the fetch script's selectors are stale: report that upstream instead of retrying.
- **Disagreement = signal.** When A and B contradict, surface BOTH; let the human adjudicate.
- **Detached runs, short waits.** A and C are started with `--detach` and awaited only through `wait-run.sh`, each call bounded by `--timeout` below the Bash tool limit. The tool's timeout never reaches the inner run; a review that outlives the wait budget is reported as incomplete, never silently truncated.
- **Drift watch (Reviewer A).** The skill's `reference/validate.sh` (CI runs per PR) compares generated prompt + flags against a vendored production run log. Drift = upstream action changed; bump `claude-code-action.lock`.

## Operator notes (A/B testing)

A/B test a `REVIEW.md`, `.claude/agents/*` (Reviewer A), or `.claude/skills/slang-review-*` (Reviewer C) prompt change without modifying upstream:

1. Baseline: run once, capture severity counts.
2. Edit `/workspace/agent/slang/REVIEW.md`, a `.claude/agents/*.md`, or a `.claude/skills/slang-review-*/SKILL.md`; re-run; compare counts and `diff` the `final-review.md` / `devin-flags.md` / `clarity-review.md`.
3. Revert local edits before the next runtime run (the skills read them live). NEVER push from this coworker; surface as a proposal PR to shader-slang/slang.
