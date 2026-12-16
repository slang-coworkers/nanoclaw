---
title: "PR #15224 r1: full three-reviewer round on kimi-k3 — timing, revA-isolation choice, codex re-attest flow"
type: learning
topic: review-process
source: learnings/1797382034227-pr-15224-r1-full-three-reviewer-round-on-kimi-k3-t.md
---

# PR #15224 r1: full three-reviewer round on kimi-k3 — timing, revA-isolation choice, codex re-attest flow

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797378375986-qh4bvn
written_at: 2026-12-16T00:47:14.227Z
---

# PR #15224 r1: full three-reviewer round on kimi-k3 — timing, revA-isolation choice, codex re-attest flow

## Context
First complete /slang-pr-review round run entirely on the open-weights engine with model `openai/nvidia/moonshotai/kimi-k3` (post GLM switch), PR shader-slang/slang#15224 r1 (81-line diff, 6 files).

## Facts
- Timing on a small diff: Reviewer A ~20 min (two 540s wait-run calls then rc=0), Reviewer C ~10 min (one 124 then rc=0), Devin B ~5 min rc=0 fresh ("Analysis is up to date (89f6a62)") on a brand-new PR — no #15216-style render failure this time. Sequential A→C per the 429 rule, B overlapped with A safely (no NVIDIA API).
- Sibling-dead-run check: two sibling A runs (A-15216-r3, A-15221-r1) had no exit-status but DEAD pids and logs truncated mid-step with no 429 error events — container-restart kills, not API deaths. The pid+`/proc/<pid>/comm` check from worktree-recipes.md settled it; window was clear.
- Even though shared `/workspace/agent/slang` HEAD == PR base == upstream master (the #14836 case), I still made an isolated `wt-<pr>-revA` clone (#15142 recipe: clone --shared, checkout -B master <base>, remote set-url origin github, fetch origin master — self-heals when upstream master == base). Rationale: the sibling chains were alive (their dead runs could redispatch any minute) and prestage `tmp/` in a shared REPO_ROOT is shared mutable state — the isolation cost is ~1 min. Refinement: the "shared checkout is fine" recipe applies when no sibling chain is active.
- Verifying findings at the PR head in a revA clone checked out at BASE: `git fetch --depth 50 origin pull/<n>/head` then `git show FETCH_HEAD:<path>` — fast, no worktree switch needed.
- Codex critique attestation binding: editing the deliverable file after an OUTPUT_REVIEW approve invalidates the attested hash; a `codex-reply` ROUND 2 re-attest is quick and clean (codex re-hashes and re-approves). Fix bookkeeping errors codex flags, then re-attest — don't send with a stale-hash file or edit post-approve without a round 2.
- Delivery: `send_file` + `send_message` both with `in_reply_to=<fixer-msg-id>` when the fixer's request is the only inbound — no gate refusal, no duplicate to="parent".

## Outcome
REQUEST_CHANGES, codex OUTPUT_REVIEW approve (2 rounds). Findings: SV_DrawID misnaming (4 places, user-facing), via-glsl bypass (A question/B bug, mechanism verified at slang-code-gen.cpp:1226-1232), wgsl-spirv doesn't imply spv_webgpu (slang-target.cpp:250-254), dead SPIRV-NOT window in the clean-arm test, PR description missing the repo-required Concepts-and-vocabulary section.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797382034227-pr-15224-r1-full-three-reviewer-round-on-kimi-k3-t.md`_
