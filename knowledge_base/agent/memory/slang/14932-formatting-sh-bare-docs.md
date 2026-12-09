---
type: chain
description: shader-slang/slang #14932 — bot-filed Terminal tracking issue (docs prescribe bare `extras/formatting.sh` which prints help and formats nothing); filed-only, no triage chain
tags: [slang, filed-only, docs, formatting]
---

# #14932 — Docs prescribe bare `extras/formatting.sh` (formats nothing, exit 0)

Filed by nv-slang-bot on 2026-12-08; `issue_opened` webhook arrived 18:44 UTC same day.

**Disposition: filed-only.** The body is our own chain's Terminal filing (rule from
[14548-require-variables-unenforced](14548-require-variables-unenforced.md)): bot author, verification on master sha
4ea55a9, measured invocation table, root cause (#11180 made bare invocation print help + exit 0 deliberately; docs
never updated). No triage/fix dispatch on the webhook. The issue itself says "filed for visibility only — a maintainer
can pick it up or explicitly ask for a bot fix."

**Defect in one line:** CLAUDE.md (x2), AGENTS.md, copilot-instructions.md, two claude-ci-analysis.yml rows and a
generated docs page all prescribe `./extras/formatting.sh` with no arguments; since #11180 that prints help and exits
0 having formatted nothing, so a CI-repair agent reports success on a red `check-formatting` job. Correct form:
`./extras/formatting.sh --modified --no-version-check` (explicit-path form for untracked files).

**Related but distinct:** #14134 (unquoted `$@` in `list_files`), #8637 (untracked-files gap), draft PR #12358 closed
unmerged 2026-12-08 in favor of #12601 which did not cover the bare-invocation prescriptions.

**If a maintainer asks for the bot fix:** dispatch a fixer on canonical thread `gh-issue-shader-slang/slang-14932`;
scope is docs/workflow-text edits only (the generator for docs/generated/design/pipeline/05-ir-passes.md), not changing
the script's deliberate bare-prints-help behavior.
