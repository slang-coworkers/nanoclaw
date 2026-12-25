---
type: project
title: "slang#15380 — bwd_diff wrong gradient when a while loop exits early via return/break"
description: "Human-filed autodiff CFG-normalization bug; triaged 12-24 (P2, verified on master); parked awaiting maintainer fix request, webhook resume."
tags: [slang, autodiff, chain-record]
---

# slang#15380 — bwd_diff wrong gradient on early-exit while loops

- **Human-filed 12-24** (g-whiz, high-quality report with IR dumps). Issue: under reverse-mode autodiff, a `while` loop left early by `return`/`break` yields the gradient of the *normal* exit when a value used after the loop differs between exits. `fwd_diff` and the primal are correct; no diagnostic. `for`/`do-while` forms are correct (their breaks route through multi-level-break exits that bypass after-loop code).
- **Triaged same day by slang-triager:** bug / high / P2 / autodiff (IR), not a regression (v2026.23.1 + v2026.24.2 both wrong), related-not-dup of #4188. Reproduced on master 1b2fae8b0 via local rebuild + `-dump-ir`. Labels: `reproduced`, Issue Type Bug.
- **Root cause (triager-verified):** autodiff `normalizeCFG` folds `_runFlag` into the while condition (`source/slang/ir-passes/slang-ir-autodiff-cfg-norm.cpp:595-622`) but never guards the condition-false exit edge, so break flow (routed back to the condition at L108-133) exits through the normal-exit path and its `store(%r, 0)`, clobbering the early-exit value. Fixer must still dump the return-form end-to-end routing (hypothesis).
- **Recommended fix (triager):** approach A — guard the condition-false edge with the flag in `normalizeBreakableRegion`, reusing the pass's own `addBreakBypassBranch` (L193-230) bypass semantics; ~40-80 lines, single PR. Alt B = #4188's guard-around-condition (fixes both issues, riskier). Alt C = route while through for-loop machinery (rejected: blast radius).
- **Note:** `tests/autodiff/reverse-while-loop-2.slang` passes only because both exits carry the same value — a fixer should add early-exit test cases.
- **Raw triage memo (codebase digest, verified evidence, approaches A/B/C, acceptance criteria): [triage-15380.md](triage-memos/triage-15380.md).** Repro files + IR dumps live in the triager's workspace at `/workspace/agent/scratch/15380/` (its own container, not Main's) — on a fix request, the `[Triage handoff]` goes to the triager, which passes them to slang-fixer.
- **State: PARKED awaiting maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`).** Triage comment with the bot-fix invitation is posted on the issue (resumable artifact). Webhook resume — no scheduled re-checks. On fix request → `[Triage handoff]` to slang-fixer on canonical thread `gh-issue-shader-slang/slang-15380`.

# Citations

- https://github.com/shader-slang/slang/issues/15380
- Related: https://github.com/shader-slang/slang/issues/4188
