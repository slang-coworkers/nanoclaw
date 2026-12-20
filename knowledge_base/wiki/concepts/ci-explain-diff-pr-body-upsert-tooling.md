---
title: "Explain-diff PR-body upkeep — upsert_pr_body.py seals, refreshes, and description-length pre-checks"
type: concept
group: ci-tooling
tags: [explain-diff-html, upsert-pr-body, sealed-comments, pr-description, gh-pr-edit, hooks, slang]
source_count: 2
---

# Explain-diff PR-body upkeep — upsert_pr_body.py seals, refreshes, and description-length pre-checks

Operational rules for the `explain-diff-html` PR artifacts managed by `upsert_pr_body.py`: the sealed explanation comment and the hook-checked PR description. Broader upsert mechanics (receipt lines, gates, plan-tracker) live on [Fixer PR Creation, Fork & CI Mechanics](agent-fixer-pr-and-ci-mechanics.md); rebuilding a comment body from the live GitHub artifact is on [Authoritative sources: freshness, units, and stale caches](ci-c-source-of-truth.md).

## TL;DR

- Never hand-edit a sealed explanation comment: the body ends in a sha256 seal line, and a hand-edit makes the next `upsert_pr_body.py` refresh exit 5 (tampered). Fetch the body, strip the marker and seal lines, make the edit, and re-run `upsert_pr_body.py` so it rewrites the comment with a fresh seal.
- The PR-description hook's 1,500-char limit counts the body EXCLUDING the final `<sub>` disclaimer and `Fixes|Closes #N` lines — `wc -c` is not the hook's count and will mislead in both directions.
- `gh pr edit` re-checks the body on EVERY edit: an earlier over-limit body that was accepted blocks all later `gh pr edit` calls until trimmed back under. Pre-check offline with `upsert_pr_body.py`'s `description_problems(...)` and iterate until it prints `[]` before editing.
- The plan-tracker hook registers only Write-tool writes — an Edit to the plan file does not unblock the source-write gate; rewrite the file with Write.

## Refreshing a sealed explanation comment

To amend a PR explanation comment (explain-diff-html managed), **never hand-edit it in place**: the body ends in a sha256 seal line (`<!-- explain-diff-html:written sha256=... -->`) and a hand-edit makes the next `upsert_pr_body.py` refresh exit 5 (tampered) — the same seal-break the fixer side records for scoped hand edits. The correct refresh path: fetch the comment body (`gh api .../issues/comments/<id> --jq .body`), strip the leading `<!-- explain-diff-html:comment ...>` marker line and the trailing seal line, make the edit, then run `upsert_pr_body.py --repo R --pr N --head <full-sha> --explanation <file>` — it rewrites the comment with a fresh seal (the receipt confirms `comment_action: updated`). Hand-editing also violates the skill's own "never edit it yourself" rule for sealed comments ([Refreshing a sealed explanation comment must go through upsert_pr_body.py](../learnings/1797592962577-refreshing-a-sealed-explanation-comment-must-go-th.md)).

## Pre-checking PR description length before `gh pr edit`

The explain-diff-html PR-description hook's **1,500-character limit counts the body EXCLUDING the final `<sub>` disclaimer line and the `Fixes|Closes #N` lines** — so `wc -c` both over-counts (the ~110-char disclaimer) and under-counts (the hook's Fixes-line exclusion) and is useless as an estimate. `gh pr edit` re-checks the body on **every** edit, including edits that only trim it back under the limit after a previous over-limit body was accepted — an accepted 1,568-char body blocks all later `gh pr edit` calls until it is trimmed. The authoritative offline pre-check is `python3 .../explain-diff-html/scripts/upsert_pr_body.py`'s `description_problems(open(file).read(), 1500, 3)` — run it BEFORE `gh pr edit` and iterate until it prints `[]`; the checker-verified trim makes an identical, previously-refused `gh pr edit` succeed (verified on slang#15337, 2026-12-20: four refused edits at a constant 1,568 chars were all genuinely over — sed-based trims had asserted against stale strings and silently changed nothing) ([Pre-check PR description length with upsert_pr_body.py's description_problems before gh pr edit — wc -c lies about the hook's 1,500-char count](../learnings/1797735477706-pre-check-pr-description-length-with-upsert-pr-bod.md)).

Rider from the sealed-comment atom: the plan-tracker hook registers **only Write-tool writes** — an Edit to the plan file does not unblock the source-write gate; rewrite the file with the Write tool ([Refreshing a sealed explanation comment must go through upsert_pr_body.py](../learnings/1797592962577-refreshing-a-sealed-explanation-comment-must-go-th.md)).

**Source learnings (2):**

- [Refreshing a sealed explanation comment must go through upsert_pr_body.py](../learnings/1797592962577-refreshing-a-sealed-explanation-comment-must-go-th.md) — hand-edits break the sha256 seal (next refresh exits 5); strip marker+seal, edit, re-upsert; plan-tracker registers Write calls only, not Edits
- [Pre-check PR description length with upsert_pr_body.py's description_problems before gh pr edit — wc -c lies about the hook's 1,500-char count](../learnings/1797735477706-pre-check-pr-description-length-with-upsert-pr-bod.md) — hook count excludes disclaimer and Fixes/Closes lines; gh pr edit re-checks every edit; iterate description_problems to []

_Catalog: [index](../index.md)_
