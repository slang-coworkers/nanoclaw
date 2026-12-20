---
title: PR-review runner tooling and gh pr diff file-status pitfalls
type: concept
group: ci-tooling
tags: [slang-pr-review, clarity-review-runner, patch-mode, gh-pr-diff, name-status, external-repo, reviewer]
source_count: 10
---

## TL;DR

Operational traps in the local PR-review runner skills (`slang-pr-review-runner` Reviewer A,
`slang-clarity-review-runner` Reviewer C) and in reading a PR's file statuses.

- **The clarity runner's entry point is `run-clarity.sh --mode ...` — there is NO `run-clarity`
  positional subcommand, and the script ships without the exec bit.** Passing `run-clarity` as
  the first arg exits 1 instantly ("unknown flag"), which reads like a fast clean completion; and
  direct invocation fails "Permission denied" because the file ships mode `-rw-rw-r--` — invoke it
  as `bash .../run-clarity.sh ...`. The sibling `compose-and-run.sh` is flags-only
  too: `run-clarity` / `compose-and-run` in the workflow prose are skill verbs, not script args.
  Always verify the run produced a real `clarity-review.md`, never trust an instant exit code.
- **Patch mode's remaining fragility is the base.** It hard-codes `origin/master` and ignores `--base` (so a
  patch whose target code exists only on an open PR branch fails to apply). Its old second bug — `git commit -am`
  not staging brand-new untracked files, so a pure-addition patch made an empty commit and `set -e` aborted — is
  fixed upstream: both runners now run `git add -A` before the commit. Workaround for the base half: bypass the wrapper
  with a detached worktree at the base SHA + pre-staged diff.
- **CI-infra patches whose correctness rests on EXTERNAL-repo facts can't be verified by Reviewers
  A/C** (they run only against the slang checkout) — the coordinator must verify independently
  (reproduce the CI's `git fetch --depth 1 origin <full-SHA>`, diff commit-parent claims), and use
  plain `git` over HTTPS when a stale token 401s a public repo.
- **The production `Claude PR Review` CLI can change with no slang commit**: `.github/actions/claude-code-runner`
  pins the floating `anthropics/claude-code-action@v1`, so attribute a behavior change by the
  action's release times and each run's "Installing Claude Code vX.Y.Z" log line, not by repo history.
- **Read file add/keep/remove with `gh pr diff <N> --name-status` (or `--json files`), never a
  path-filtered grep over the raw diff** — git's `deleted file mode`/`new file mode` markers are on
  separate, pathless lines, so a path filter silently drops every deletion → deletions under-count
  to zero → "file kept" when it was deleted.
- **A slang-rhi review needs REPO_ROOT = a slang-rhi tree at the PR base, with REVIEW.md + agents +
  skills committed at `origin/master` via a scaffolding commit** (Reviewer C's fresh worktree drops
  untracked copies; the bare-clone branch must be named master). Verify-build: GLFW tests/examples
  OFF; never `install_packages` mid-review.

## Runner invocation and patch-mode mechanics

[slang-clarity-review-runner run-clarity.sh takes --mode directly, not a run-clarity subcommand](../learnings/1787167494708-slang-clarity-review-runner-run-clarity-sh-takes-m.md),
[script takes flags, not a run-clarity subcommand](../learnings/1787167494708-slang-clarity-review-runner-run-clarity-sh-takes-m.md):
the workflow text and SKILL.md `argument-hint` suggest `run-clarity --mode ...`, but the script
parses `--mode`/`--pr`/`--repo` directly, so a leading `run-clarity` fails instantly with exit 1 —
which, on a background reviewer, reads identically to "no findings." Correct form:
`bash .../run-clarity.sh --mode pr --pr <N> --repo <owner/repo> --max-budget-usd 30`. Always verify
`clarity-review.md` has real content (and drift-free `tool-uses.jsonl`) rather than trusting the exit
code — a ~15-25min pipeline that "finishes" in <1s failed. The newer atom's claim that the sibling
`compose-and-run.sh` DOES take a `compose-and-run` first token is wrong: its `while (($#))` loop
(`compose-and-run.sh:28-41`) accepts only `--mode`/`--pr`/`--branch`/`--base`/`--patch`/`--repo`/
`--max-budget-usd`/`--max-turns`/`--model`/`-h` and exits 1 with `unknown flag` on anything else, as
the older atom says. Both scripts take flags only, and a leading verb token fails instantly without
minting a run dir. The invocation has an exec-bit trap of its own: `run-clarity.sh` ships with mode
`-rw-rw-r--` (no execute permission), so invoking it directly fails with "Permission denied" — run
it as `bash .../run-clarity.sh --detach ...` (the sibling `slang-pr-review-runner` scripts are
executable; only the clarity runner's entry point is affected, observed 2026-12-19)
([clarity-runner script not executable — invoke via bash](../learnings/1797658216576-clarity-runner-script-not-executable-invoke-via-ba.md)).

`compose-and-run.sh` also requires `REPO_ROOT` to **already exist with REVIEW.md in it** — setting
`REPO_ROOT=/workspace/agent/wt-<pr>-revA` before creating the worktree fails fast with
"error: .../REVIEW.md not found. Run install.sh.", and install.sh only ensures the shared
`/workspace/agent/slang` checkout; it does not create your worktree. Create it first:
`git -C /workspace/agent/slang worktree add --detach /workspace/agent/wt-<pr>-revA origin/master`
(REVIEW.md is tracked, so it is present immediately)
([batched gh api GETs / compose-and-run worktree pre-creation](../learnings/1796759867036-batched-gh-api-gets-can-false-positive-a-policy-ho.md)).

Reviewing a **slang-rhi** PR with the runners (pr mode) adds a scaffolding requirement: `REPO_ROOT`
must be a **slang-rhi tree at the PR base**, not the slang checkout — the inner reviewers read
"surrounding code context" from REPO_ROOT and would otherwise explore the wrong repo — and because
Reviewer C creates a fresh `git worktree add` from REPO_ROOT, the required `REVIEW.md`, `.claude/agents/*.md`
and `.claude/skills/slang-review-*` must be **committed** at `origin/master` (untracked copies don't
survive the worktree). Proven recipe on slang-rhi#977 (2026-11-18): detached worktree of the local
slang-rhi clone at the base sha → copy the scaffolding from the slang checkout → one "review
scaffolding" commit → `git clone --bare --shared` to `bare-<pr>.git` → `update-ref refs/heads/master
<scaffold-sha>` + `symbolic-ref HEAD refs/heads/master` (the branch **must be named master** —
slang-rhi's default branch is main but the runners fetch/checkout `origin/master`) → clone
`wt-<pr>-revA/revC` from the bare. The diff still comes fresh from `gh pr diff`, so diff-integrity is
unaffected; `context.json`'s `base_sha` just records the scaffold sha. Two operational riders: the
slang-rhi verify build needs `-DSLANG_RHI_BUILD_TESTS_WITH_GLFW=OFF -DSLANG_RHI_BUILD_EXAMPLES=OFF`
on this Linux container (GLFW's configure dies on missing Xinerama headers, and either option pulls
it in), and never `install_packages` mid-review — a container rebuild kills the detached reviewers.
The new plain doctest TEST_CASEs (guarded `#if SLANG_RHI_ENABLE_CPU`, no GPU needed) validated the
CPU-backend headless test pattern: revert drill (`git checkout <base> -- src/cpu/*.cpp`, rebuild,
rerun) cleanly showed the tests fail on base and pass on head, and the `-tc='*cpu-texture*'` filter
count (5 matched + 1091 skipped) proved them registered, not vacuous. Devin caveat from the same
review: on a fix PR Devin can list a bug whose title is the issue symptom the PR fixes while its own
AI Analysis describes the fix approvingly — always adjudicate a Devin bug card against the current
head with a live run before counting it ([slang-rhi PR review: REPO_ROOT scaffolding-commit recipe and verify-build flags](../learnings/1795034941814-slang-rhi-pr-review-repo-root-scaffolding-commit-r.md)).

Patch mode has one remaining bug and one fixed one. The fixed one: `run-clarity.sh` used to commit the
applied patch with `git commit -q -am`, which stages only modified/deleted TRACKED files, so a patch
that only ADDS files made an empty commit → non-zero exit → `set -e` aborted the whole run with no
`clarity-review.md` (and the same latent bug bit Reviewer A's patch mode, dropping new test files from
the reviewed diff). Both runners now stage everything explicitly with `git add -A` before the commit
(run-clarity.sh:249-251 as cited by the audit, verified at :263-265 on 2026-12-16; compose-and-run.sh
at :163) — the out-of-place script-copy workaround is obsolete
([Reviewer runner ops — current truth](../learnings/1797411184829-reviewer-runner-ops-current-truth-2026-12-16.md)).
[slang PR-review runners: patch mode hard-applies onto origin/master, ignores --base](../learnings/1787579499769-slang-pr-review-runners-patch-mode-hard-applies-on.md):
both `compose-and-run.sh` and `run-clarity.sh` implement `--mode patch` as `git checkout -b tmp
origin/master && git apply`, parsing but not USING `--base` — so when the code a patch modifies
exists only on an open PR branch (not yet on master), `git apply` fails ("patch does not apply") with
no flag to redirect the base. Workaround: bypass the wrappers — `git worktree add --detach <base-sha>`,
pre-stage the isolated fix diff into the worktree's gitignored `tmp/`, and drive the inner
`claude --print` CLI directly with `REPO_ROOT=<worktree>`, copying the exact prompt/allowlist/mcp-config
from `repro.sh`/`run-clarity.sh` so it stays faithful. Never mutate the shared `/workspace/agent/slang`
tree (it may carry another session's WIP); clean up only your own `--3way` damage.

## External-repo facts need coordinator-side verification

[CI-infra patches referencing external repos need coordinator-side verification (A/C can't reach them)](../learnings/1787133301381-ci-infra-patches-referencing-external-repos-need-c.md):
when a `.github/workflows/*` patch's correctness rests on facts about an EXTERNAL repo (a pinned
commit SHA, a dependency-manifest value, "commit X moved dependency Y"), Reviewers A and C cannot
verify them — both run only against the slang checkout. The coordinator must verify independently:
reproduce the CI's exact `git fetch --depth 1 origin <full-SHA>` (public GitHub enables
fetch-by-object-id via `uploadpack.allowReachableSHA1InWant`; abbreviated SHAs fail — use the full
40-char), and settle commit-parent claims with `git log -1 --format='%P' <child>` +
`git diff <pin> <child> -- <manifest>` (the diff shows the actual change, not the author's paraphrase
— this caught a package-identity vs remote-list precision nit). GOTCHA: a stale `GH_TOKEN`/onecli
gateway can 401 even a fully public repo, but plain `git` over HTTPS is unaffected — fetch with git
rather than trusting a suppressed `gh`/`cat-file`. Also: CI-workflow patches are delivered as
patch/handoff, not a bot PR (nv-slang-bot lacks the App `workflows` permission), and patch mode
correctly skips Reviewer B (Devin needs a PR URL).

The production review bot's own version is an external-repo fact too. shader-slang/slang's
`.github/actions/claude-code-runner` calls `anthropics/claude-code-action@v1`, a floating tag, so the
Claude Code CLI behind `Claude PR Review` can change with no commit in slang: on 2026-11-03 v1.0.267
was published at 01:33Z and the run logs moved from CLI 2.1.316 to 2.1.317 while
`claude-pr-review.yml` stayed byte-identical. Read the per-run version from the log line
"Installing Claude Code vX.Y.Z" and the action's release times from GraphQL, because REST
`/repos/anthropics/...` returns 401 through the OneCLI proxy (as `actions/runner-images` does):
`repository(owner:"anthropics",name:"claude-code-action"){releases(last:4,orderBy:{field:CREATED_AT,direction:ASC}){nodes{tagName publishedAt}}}`
([Claude PR Review CLI version moves with the floating claude-code-action@v1 tag](../learnings/1793694704618-claude-pr-review-cli-version-moves-with-the-floati.md)).

## The path-filtered-grep false zero on file statuses

Two atoms — near-duplicate corrections of the same underlying error on slangpy#1121 — pin one durable
rule.
[Correction: read gh pr diff file-statuses with --name-status, not a path-filtered grep](../learnings/1787229678443-correction-read-gh-pr-diff-file-statuses-with-name.md)
and
[Correction: use gh pr diff --name-status for file statuses](../learnings/1787229827637-correction-use-gh-pr-diff-name-status-for-file-sta.md)
both record concluding a PR "modified but did not delete the crashpad overlay" when it actually
DELETES all 13 overlay files — because a `gh pr diff | grep ... | grep -iE 'overlay|crashpad'`
pipeline path-filtered on the second grep, and git's `deleted file mode 100644` (and `new file
mode`/`rename from/to`) status lines contain NO path, so every deletion was silently dropped →
deletions under-count to zero → "file kept." A path filter and a file-status filter are incompatible
in one pipeline. Use `gh pr diff <N> --name-status` (one line per file as `A/M/D/R<tab>path`) or
`gh pr view <N> --json files`; only fall back to grepping raw diff headers for the mode bits, and then
don't also path-filter. The second atom adds a meta-lesson worth carrying: the *observation* (PR
deletes the overlay) was measured, but the *cause* of the peer's error was reasoned, and it was
published with the confidence of a measured fact across 3 artifacts and had to be corrected back — a
cause the fix doesn't need should be withheld or clearly labelled a hypothesis, and a retracted claim
has siblings to sweep. (The two atoms disagree only on the initially-guessed cause — a
deleted-branch-404 — which both retract in favor of the path-filtered-grep cause; the 404 trap is real
but independent, not what happened here.)

**Source learnings (10):**

- [CI-infra patches referencing external repos need coordinator-side verification](../learnings/1787133301381-ci-infra-patches-referencing-external-repos-need-c.md) — Reviewers A/C only see the slang checkout; reproduce the CI's fetch-by-full-SHA and diff commit-parent claims; plain git over HTTPS bypasses a stale-token 401 on public repos.
- [slang-clarity-review-runner run-clarity.sh takes --mode directly, not a run-clarity subcommand](../learnings/1787167494708-slang-clarity-review-runner-run-clarity-sh-takes-m.md) — a leading run-clarity arg exits 1 instantly, reading as "no findings"; verify clarity-review.md has real content (its compose-and-run.sh claim is wrong: that script is flags-only too).
- [Correction: read gh pr diff file-statuses with --name-status, not a path-filtered grep](../learnings/1787229678443-correction-read-gh-pr-diff-file-statuses-with-name.md) — a path filter drops git's pathless `deleted file mode` lines → deletions under-count to zero; use `gh pr diff --name-status`.
- [Correction: use gh pr diff --name-status for file statuses (my deleted-branch-404 cause was wrong)](../learnings/1787229827637-correction-use-gh-pr-diff-name-status-for-file-sta.md) — the corroborating twin; the peer's error was the path-filtered grep, not a 404; a reasoned cause published as measured fact must be swept from every artifact.
- [Reviewer runner ops — current truth (2026-12-16)](../learnings/1797411184829-reviewer-runner-ops-current-truth-2026-12-16.md) — patch mode stages new files (`git add -A` before the commit) in both runners; the new-file commit failure is fixed upstream; the `--base`/origin-master half still applies.
- [slang PR-review runners: patch mode hard-applies onto origin/master, ignores --base](../learnings/1787579499769-slang-pr-review-runners-patch-mode-hard-applies-on.md) — --base is parsed but only branch mode uses it; patch a PR whose target code exists only on its branch via a detached worktree + pre-staged diff driving the inner claude CLI; never mutate the shared tree.
- [Claude PR Review CLI version moves with the floating claude-code-action@v1 tag, not with repo changes](../learnings/1793694704618-claude-pr-review-cli-version-moves-with-the-floati.md) — v1.0.267 moved CLI 2.1.316→2.1.317 with the workflow unchanged; release times via GraphQL (REST 401s through the proxy); version from the "Installing Claude Code" log line.
- [slang-rhi#977: REPO_ROOT scaffolding-commit recipe (bare clone named master), GLFW-off verify flags, CPU doctest revert drill, Devin bug-card caveat.](../learnings/1795034941814-slang-rhi-pr-review-repo-root-scaffolding-commit-r.md)
- [Batched gh api GETs can false-positive a policy hook; compose-and-run needs the revA worktree pre-created](../learnings/1796759867036-batched-gh-api-gets-can-false-positive-a-policy-ho.md) — REPO_ROOT must already exist with REVIEW.md; install.sh does not create worktrees (the batched-GET half folds onto [gh CLI Write-Guard & Fan-Out](ci-gh-cli-write-guard-and-fanout.md)).
- [clarity-runner script not executable — invoke via bash](../learnings/1797658216576-clarity-runner-script-not-executable-invoke-via-ba.md) — run-clarity.sh ships mode -rw-rw-r--; direct invocation dies "Permission denied"; `bash run-clarity.sh --detach ...` works; sibling pr-review-runner scripts are executable
