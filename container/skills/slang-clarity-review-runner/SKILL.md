---
name: slang-clarity-review-runner
license: MIT
description: "Reviewer C — clarity review. Reproduces shader-slang/slang's repo-local clarity-review pipeline (the seven .claude/skills/slang-review-* skills from shader-slang/slang#11340, entry point slang-review-clarity-workflow) locally against a PR, branch, or patch. Same checkout, same skills, same Opus model as Reviewer A's correctness pass — but the CLARITY pipeline, not REVIEW.md. Lower bar than correctness: a candidate flags code that is unclear/internally-inconsistent/insufficiently-explained, not a proven bug. Produces clarity-review.md and stops; it NEVER posts (slang-review-post-github is skipped — the wrapping /slang-pr-review workflow owns posting, COMMENT-state only). Local skill; no upstream sync. Used by the /slang-pr-review workflow as the third reviewer alongside Reviewer A (correctness) and Reviewer B (Devin). In an open-weights group (NANOCLAW_MODEL_WEIGHTS=open) the same prompt runs on OpenCode with the group's model instead of the claude CLI."
allowed-tools: Bash(slang-clarity-review-runner:*) Read Write Edit Grep Glob mcp__deepwiki__ask_question mcp__nanoclaw__send_message mcp__nanoclaw__send_file
argument-hint: 'run-clarity --mode pr|branch|patch [--pr N|--branch ref|--patch path] [--repo owner/name] [--since sha] [--max-budget-usd $]'
provides:
    - code.review.clarity
---
# Slang Clarity Review (Reviewer C)

Bridges the `/slang-pr-review` workflow's *what* (also clarity-review this PR) to the *how* (faithful reproduction of shader-slang/slang's clarity-review pipeline). Sibling to `slang-pr-review-runner` (Reviewer A); both wrap the same `slang/` checkout, but A wraps `REVIEW.md` (correctness) and C wraps `slang-review-clarity-workflow` (clarity). Scripts live alongside this file; the workflow owns the protocol.

## Pick a script

| Script | Used in workflow Step | What it does |
|---|---|---|
| `scripts/run-clarity.sh` | Reviewer C (#dispatch) | Top-level entry. Prepares the `slang/` checkout for the input mode, then invokes `claude --print` to apply the checkout's `.claude/skills/slang-review-clarity-workflow` pipeline (clarity → fine-grained → consolidate → scope-filter → resolve-judgment-calls). Captures the canonical candidate file as `clarity-review.md`. Never posts. With `--detach` it validates the flags, starts the run through the sibling skill's `detach.sh`, prints the run directory and returns at once; await it with that skill's `wait-run.sh <run-dir>`. |
| `scripts/run-clarity.test.sh` | (tests) | `bash scripts/run-clarity.test.sh [path/to/slang-pr-review-runner]`: Claude path for closed groups, OpenCode path for open-weights groups, refused `--model`, missing `opencode`; stub CLIs in a throwaway checkout. |

Reviewer C reuses `slang-pr-review-runner`'s installer (claude CLI + `/workspace/agent/slang` checkout), its engine choice (`scripts/review-engine.sh`) and OpenCode runner (`scripts/opencode-review.py`), its dry-run MCP config (`prompt-templates/mcp.dryrun.json`, deepwiki only) and its `scripts/detach.sh` / `scripts/wait-run.sh` pair, so A and C run on the same CLI and are started and awaited the same way. The `/slang-pr-review` workflow runs that installer in preflight; this skill only adds the clarity wrapper on top.

## Modes

All three modes produce `clarity-review.md` (the canonical clarity candidates, verbatim). Whether anything is posted to GitHub is decided by the wrapping `/slang-pr-review` workflow: a mention posts only **Reviewer A's** correctness review, and its GitHub-review mode adds C's items on changed lines in a collapsed section.

- **`--mode pr`** — `gh pr diff <PR> -R <REPO>` is the source. Most common. With `--since <sha>` (an incremental round) the source is the commits after `<sha>`, staged as `tmp/range-diff.patch`; the full PR diff is context only.
- **`--mode branch`** — `git diff <base>..<branch>`.
- **`--mode patch`** — a unified diff applied to a temp branch off `--base` (default `origin/master`) and staged as `tmp/pr-diff.patch`; reviewed, then the temp branch is deleted (`slang/master` untouched).

## Equivalence with upstream — and the deliberate gaps

The inner CLI reads and applies the checkout's clarity skills **live** (`$REPO_ROOT/.claude/skills/slang-review-*`), so what the reviewer *sees and does* tracks shader-slang/slang exactly:

- ✅ Same seven clarity skills, same `slang-review-clarity-workflow` orchestration order
- ✅ Same Opus model and `slang/` checkout as Reviewer A
- ✅ Same `deepwiki` MCP server (reuses A's `mcp.dryrun.json`)

What the wrapper deliberately diverges on:

- ❌ **`gh` not `gh.exe`** — upstream's workflow assumes WSL/Windows-native `gh.exe`; we run Linux. The wrapper prompt instructs the model to use `gh`.
- ❌ **No posting** — upstream's step 11 runs `slang-review-post-github`. The wrapper forbids it (and any GitHub-write tool); it outputs the canonical candidate markdown and stops. Posting is owned by the `/slang-pr-review` workflow + `slang-pr-review-runner`'s `post-review.sh` (event=COMMENT only).
- ❌ **Not fed through REVIEW.md's bug filter** — clarity is intentionally separate from correctness (a clarity candidate need not prove a bug). The wrapper explicitly tells the model not to read `REVIEW.md`.

## Gotchas

- **Checkout must post-date shader-slang/slang#11340 (merged 2026-05-29).** `run-clarity.sh` hard-fails if `.claude/skills/slang-review-clarity-workflow/` is missing rather than silently degrading — re-run `slang-pr-review-runner`'s `install.sh` to refresh the checkout.
- **Long runs are detached; the caller polls.** A clarity pass takes longer than one Bash tool call may last, and a backgrounded job dies with its process group at the tool's timeout. Start it with `--detach` and wait with `slang-pr-review-runner/scripts/wait-run.sh <run-dir> --timeout 1200` in a loop until the exit code is not 124 (125 = the run died without a status; anything else is `run-clarity.sh`'s own code). The run's stdout/stderr is `<run-dir>/run.log`; read `clarity-review.md` only after exit 0.
- **Open-weights groups run on OpenCode.** When `NANOCLAW_MODEL_WEIGHTS=open`, `run-clarity.sh` hands the same prompt and allowlist to `slang-pr-review-runner/scripts/opencode-review.py`, which runs `opencode run` with the group's model (`OPENCODE_MODEL`) and writes the same `stream.jsonl`, `clarity-review.md` and `tool-uses.jsonl`. `--model` may only name the group's model there (with or without the provider prefix), a missing `opencode` is an error (never a fallback to `claude`), and `--max-budget-usd` has no OpenCode equivalent (logged only). The mapping of models, permissions, instruction files and limits is documented in `slang-pr-review-runner`'s SKILL.md under **Open-weights groups**.
- **Subagents run in the foreground.** `run-clarity.sh` exports `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, as Reviewer A's `repro.sh` does, so print mode cannot end the session while a quiet subagent is still working; the byte-floor guard stays as the backstop.
- **Reads only.** The tool allowlist permits `gh pr diff`/`gh pr view`/`gh api repos/*/pulls/*` for reads but no GitHub-write. `tool-uses.jsonl` is emitted so the workflow can assert no write was attempted.
- **Clarity is advisory.** Lower bar than correctness — expect more, softer findings. The `/slang-pr-review` workflow folds C into the combined report sent to the fixer and posts C only in its GitHub-review mode.
- **Upstream drift.** If shader-slang/slang renames or restructures the `slang-review-*` skills, update this skill's wrapper prompt (`scripts/run-clarity.sh`) to track the new names. The skill reads them live from the checkout, so a rename breaks the pipeline at the read step.
- **A/B testing.** Edit the checkout's `.claude/skills/slang-review-*` locally to iterate; revert before the next runtime run. NEVER push from this coworker — surface as a proposal PR to shader-slang/slang.
