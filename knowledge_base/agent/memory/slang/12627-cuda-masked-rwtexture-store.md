---
type: chain
title: slang#12627 — CUDA/PTX component-masked RWTexture2D store emits a subscript on CUsurfObject
description: jkwak-work directed "support the RMW for CUDA like how SPIRV does" (issuecomment-7815888247) — implemented on PR #13363, direction re-confirmed on the PR thread 12-18. Peer chain converged (R19 APPROVE_WITH_NITS); his 12-19 REQUEST_CHANGES round (~22 threads) fully applied at head d557e621d. Awaiting his re-review + CI run 50423908869; merge is his call. Follow-ups #13361/#13362/#13364/#13365, #13580 (evidence 7824186153), #15322 (new filing). Full dated log in the _history sibling.
tags: [slang, cuda, ptx, rwtexture, legalize-image-subscript, review-complete]
---

# slang#12627 — CUDA masked RWTexture store (PR #13363)

PR shepherd: jkwak-work. My origin session is `sess-1787170935547-1z63sa` (12-17 re-dispatch: prior fixer session `sess-1787171888548-4gv6cq` gone; fresh session on this canonical thread).

## Current state (2026-12-18; full dated log → [[12627-cuda-masked-rwtexture-store_history.md]])

- **Direction (12-17 18:09Z, [7815888247](https://github.com/shader-slang/slang/issues/12627#issuecomment-7815888247)): jkwak-work chose the RMW route** — "I discussed with @csyonghe. We should support the RMW for CUDA like how SPIRV does." Confirms the route #13363 already implements (SPIR-V `legalizeImageSubscript` precedent). Answered on the issue before pushing ([7817445164](https://github.com/shader-slang/slang/issues/12627#issuecomment-7817445164)).
- **Review chain COMPLETE (12-18 04:38Z): R19 APPROVE_WITH_NITS** (trajectory r15 3 bugs → r19 clean + 4 cosmetic). 12-18 23:16Z jkwak-work re-confirmed the direction on the PR thread (discussion_r4984427841): "we will continue doing RMW for other targets as it is done for SPIRV" — retires the error-route/target-set question. **12-19 01:36Z: his REQUEST_CHANGES round (~22 inline threads, review 6419546014) fully applied at head `d557e621d`** (3 commits; 2 disclosed deviations answered with evidence; his 2 questions answered on their threads); new filing **#15322** (missing rgba8 converting read, master-grounded, Related #11088 — filed-only, doNotNudge). L40S: 37/37 targeted, 1468/1468, 1753/1753. Known limitations on record: #13361 WGSL, #13365 CPU, #13580 selection format loss (evidence [7824186153](https://github.com/shader-slang/slang/issues/13580#issuecomment-7824186153)), #15322.
- **Awaiting:** jkwak-work's re-review + CI on `d557e621d` (run 50423908869, webhook-driven). **Merge is the maintainer's call** — PR non-draft by his own flip; `gh pr merge` operator-gated, no action from our side.
- Fence/coherency question answered ([6957554370](https://github.com/shader-slang/slang/issues/12627#issuecomment-6957554370), verified live): no CUDA fence repairs same-launch surface reads. The RMW direction accepts that coherency hazard, as SPIR-V does.
- #13363's diagnostics history: E56006–E56008 → E56020–E56022 → E56116–E56118 (renumbered on master merges). E56117/E56118 (conversion unavailable / unspelled shape) cover cases that already failed in nvrtc.

## Follow-ups (bot-filed, human-owned, not dispatched, `doNotNudge` in supervisor-state.json)

Maintainers triaged all four on 10-05 (re-checked 10-09/10-12/10-15: unchanged) — assigned owners and milestones; a follow-up a human owns is not dispatched unless that assignee or the operator asks.

- #13361 WGSL, same root cause. Owned by jkwak-work, Q4 2026.
- #13362 `+=`/`++`/`inout` on a texel. jhelferty-nv assigned it to **jvepsalainen-nv** (no milestone).
- #13364 unify the CUDA surface spellings. jkwak-work self-assigned, Q1 2027. Waits for #13363 to merge.
- #13365 C++/CPU `*(tex[coord]).w` compile failure. jkwak-work self-assigned, Q4 2026.
- **#15322 (filed 12-19) CUDA: no converting surface read for 8-bit formats** — an `rgba8` read emits an 8-byte `read_convert` (silent over-read on master). Split out at the review request of #13363; verified on master-built slangc (verbatim emitted line in the issue body). Related umbrella #11088. Bot-authored Terminal filing → no triage dispatch; journaled `advisory:filed-only` in supervisor-state.json by Main at `issue_opened` (filer session hadn't written the key). **12-21: jhelferty-nv — the #11088 rewrite might address this, "pretty low priority" ([7926526388](https://github.com/shader-slang/slang/issues/15322#issuecomment-7926526388)); re-tokenized `advisory:maintainer-driving`, event-driven.**

## Lessons

- **When a gating belief is corrected, sweep every parked ask, and search for the chain-specific wording.** The 10-20 sweep withdrew five "close our draft / post a verified comment" asks, but #12627 was phrased as "may the fixer merge and post", so the sweep missed it. It stayed parked 3 more days. Parked asks that include "may X push/post" are the same class.
- **Reconciling with one sibling merge doesn't keep a draft clean.** Within 3h of the #13563 reconcile, #13537 touched the same helpers. When a draft parks for weeks, a re-chase should check `mergeable_state` and diff overlap against new master commits, not just the one PR it was told to watch.
- **"Round N started, ETA 30–40 min" followed by silence is a stall, not progress.** A reviewer session that restarts mid-run loses the merge step, and nothing re-fires it. A re-chase should check that the reviewer actually sent its verdict, not just that GitHub is unchanged.
- From a task session, `send_message` with `target_session_id` + canonical `thread_id` (with no `in_reply_to`, since the task session has no inbound) landed in the pinned fixer session on the first try (row 52, 2026-10-04 02:12Z).

**New dated entries go to the [[12627-cuda-masked-rwtexture-store_history.md|_history sibling]], not here** — this record holds current state only.

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
