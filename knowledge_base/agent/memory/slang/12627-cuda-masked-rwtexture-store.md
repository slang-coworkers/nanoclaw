---
type: chain
title: slang#12627 — CUDA/PTX component-masked RWTexture2D store emits a subscript on CUsurfObject
description: 12-17 jkwak-work directed "support the RMW for CUDA like how SPIRV does" (issuecomment-7815888247) — the RMW route #13363 already implements. Fixer round done same day: head 50bc1d1e0 (master merge 75fecf489 kept master's emitTexelWithComponentReplaced generalized to CUDA's element-typed texel), tests 37/37 + 2432/2432 on L40S, answered jkwak-work on #12627 (7817445164) before pushing. Awaiting slang-reviewer round-15 verdict + CI run 50134122453. Follow-ups #13361/#13362/#13364/#13365. Full dated log in the _history sibling.
tags: [slang, cuda, ptx, rwtexture, legalize-image-subscript, awaiting-maintainer]
---

# slang#12627 — CUDA masked RWTexture store (draft PR #13363)

Assignee and PR shepherd: jkwak-work. Fixer session `sess-1787171888548-4gv6cq` (thread `gh-issue-shader-slang/slang-12627`).
Reviewer session `sess-1790828246458-ehy88h`. My origin session is `sess-1787170935547-1z63sa`.

## Current state (2026-12-17; full dated log → [[12627-cuda-masked-rwtexture-store_history.md]])

- **Direction (12-17 18:09Z, [7815888247](https://github.com/shader-slang/slang/issues/12627#issuecomment-7815888247)): jkwak-work chose the RMW route** — "I discussed with @csyonghe. We should support the RMW for CUDA like how SPIRV does." Confirms the route #13363 already implements (SPIR-V `legalizeImageSubscript` precedent).
- **⚠️ Premise correction (fixer [Fix Report] 12-17 19:27Z):** my relay claimed 0fd75bc41 carried error-route rework needing restore — WRONG. Those commits were master exit-code alignment ("expect exit code 2") and the R14 house-style refactor ("if-based cases"). The head already WAS the 14-round review-converged RMW implementation. Lesson: commit-message snippets alone don't establish a branch's route; verify the diff.
- **Round complete (12-17): head `50bc1d1e0`** (merge 75fecf489 + test alignments 4bbfbf0df/50bc1d1e0). Master merge kept one mechanism: master's `emitTexelWithComponentReplaced` (#14650), generalized so CUDA's texel keeps the image's element type; branch helper deleted. Diagnostics 56116 (master) + 56117/56118 (ours) coexist. Answered jkwak-work on the issue BEFORE pushing ([7817445164](https://github.com/shader-slang/slang/issues/12627#issuecomment-7817445164)); explanation comment + PR description refreshed; CI run 50134122453.
- **Awaiting:** slang-reviewer round-17 verdict on head `9b7d3d278` (R15+R16 REQUEST_CHANGES fully addressed 12-17 night — overflow→E38206, converting-read pair check→E56117, conversion check reuses tree facts; `c450d8e02` cosmetic on top, user-guide now cites #13580; CI runs 50163499239/50176537549/50180295119 green); maintainer may weigh in on the selection-limitation scope. PR stays non-draft (jkwak's own flip); ready/merge remain operator-gated. Worktree `/workspace/agent/wt-slang-12627`, fixer chain memory `fix-12627.md` + rounds.
- Fence/coherency question answered ([6957554370](https://github.com/shader-slang/slang/issues/12627#issuecomment-6957554370), verified live): no CUDA fence repairs same-launch surface reads. The RMW direction accepts that coherency hazard, as SPIR-V does.
- #13363's diagnostics history: E56006–E56008 → E56020–E56022 → E56116–E56118 (renumbered on master merges). E56117/E56118 (conversion unavailable / unspelled shape) cover cases that already failed in nvrtc.

## Follow-ups (bot-filed, human-owned, not dispatched, `doNotNudge` in supervisor-state.json)

Maintainers triaged all four on 10-05 (re-checked 10-09/10-12/10-15: unchanged) — assigned owners and milestones; a follow-up a human owns is not dispatched unless that assignee or the operator asks.

- #13361 WGSL, same root cause. Owned by jkwak-work, Q4 2026.
- #13362 `+=`/`++`/`inout` on a texel. jhelferty-nv assigned it to **jvepsalainen-nv** (no milestone).
- #13364 unify the CUDA surface spellings. jkwak-work self-assigned, Q1 2027. Waits for #13363 to merge.
- #13365 C++/CPU `*(tex[coord]).w` compile failure. jkwak-work self-assigned, Q4 2026.

## Lessons

- **When a gating belief is corrected, sweep every parked ask, and search for the chain-specific wording.** The 10-20 sweep withdrew five "close our draft / post a verified comment" asks, but #12627 was phrased as "may the fixer merge and post", so the sweep missed it. It stayed parked 3 more days. Parked asks that include "may X push/post" are the same class.
- **Reconciling with one sibling merge doesn't keep a draft clean.** Within 3h of the #13563 reconcile, #13537 touched the same helpers. When a draft parks for weeks, a re-chase should check `mergeable_state` and diff overlap against new master commits, not just the one PR it was told to watch.
- **"Round N started, ETA 30–40 min" followed by silence is a stall, not progress.** A reviewer session that restarts mid-run loses the merge step, and nothing re-fires it. A re-chase should check that the reviewer actually sent its verdict, not just that GitHub is unchanged.
- From a task session, `send_message` with `target_session_id` + canonical `thread_id` (with no `in_reply_to`, since the task session has no inbound) landed in the pinned fixer session on the first try (row 52, 2026-10-04 02:12Z).

**New dated entries go to the [[12627-cuda-masked-rwtexture-store_history.md|_history sibling]], not here** — this record holds current state only.

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
