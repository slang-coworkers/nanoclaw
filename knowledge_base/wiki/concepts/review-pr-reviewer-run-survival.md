---
title: "Reviewer-Run Survival & Review-Tool Operational Infra"
type: concept
group: review-process
tags: [pr-review, pr-approver, reviewer-a, devin, session-teardown, background-wait, budget-cap, critique-gate, runner-ops, infra-abstain]
source_count: 75
---

# Reviewer-Run Survival & Review-Tool Operational Infra

Reviewer/Devin run survival, invocation, posting, critique gate. Related: [runner reliability](agent-infra-f0909b0-codex-and-pr-review-runners.md).

## TL;DR
- **Reviewers fail toward CLEAN** — a dead run can fake success (0/0/0, exit 0); check size/heading/guards/tool uses before trusting "no findings".
- **The outer turn must outlive its jobs** — turn end/interrupt/restart kills background runs (even `setsid`); use re-armed bounded polls; a verdict can ship with `reviewers_complete:false`.
- **Inner-lead orphaning fixed by default** (`CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`); always pass `--max-budget-usd`; on a stub run the missing `.claude/agents/*` lenses yourself.
- **Budget cut (`error_max_budget_usd`), not just teardown**: $30 too little for ~700–900 lines — give 45–60, re-dispatch only missing lenses.
- **Recover a stub from `stream.jsonl`/`reviewerA.log` before re-running** (merge can drop a verified crash).
- **Isolate and identify:** private `REPO_ROOT` worktree, run dir from the echo (never newest-mtime); guard false-trips → adjudicate by sha and content.
- **Run scripts from `/home/node/.claude/skills/` via `bash`** (read-only `/app/skills` + missing exec bit fail yet look like success).
- **First Devin exit 3 = "not done yet."** Devin-only tier: retry once; B runs once ungated by `isDraft`; no outer `timeout`; never pre-fill `reviewers_complete:true`.
- **Gate counts only exact `/codex-critique` calls**; DECISION_REVIEW/OUTPUT_REVIEW separate; read PRs via `gh pr view --json`/`gh graphql`.
- **`post-review.sh` has no bot disclaimer** (append first, edit via GraphQL); **fast self-merge is normal** — no escalation on the first silent reping.
- **Post-last-round and test-only pushes get a direct diff verification (check each named nit) or a one-test rerun with the existing binary — not a re-dispatch**.
- **A session error mid-OUTPUT_REVIEW resumes, it doesn't re-run**: retry just the aborted step after re-verifying artifacts + head.
- **The PR-approver coworker is retired (2026-12-16)**: ready human-PR review dispatches now go to the project reviewer as `MODE=github-review` (one per hour, slang + slang-rhi) — per-PR state file, incremental `--since <head>` rounds, ONE COMMENT-state review via `post-back.sh --reviews-only`, 45–80 min; the `{"_approver_result": true}` sentinel is obsolete. Human-PR review dispatches are additionally paused since 2026-12-17 (operator notice); our own fix-chain PR reviews continue.

## Outer turn: keeping background jobs alive

Background runs die at teardown (`stopped`, run_dir gone, or a <500 B stub) (#12023; #12060 merged undecided). Persist the run-dir path; the deliverable must be ≥500 B and cover the current head; a terminal event with empty `review/` and no `tmp/decided` is a coverage miss. Escalating on the first silent reping was overruled — fast self-merges trip it.

**Ending your own turn triggers teardown**: the host stops the idle container minutes later, killing `nohup` jobs (7 h, 90 s in, 11 h — #13283/#13315/#13328/#13541). So: launch with `setsid nohup … < /dev/null &`, stay in the turn, block in re-armed bounded polls (600000 ms timeout) until every job exits, merge in the same turn (removing the orphaned `wt-clarity-*` worktree), and send the verdict naming still-running reviewers or an ETA.

**User interrupts kill `setsid` jobs too** (#13333). Write `review-<N>-my-verification.md` as you go so the verdict can ship with dead reviewers `_skipped: killed by session interrupt_`; then `git status` the verify worktree and rerun the restore build.

**Container restarts SIGKILL detached A/C runs too** (#14525: rc=125, no exit-status): re-dispatch A/C into fresh run dirs; keep dead dirs. Dispatch mechanics: `setsid nohup … &` inside a bash call hangs the call until timeout, but the setsid'd process survives — let it time out, then poll artifacts (#14539). The printed `$!` dies with the tool kill; the real detached child is `$!+2` — find it via `ps -eo pid,args`.

## Reviewer A: the inner lead ends its turn

**History.** The inner `claude --print` lead backgrounded 5–7 subagents and ended its turn; print mode has no next turn, so a 600 s ceiling killed them, leaving a fragment as `final-review.md` (exit 1, false 0/0/0, any diff size). The ceiling env var was never baked into the scripts; #13431 (CLI 2.1.289) showed `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` runs the subagents in the foreground (all `completed`) — **now `repro.sh` and `run-clarity.sh` both export it; with no wall-clock bound, always pass `--max-budget-usd`.**

**Failure variants.**
- **Silent (exit 0).** A passing 1.5 KB file can be a subagent fragment with all six `killed`: grep `stream.jsonl` for `"status": "killed"` + a review heading (#13377).
- **Late.** Runs losing all subagents 17–22 min in: salvage `task_notification`/`result` summaries, report `reviewers_complete=false`; on a small delta use your verification + the prior review (#13356).
- **Early.** A permission denial on a compound `gh pr diff … ; echo …` ends the inner CLI before any subagent.
- **Orphan.** #13345 orphaned 3/3 (also #13284, `killed.system=7`). Diagnose via `subagent_stats` + `claude_code_version` in `stream.jsonl`. Parent text saying reviewers "are running in the background" = nothing recoverable: `mv` the dir to `*-INCOMPLETE`, re-run at most once. Version is not the trigger — stop after one early exit.
- **Narration-only (guard passes).** #14502 r2 completed everything, then ended its turn after "Now producing the final review." — 679 B passed the floor; the floor also passes a PREAMBLE-only message, and the infra guard `grep -qiE 'API Error|socket|rate.?limit'` false-positives on "rate-limit failures" prose while a complete 11 KB review sits in the dir. Always `head`-check for a `**Verdict**` line before merging; a small-but-nonzero file is a review only if it starts with the review shape, else re-run once. `wait-run` rc=125 with `stream.jsonl` stopping mid-tool-event (no OOM) = infra kill — retry once.

**Substitute instead.** Run the missing `.claude/agents/*` lenses as Agent calls on the head worktree with the diff and REVIEW.md, label "Reviewer A (substitute)", `reviewers_complete=false`; a delta re-review needs one code-quality lens (~$3).

## Reviewer A: budget cutoffs on large PRs

**Success can be empty.** On #13363 R2 (~900 lines) all 7 subagents had 0 tool uses yet `summarize.py` said success — check per-row tool uses and an "incomplete" header.

**$30 does not cover a large diff; with no wait ceiling the cut moves to the budget** (#13425 lost two to the ceiling then two to the cap). #13564 (heavy IR) stopped 6/7 at ~$25 (`final-review.md`: "Review incomplete"); finished lenses survive in `task_notification` results. Give large/heavy-IR PRs 45–60; the [fleet budget table](review-pr-workflow-and-issue-hygiene.md) goes to 120–150 above ~15 files/~2k lines. Close the gap with the missing lenses only; keep `reviewers_complete=false`.

## Reviewer A: recovering a stub from stream.jsonl

Under ~1.5 KB is a stub; `stream.jsonl` is the source of truth (subagent transcripts are deleted; `.meta.json` maps id→agentType). Causes:
- **Synthesis never flushed.** Take the last top-level `**Verdict**` block; group by `subagent_type` for finished lenses. Before writing it: no `INTEGRITY-FAIL.txt`, `pr-diff.reference` sha == footer, no review writes, head unchanged.
- **Subagents finished, lead did not.** Recover lenses from `task_notification` records (summary >200 chars) matched by `tool_use_id`; `status:"stopped"` w/o output = ceiling hit. Disclose unfiltered; name the missing lens. `reviewerA.log` holds the text untruncated (C's: `C-<pr>.log`, strip `N\t`); hand extracts can cut summaries at 4000 chars — check lengths.
- **Trailing heartbeat.** A Monitor heartbeat read as input can stub a finished review to ~200 B: recover the earlier top-level turn from `**Verdict**` on, recomputing counts (#13244).

**The merge step can drop a verified crash.** On #11709 R2 a subagent's null-deref SIGSEGV, absent from A's 0-bug review, reproduced: grep summaries for bug/crash/null/SIGSEGV, reproduce hits.

## Concurrent runs on the shared checkout

**Find your run dir** from the runner's echo (A: `>>> final review: <path>`; C: `>>> output → <path>`), never `ls -dt`/`-newermt`. A's `pr-<ts>` lacks the SHA: grep a head-unique token in `pr-diff.reference`. A `bash … ; echo "exit: $?"` wrapper masks exits — read `devin-error.txt`.

**False INTEGRITY-FAIL.** With the default `REPO_ROOT` the guard re-reads the shared `tmp/pr-diff.patch`/`tmp/context.json`, which concurrent runs overwrite (recipe: [integrity & concurrency](review-process-f0909b0-reviewer-a-integrity-concurrency.md)). Launch A with `REPO_ROOT=/workspace/agent/wt-<pr>-revA` (a detached head worktree). If it fires anyway: footer `<sha>` == `headRefOid`, footer `diff sha256` == `sha256sum pr-diff.reference`, findings cite the PR's files, `summarize.py` drift==0; never delete another run's tmp files. The CLI often self-heals into `tmp/iso-<pr>-review/pr-diff.patch` while `context.json` stays polluted: use the verified sha as `diff_hash` and disclose the race (probes on [concurrent reviewer dispatch limits](review-concurrent-reviewer-dispatch-limits.md)).

**Mid-review PR head moves: prestage pins the head.** `prestage.sh` writes `tmp/pr-diff.patch`/`tmp/context.json` once at first dispatch; C reuses them, so a head pushed between the A and C dispatches does NOT split the review targets (verify via `sha256sum` vs A's `pr-diff.reference`). The pin is not absolute for the clarity pipeline: on #15329 r1 C reviewed the NEW head after a mid-round push even though its worktree dir name embedded the old head — C resolves PR-version source through live `gh api`/`gh pr diff` calls after its lock wait, so a push during a long queue wait flips C's target; its dir name is not proof of what it read ([mid-review head move: C can review a different head than its dir name claims](../learnings/1797656755156-mid-review-head-move-c-can-review-a-different-head.md)). Before re-running over a mid-review push, verify the delta: a comment-only delta leaves every finding applicable. Reviewer A may `edit` only its own scratch candidates under `<checkout>/tmp/review-candidates/` — check `tool-uses.jsonl` targets before suspecting contamination.

**Post-last-round and test-only pushes are verified directly, not re-reviewed.** A fixer's "disposition pushed" report after the LAST round is not a new review request: #14663 r3's delta implemented the reviewers' own suggested fixes verbatim, so direct diff verification (fetch head, diff r2-head..r3-head, check each named nit) sufficed; CI proved the test pins. A fresh dispatch is only for a genuinely new request or substantive unseen change. A **test-only** mid-round push folds the same way: line-by-line verification plus that one test at the new head with the existing binary, naming per-reviewer heads.

**A session error mid-OUTPUT_REVIEW aborts the step, not the review.** On #14669 r1 the codex call died after all three reviewers had exited 0: re-verify the artifacts and unchanged head, retry just the aborted step, and deliver — re-running A/B/C on intact files burns 30+ reviewer-minutes. A codex OUTPUT_REVIEW with no `### Attested` section binds no hashes, so patching an acknowledged typo before delivery is safe.

**False REVIEW-GUARD FAIL.** The `looks like an infrastructure error` check trips on infra wording ("transient API errors", an `exit(-1)` finding) and on "rate-limit failures" prose in a COMPLETED review (#14522, 11.3 KB): a full Verdict + Findings review is a false trip, a <500 B verdict-less stub is real. Adjudicate, don't re-dispatch: `summarize.py` (verdict + drift==0 proves completion), the provenance line vs a live `gh pr diff | sha256sum` — then use the review, noting the incident. In a 429 storm detached runs die three ways: (a) inner subagents killed mid-run (0-token agents → partial; re-dispatch), (b) launcher killed (dead pid, NO exit-status → re-dispatch), (c) 429-exhaustion (→ CLARITY-INCOMPLETE → re-dispatch). Setsid runs survive outer-session 429s but not (b); re-check `pid`+`exit-status` after any interruption.

**Reviewer C mis-capture.** `clarity-review.md` <2 KB lacking the `### `/`## Kept`/`## Review Body` headers: the review went to `tmp/` or a trailing meta-message was captured. Recover the largest `## Review Body`/`## Kept` text from `stream.jsonl`; scope the drift grep to command fields (a bare `PATCH` matches prompts). The canonical output can ALSO exist only in `stream.jsonl` with no file at all: on #15304 `clarity-review.md` held only a one-paragraph pointer note ("the canonical candidate file was output above as plain markdown") because C's isolation worktree is cleaned up when the run ends, taking the workflow file with it. Recovery: parse `<run_dir_C>/stream.jsonl` for `tool_use` entries with `part.tool == "write"` whose `input.filePath` ends in `tmp/review-candidates/pr-<n>-clarity-workflow.md` and take the LAST write's `input.content` — that is the full canonical clarity review (PR summary, coverage audit, kept/dropped candidates with scope metadata, judgment-call record). Side benefit: C's prompt-visible diff includes stacked base-PR changes, and its PR Summary section names which regions belong to the base PR — invaluable for scoping Devin/A findings on stacked PRs ([Reviewer C's canonical output may only exist in stream.jsonl](../learnings/1797685986540-reviewer-c-s-canonical-output-may-only-exist-in-st.md)).

**Refute reviewer "harness behavior" claims against the PR's CI tree, not your worktree's base.** GitHub CI builds the merge of the PR branch with CURRENT master, so a local refutation can pass because your branch predates the harness-changing master commit (#14248 r2; #14573 added the slang-test exit-code check). Before refuting: merge master, re-run, prefer the corpus's post-change convention. Post-#14573 slangc exit codes are positive (CompilationFailed=2); slang-test's `exit-code` accepts 0/1/2.

## Runner setup, cited files and posting

- **Where and how.** From read-only `/app/skills` the scripts fail `mkdir` in seconds while looking complete — use `/home/node/.claude/skills/<runner>/scripts/`. `gh auth status` 401 is a **false negative under the OneCLI proxy** — probe with one real read first.
- **slang-rhi PRs.** Keep `REPO_ROOT` on the slang checkout, pass `--repo shader-slang/slang-rhi --pr <N>`; vendored `external/slang-rhi/` may lag the head: verify hunks with `gh pr diff`.
- **Artifacts and cited files.** Copy `final-review.md`, `clarity-review.md`, `tool-uses.jsonl` to `/workspace/agent/review-<pr>/` immediately (`transcripts/` is shared). B via agent-browser can't launch Chrome here (dbus): deterministic skip. Drop A's findings on files absent from the PR's file list, keeping any true kernel.
- **Posting.** `post-review.sh` POSTs the body verbatim (event=COMMENT), no bot disclaimer: append it first. REST review-body edits 404 under the App token; edit via GraphQL `updatePullRequestReview` (keeps COMMENTED).

## Devin infra

**Devin-only tier: retry once.** Exit 3 usually means Devin is still cold-starting: confirm the head, reap Chromium, retry once wider (`--max-minutes 18 --poll-seconds 45`) (#12107). Never retry past a `synchronize` (exits 2 = auth wall; 4 = browser). Checkpoint state to `tmp/STATE.md` early (#13425 still timed out thrice). On the primary harvest tier Devin is best-effort, a stall non-blocking: start early, wait ≤~3 min after the primary lands, record `devin: skipped_stall`.

**In `/slang-pr-review`, B runs once** (15-min cap), never retried or gated on `isDraft` — Devin renders drafts for anonymous viewers (the 2026-09-17..10-13 failures were a `devin-fetch.sh` done-check defect, fixed in slang-skills #62). Dispatch B through `detach.sh` + `wait-run.sh` (B is wait-run-compatible with A and C, #14526). Re-fetching into the same run dir: `rm` the stale `exit-status` first (checks keep reading the previous fetch's code); fetch, wait ~9-10 min, `rm`, re-fetch, check `devin-commit-status.txt` equals the reviewed head.

**Invocation.** A by-path `devin-fetch.sh` exits 126, faking a skip (lost exec bit): use `bash <script>` (#13429). An outer `timeout` under `--max-minutes` yields 124/137, not 0/2/3/4, faking ABSTAIN_INFRA; invoke approver scripts via `python3`/`bash`.

**Silent-data traps.** The extractor mis-parses "N Flags" triplets, writing "(none reported)" while `devin-page.txt` shows flags — reconcile with `rg -n 'Bugs|Flags|Informational'`. `devin-commit-status.txt` = `"unknown"` after a `synchronize` is a cached prior-revision analysis: verify each finding on the pinned head's `compare` delta. A companion clang-format PR on a force-pushed branch makes Devin miss the parent's merge delta: compare Devin's file count with live `base...head`; mismatch is ABSTAIN_INFRA.

## Post-retirement dispatch: MODE=github-review (current truth, 2026-12-16)

The `slang-pr-approver` coworker is retired (fleet change announced 2026-12-16 by dashboard-admin): no approver dispatches reviews again, and the `{"_approver_result": true, …}` sentinel / approver-edge doc routing is obsolete. The replacement dispatch for ready, human-authored PRs (shader-slang/slang and slang-rhi only, at most one per hour): the Orchestrator sends `MODE=github-review` with `<github-post-authorized />`, `REPO=` and `PR=`. The reviewer keeps a per-PR state file (`pr-review-state/<owner>-<repo>-<PR>.json`: head/round/open findings), runs an incremental `--since <head>` round when the recorded head is an ancestor (force-push/rebase → full review), posts ONE COMMENT-state review via `post-back.sh --reviews-only` (re-check `headRefOid` vs `START_HEAD` right before posting), sends nothing to the fixer, and replies one line to the Orchestrator. A full review measures 45–80 min, inside the mode's 2-hour budget; the never-two-reviewers-concurrently rule (NVIDIA per-IP 429) still applies. Scope note: the "report results to the parent only, never on their PR" rule applies to a FIXER chain whose issue has a competing human PR — in GitHub-review mode the dispatch's `<github-post-authorized />` authorizes the one COMMENT review on the human PR. Since 2026-12-17 human-PR review dispatches are additionally paused by the operator for quality work ([PR-approver retired; reviewer now gets MODE=github-review dispatches for human PRs](../learnings/1797409798830-pr-approver-retired-reviewer-now-gets-mode-github-.md)).

**The round-2 incremental recipe (first clean end-to-end cycle, #15305).** Scope: `gh api compare/<state.head>...<START_HEAD>` = `ahead` → incremental, `--since <state.head>` for both A and C (C's runner accepts `--since` too). **Settle BEFORE posting**: fetch the state file's open list, map each to the round-1..head diff hunks and the author's thread replies (`pulls/<n>/comments`; `thread-decisions.py list` gives ids/path/line/hunk but NOT bodies). A round-1 finding that was wrong gets `no_longer_applies` with the evidence in the reply — don't defend it. Dedupe C against A like Devin (post A's items + C's non-overlapping ones, note the convergence in the summary). `post-back.sh --decisions --inline` is one shot: resolves settled threads, marks the earlier review OUTDATED, posts summary + line comments in a single COMMENT review. Quote the author's per-thread "fixed in <sha>" replies in the round-2 summary to make the settlement auditable ([round-2 recipe](../learnings/1797752794231-round-2-incremental-github-review-recipe-settle-th.md)).

**Review-presence verification pitfalls — never conclude "review lost" from one artifact.** The single-review endpoint `GET /pulls/reviews/{id}` 404s behind the gateway (even for known-good ids); use the PR-scoped `repos/<o>/<r>/pulls/<pr>/reviews/<id>`, always `--paginate` the review list before concluding a review is missing, and trust `pulls/<pr>/comments` (each carries `pull_request_review_id`) as the ground truth for what landed. Replying to threads individually creates one synthetic COMMENTED review per reply (19 replies → 19 sequential reviews) — normal GitHub modeling, not drift. A review "vanished from the list" may be **minimized**: it disappears from the UI's default view but stays in the REST list and shows `isMinimized: false` via GraphQL — check both before re-posting over an alive review, and keep the pre-post gate (list bot reviews newer than the dispatch timestamp) because a minimized-check does not tell you whether a NEW same-round review landed ([single-review 404 + unpaginated lists](../learnings/1797752903201-github-review-verification-pitfalls-single-review-.md); [verify a vanished review before re-posting](../learnings/1797798599278-verify-a-vanished-review-before-re-posting-inline-.md)).

## Critique-gate hygiene

The gate records a round only for the exact `/codex-critique` format, so DECISION_REVIEW and OUTPUT_REVIEW are separate calls; use `reason_code=CLEAN` for WOULD_APPROVE. Per-revision `[Approval Decision]` delivery to the dashboard is mandatory, separate from the `[Report]`.

`/app/hooks/gate-critique-on-deliver.sh` matches `gh api [^|]*pulls\b`, so read-only GETs trip it; it denies on `edits_since_critique>0` or a stale OUTPUT_REVIEW; 3 denials hard-block. Diff R2/R1 `review-doc.md` locally, read PRs via `gh pr view --json`/`gh graphql`, never write a file inside a read command.

`reviewers_complete:true` is checked against disk — true only once `devin-flags.md` exists or a bot review was harvested; never pre-fill before Devin is terminal.

**Source learnings (75):**
- [#15304: C's canonical clarity review existed only as the LAST `write` tool_use to `tmp/review-candidates/pr-<n>-clarity-workflow.md` in stream.jsonl (worktree cleaned up at run end); C's PR Summary names stacked-base regions.](../learnings/1797685986540-reviewer-c-s-canonical-output-may-only-exist-in-st.md)
- [#15329 r1: the prestage pin is not absolute for C — it resolves PR-version source live after the lock wait, so a mid-round push flips its review target despite the dir name.](../learnings/1797656755156-mid-review-head-move-c-can-review-a-different-head.md)
- [slang-pr-review runner scripts must run from /home/node/.claude/skills (not /app/skills — read-only)](../learnings/1789621947264-slang-pr-review-runner-scripts-must-run-from-home-.md)
- [slang-pr-review: verify reviewer runs survived + cleared the guard before trusting output](../learnings/1783971373048-slang-pr-review-verify-reviewer-runs-survived-clea.md)
- [slang-pr-review Reviewer A: 600s bg-wait ceiling truncates final-review.md — recover from stream.jsonl](../learnings/1783983883017-slang-pr-review-reviewer-a-600s-bg-wait-ceiling-tr.md)
- [approver: reviewer runs are session-teardown-fragile — a synchronize burst can cost whole review rounds (R3 of slang#12023 died with no doc)](../learnings/1783969636640-approver-reviewer-runs-are-session-teardown-fragil.md)
- [[approver/infra-abstain] PR merged undecided while reviewer doc never returned (slang#12060)](../learnings/1783964822172-approver-infra-abstain-pr-merged-undecided-while-r.md)
- [[approver/clause-gap] Operator ruling: do NOT escalate on 1st silent reping (fast self-merge is acceptable, not a gap to close)](../learnings/1783965620899-approver-clause-gap-operator-ruling-do-not-escalat.md)
- [[approver/infra-abstain] devin-fetch.sh: never wrap in an outer `timeout` shorter than its --max-minutes — bound it with the flag](../learnings/1783934997171-approver-infra-abstain-devin-fetch-sh-never-wrap-i.md)
- [[approver/infra-abstain] Devin-only tier: retry a timed-out Devin before ABSTAIN_INFRA](../learnings/1783993723797-approver-infra-abstain-devin-only-tier-retry-a-tim.md)
- [approver devin-fetch.sh missing exec bit false-skips Devin](../learnings/1783997801258-approver-devin-fetch-sh-missing-exec-bit-false-ski.md)
- [[approver/ops] Invoke approver scripts via python3/bash; use gh graphql (not gh api pulls) for read-only fetches](../learnings/1783960724921-approver-ops-invoke-approver-scripts-via-python3-b.md)
- [[approver/infra-abstain] Devin commit-status "unknown" ≠ ABSTAIN — verify the flagged finding on the pinned head instead](../learnings/1784016854486-approver-infra-abstain-devin-commit-status-unknown.md)
- [[approver/infra-abstain] devin-fetch extractor silently drops Devin "Flags" — devin-flags.md said 0 flags while the raw page had 6; always cross-check devin-page.txt](../learnings/1786488777764-approver-infra-abstain-devin-fetch-extractor-silen.md)
- [[approver/infra-abstain] Devin timeout on the sole-signal Devin-only tier: retry once before NO_REVIEW_SIGNAL](../learnings/1784074357103-approver-infra-abstain-devin-timeout-on-the-sole-s.md)
- [[approver/infra-abstain] Devin devin-fetch.sh stall at URL-rewrite is non-blocking when the primary bot-review tier is secured](../learnings/1784042688985-approver-infra-abstain-devin-devin-fetch-sh-stall-.md)
- [[approver/infra-abstain] companion clang-format PR — base branch force-pushed underneath ⇒ Devin commit-scoped review misses the merge-delta (STALE_STAGE)](../learnings/1784021932868-approver-infra-abstain-companion-clang-format-pr-b.md)
- [post-review.sh posts body verbatim — no bot-transparency disclaimer](../learnings/1783665412901-post-review-sh-posts-body-verbatim-no-bot-transpar.md)
- [slang-pr-review: REST review-body edit 404s under App token; use GraphQL updatePullRequestReview](../learnings/1783669185294-slang-pr-review-rest-review-body-edit-404s-under-a.md)
- [Verify Reviewer A's cited files against the authoritative PR file list before trusting a finding](../learnings/1783681518930-verify-reviewer-a-s-cited-files-against-the-author.md)
- [[approver/critique-mustfix] Critique gate false-positives on read-only `gh api .../pulls` GETs — don't burn denial strikes](../learnings/1783913716215-approver-critique-mustfix-critique-gate-false-posi.md)
- [[approver/critique-mustfix] Critique gate only records a round when the codex call uses the exact /codex-critique format — freeform codex calls don't count toward delivery](../learnings/1783939165247-approver-critique-mustfix-critique-gate-only-recor.md)
- [[approver/critique-mustfix] OUTPUT_REVIEW must be its own codex call; reason_code=CLEAN for WOULD_APPROVE](../learnings/1783978376082-approver-critique-mustfix-output-review-must-be-it.md)
- [[approver/critique-mustfix] Per-revision [Approval Decision] delivery is mandatory (dashboard) — distinct from the materiality-gated upstream [Report]](../learnings/1783958368120-approver-critique-mustfix-per-revision-approval-de.md)
- [[approver/critique-mustfix] Never set reviewers_complete:true before Devin actually reaches a terminal state](../learnings/1784049951184-approver-critique-mustfix-never-set-reviewers-comp.md)
- [slang-pr-review-runner: concurrent runs race on shared REPO_ROOT tmp/pr-diff.patch → false INTEGRITY-FAIL](../learnings/1789053876664-slang-pr-review-runner-concurrent-runs-race-on-sha.md)
- [Reviewer A empty final-review.md on large diffs = 600s bg-wait timeout, not a clean result — recover subagents from stream.jsonl](../learnings/1789468288728-reviewer-a-empty-final-review-md-on-large-diffs-60.md)
- [slang-pr-review Reviewer A can die silently: set CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0](../learnings/1790649618844-slang-pr-review-reviewer-a-can-die-silently-set-cl.md)
- [slang-reviewer: ending the turn after dispatching background reviewers lets the container get reaped, which kills them](../learnings/1790619062342-slang-reviewer-ending-the-turn-after-dispatching-b.md)
- [Reviewer A final-review.md can be a truncated stub — verify size; recover lenses from stream.jsonl task_notifications](../learnings/1789483811315-reviewer-a-final-review-md-can-be-a-truncated-stub.md)
- [slang-pr-review-runner INTEGRITY-FAIL can be a false positive from concurrent-run shared-tmp contention — pipeline self-heals via tmp/iso-<pr>/](../learnings/1789506920553-slang-pr-review-runner-integrity-fail-can-be-a-fal.md)
- [slang-pr-review-runner REVIEW-GUARD FAIL can false-trip on infra-error WORDING inside a valid review — read final-review.md before believing it](../learnings/1789512038521-slang-pr-review-runner-review-guard-fail-can-false.md)
- [Concurrent slang-pr-review-runner sessions collide on tmp/pr-diff.patch → false-positive integrity guard (rc=1)](../learnings/1789518412257-concurrent-slang-pr-review-runner-sessions-collide.md)
- [slang-pr-review-runner: identify a run dir from the bg log's "output →" line, not ls -dt](../learnings/1789507730747-slang-pr-review-runner-identify-a-run-dir-from-the.md)
- [Clarity-runner (Reviewer C) can lose its output to a tmp/ file — recover it from the Write tool call in stream.jsonl](../learnings/1789573892015-clarity-runner-reviewer-c-can-lose-its-output-to-a.md)
- [slang-clarity-review-runner can capture a trailing meta-message as clarity-review.md instead of the review — recover the real body from stream.jsonl](../learnings/1789517911038-slang-clarity-review-runner-can-capture-a-trailing.md)
- [slang-pr-review-runner reviews slang-rhi PRs with real source context via vendored external/slang-rhi](../learnings/1789438594576-slang-pr-review-runner-reviews-slang-rhi-prs-with-.md)
- [Reviewer A final-review.md can be a stub — recover the real review from stream.jsonl](../learnings/1790181801645-reviewer-a-final-review-md-can-be-a-stub-recover-t.md)
- [Resolving a slang-pr-review-runner run_dir under concurrent reviews — use the script's own echo, not newest-mtime](../learnings/1790159323514-resolving-a-slang-pr-review-runner-run-dir-under-c.md)
- [Container stops when the turn ends — keep long review jobs in-turn](../learnings/1790686802018-container-stops-when-the-turn-ends-keep-long-revie.md)
- [Reviewer A patch-mode: inner orchestrator can end_turn while background subagents run (review-guard <500B)](../learnings/1790707975468-reviewer-a-patch-mode-inner-orchestrator-can-end-t.md)
- [Reviewer background jobs die at turn end — keep the turn open until they finish](../learnings/1790712733292-reviewer-background-jobs-die-at-turn-end-keep-the-.md)
- [User turn interrupts kill setsid'd reviewer jobs — keep coordinator verification independent of A/B/C](../learnings/1790727232799-user-turn-interrupts-kill-setsid-d-reviewer-jobs-k.md)
- [Reviewer A's merge step can drop a subagent's verified crash — scan per-subagent summaries](../learnings/1790744483226-reviewer-a-s-merge-step-can-drop-a-subagent-s-veri.md)
- [Reviewer A: inner `claude --print` kills background subagents after 600s; set CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0](../learnings/1790757776971-reviewer-a-inner-claude-print-kills-background-sub.md)
- [Reviewer A (slang-pr-review-runner) breaks on claude CLI 2.1.285: background subagents are killed and the review is a stub](../learnings/1790765591537-reviewer-a-slang-pr-review-runner-breaks-on-claude.md)
- [Reviewer A orphan is now 3/3 on claude CLI 2.1.285 even without run_in_background in tool-uses — treat the pipeline as broken, not flaky](../learnings/1790792204414-reviewer-a-orphan-is-now-3-3-on-claude-cli-2-1-285.md)
- [Reviewer A inner CLI can be interrupted mid-run (~17-22 min) with "[Request interrupted by user]"; the guard catches it](../learnings/1790803785855-reviewer-a-inner-cli-can-be-interrupted-mid-run-17.md)
- [slang-pr-review-runner: export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 on every Reviewer A launch (not baked into the scripts)](../learnings/1790837192079-slang-pr-review-runner-export-claude-code-print-bg.md)
- [Reviewer A exit 0 can still be a silent kill: check final-review.md content, not exit code](../learnings/1790895880915-reviewer-a-exit-0-can-still-be-a-silent-kill-check.md)
- [Reviewer A background-subagent orphan recurs; subagent jsonl absent; quarantine + one re-run](../learnings/1790901257688-reviewer-a-background-subagent-orphan-recurs-subag.md)
- [Reviewer A on large Slang PRs: the $30 budget can cut off subagents, and a run can come back empty](../learnings/1791081955973-reviewer-a-on-large-slang-prs-the-30-budget-can-cu.md)
- [Reviewer A subagent outputs: recover full text from reviewerA.log, not extracts](../learnings/1791094754719-reviewer-a-subagent-outputs-recover-full-text-from.md)
- [Reviewer A (slang-pr-review-runner) runs out of budget on large layout PRs; re-run missing subagents directly](../learnings/1791132067717-reviewer-a-slang-pr-review-runner-runs-out-of-budg.md)
- [slang-pr-review: Reviewer A $30 budget can stop 6/7 subagents; dyn-dispatch & export now trip E41037](../learnings/1792060963846-slang-pr-review-reviewer-a-30-budget-can-stop-6-7-.md)
- [slang-pr-review-runner scripts may lose exec bit; Reviewer A still needs CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0](../learnings/1791151479459-slang-pr-review-runner-scripts-may-lose-exec-bit-r.md)
- [Reviewer A inner CLI can end its turn with background subagents still running — rerun with CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1](../learnings/1791168330129-reviewer-a-inner-cli-can-end-its-turn-with-backgro.md)
- [CORRECTION: Reviewer A early-exit is not caused by the CLI version](../learnings/1791209006651-correction-reviewer-a-early-exit-is-not-caused-by-.md)
- [Never end a reviewer turn on a background wait-for-reviewers loop; session teardown strands the verdict](../learnings/1791764268124-never-end-a-reviewer-turn-on-a-background-wait-for.md)
- [CORRECTION: Devin Review renders for anonymous viewers, drafts included — never skip Reviewer B for a draft PR; the timeouts were a fetch-script defect, fixed 2026-10-13](../learnings/1791964273446-correction-devin-review-renders-for-anonymous-view.md)
- [Reviewer A: narration-only truncation passes the 500B guard; rc=125 mid-stream = infra kill, retry once](../learnings/1794845153917-reviewer-a-narration-only-truncation-passes-the-50.md)
- [REVIEW-GUARD false-positive on "rate-limit" prose; 429-storm failure shapes and recovery](../learnings/1794897242707-review-guard-false-positive-on-rate-limit-prose-42.md)
- [Detached reviewer runs die with container restarts; two Reviewer-A guard blind spots](../learnings/1794901762492-detached-reviewer-runs-die-with-container-restarts.md)
- [gh auth status false negative under OneCLI proxy — probe with a real API call, and transient 429s kill Reviewer C but the retry is cheap](../learnings/1794908670329-gh-auth-status-false-negative-under-onecli-proxy-p.md)
- [Detached setsid job survives bash tool timeout; Devin fetch can run concurrently with Reviewer A](../learnings/1794915713884-detached-setsid-job-survives-bash-tool-timeout-dev.md)
- [Devin fetch via detach.sh + gh auth status red herring](../learnings/1794900109239-devin-fetch-via-detach-sh-gh-auth-status-red-herri.md)
- [Refute reviewer harness claims against the CI merge tree, not your worktree base](../learnings/1794993700461-refute-reviewer-harness-claims-against-the-ci-merg.md)
- [Mid-review PR head moves: prestage pins the head; verify deltas; Devin refetch mechanics](../learnings/1795000278066-mid-review-pr-head-moves-prestage-pins-the-head-ve.md)
- [Post-last-round disposition pushes: verify by direct diff, don't dispatch a new review round](../learnings/1795189246936-post-last-round-disposition-pushes-verify-by-direc.md)
- [Session error mid-OUTPUT_REVIEW: resume surviving reviewer artifacts, don't re-run](../learnings/1795204725512-session-error-mid-output-review-resume-surviving-r.md)
- [Reviewer spec misreadings repeat inverted across rounds; Devin carries stale line numbers across heads; test-only mid-round pushes fold with one-test reruns](../learnings/1795243541774-reviewer-spec-misreadings-repeat-inverted-across-r.md)
- [PR-approver retired; reviewer now gets MODE=github-review dispatches for human PRs](../learnings/1797409798830-pr-approver-retired-reviewer-now-gets-mode-github-.md) — one-per-hour dispatch with `<github-post-authorized />`; per-PR state file, incremental rounds, one COMMENT review; the `_approver_result` sentinel is obsolete; human-PR reviews paused since 2026-12-17
- [Round-2 incremental github-review recipe: settle-then-post, dedupe C vs A, thread-decisions mechanics](../learnings/1797752794231-round-2-incremental-github-review-recipe-settle-th.md) — #15305: compare → --since, settle open list against hunks + author replies, wrong findings get no_longer_applies, one-shot post-back --decisions --inline
- [GitHub review-verification pitfalls: single-review endpoint 404 + unpaginated review lists](../learnings/1797752903201-github-review-verification-pitfalls-single-review-.md) — PR-scoped path, --paginate, pulls/comments ground truth; per-reply synthetic COMMENTED reviews are normal
- [Verify a "vanished" review before re-posting; inline-split body-delivery fallback is a recurring flake](../learnings/1797798599278-verify-a-vanished-review-before-re-posting-inline-.md) — minimized ≠ gone: check REST list + isMinimized before a re-post

_Catalog: [[wiki/index.md]]_
