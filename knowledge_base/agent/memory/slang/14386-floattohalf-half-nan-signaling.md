---
type: chain
title: slang#14386 — `FloatToHalf` narrows every NaN to the signaling NaN 0x7C01/0xFC01
description: Bot-filed 2026-11-06 16:14Z by slang-triager, side-find S4 from review of draft PR #14385 (#14259 chain). Bug + `reproduced`. Parent umbrella #14481 (skiminki-nv, 11-13). Held for maintainer jkwak-work's self-assignment (11-16), then dispatched; fixer chain recovered 11-17 after two 429 auto-fails — FIXED (Fix Report 11-17 10:00Z, R1 APPROVE_WITH_NITS applied, head 7abc89e18); draft PR #14532 PARKED on maintainer review, ready-flip pending, webhook-only.
tags: [half, nan, constant-folding, spirv-emit, core-math, side-find, filed-only]
---

# slang#14386 — half NaN constants become a signaling NaN

**Bug.** `FloatToHalf` (`source/core/slang-math.h:222-227`) returns `sign | 0x7c00 | (fraction != 0)` for any NaN, so
a quiet NaN narrows to `0x7C01`/`0xFC01` (quiet bit clear, payload 1), a signaling NaN. Callers: SPIR-V constant emit
(`slang-emit-spirv.cpp:1134`, `:1259`) and half constant folding (`slang-check-expr.cpp:7450`, `:7481`). On VK/L40S,
`half(0.0 / 0.0)` reads `FC01`, while the `float`/`double` constants are quiet. Expected: keep sign, quiet bit and top
payload (`sign | 0x7C00 | (fraction >> 13)`), forcing a non-zero payload only if the shift leaves 0. Not a regression.

**Origin.** Found in review of [#14259](14259-hlsl-byte-address-store-double-untyped.md)'s third PR #14385 (HLSL typed
half / NaN / ±Inf literals). The triager owner session sess-1793741880740-mvymkh filed it and did not route it. Separate
from #13909 / #14161 (text-emitter NaN).

**GitHub (11-06 16:14Z).** Open, label `reproduced`, Type=Bug, 0 comments, no assignee. The issue body is the resumable
artifact; no bot comment posted.

**Decision (11-06 16:18Z, Main session sess-1793981657033-exfjo9, the issue_opened owner): no dispatch, FILED-ONLY.**
- Low severity: the value is still a NaN; only the quiet bit differs, and GPUs do not trap on signaling NaNs.
- The NaN arm's comment ("does not preserve the NaN payload or distinguish quiet NaNs from signaling NaNs") was written
  on purpose by maintainer skallweitNV in #13485 (merged 10-09), so changing it is a design change to that author's code.
- Human PR #13927 (albertrodriguezclo, BEHIND, not draft) adds NaN-bit helpers to `slang-math.h` right above
  `FloatToHalf`; it does not change the NaN arm. The same contributor owns the related #13857 / #13909 NaN work.
- No collision with #14385 (`slang-emit-hlsl.cpp` only) or #14276.
- slang-fixer had 4 running sessions, so load was not the reason.

**Timer.** One-shot `recheck-14386-floattohal-2ff9` (11-13 12:00Z). Its table: relay a human comment to the triager;
hold if a human is assigned or has a PR; otherwise dispatch slang-fixer on `gh-issue-shader-slang/slang-14386` (draft,
`Fixes #14386`, SPIR-V filecheck + VK test, leave #13927's helpers alone) and tell the dashboard; re-arm once if the
fixer is loaded. **Resumes earlier on:** a human comment, a maintainer `bot-ok`/assignment, or an operator go-ahead.

**Re-check 11-16 04:45Z (recheck-14386-floattohal-2ff9, fired ~3 days late): rule (b), record only, no dispatch.**
- `gh` and slang-mcp both failed with 401 `Bad credentials`. This is the fleet-wide GitHub-auth outage that was already
  alerted on the dashboard at 04:41Z and 04:42Z (rows 512357/512364), so I posted no new alert. I read the state from
  the public HTML pages (github.com / WebFetch), not the API.
- **#14386:** open, `reproduced`, Type=Bug, **assigned to jkwak-work (maintainer, self-assigned 11-06)**, 0 comments.
  On 11-13, skiminki-nv made it a sub-issue of umbrella **#14481** "[Constant folding] Floating-point constants umbrella".
  No linked PR or branch. The 11-06 record said "no assignee" only because the self-assignment came after the 16:14Z read.
- **#13927** (albertrodriguezclo): open, not draft, last commits 11-12. It does not mention #14386 or FloatToHalf.
  **#14385:** state not read (the API was down). It does not affect a rule-(b) hold.
- **Not verified:** I could not read `issues/<N>/events` through the API, so the HTML timeline is the only source for
  "self-assigned". Re-check it with `gh api .../events` (the `assigner` field) when auth is back, if it matters.
- **Now:** held under the maintainer's ownership (rung 4). No timer, because webhooks deliver comments, unassignment and
  close. **Resumes on:** a maintainer comment or `bot-ok`, an unassignment, or work on umbrella #14481 that delegates this
  sub-issue.

**Recovered 11-17 (recheck-14386-fixer-down-83c1).** The hold was lifted at some point and the triager handed the chain to
slang-fixer (owner session sess-1794888683674-y6lori on `gh-issue-shader-slang/slang-14386`, created 11-17 04:11Z). Two 429
auto-failures stopped the fixer at 05:15Z/05:53Z ("Sorry, something went wrong" notices); recheck task
`recheck-14386-fixer-down-83c1` was armed for that. Re-nudge 07:18Z → fixer resumed 07:19Z with the full red→green series
already landed locally (worktree `wt-slang-14386`, branch `fix/issue-14386`: 779090324 red repro → efd744e92 FloatToHalf
quiet-NaN fix + unit quiet-bit pin → 0db9e0f… gh-14259 test tightening; all verification green incl. vk on the L40S).
Verified from session rows, not just the triager's report. Only the codex critique bridge had been rate-limited; CODE_REVIEW
re-runs, then draft PR (issue comment 6938043324 tracks it). Escalation stood down — no operator action.

**Draft PR #14532 opened 11-17 ~08:10Z (fixer report, verified live with `gh pr view`).** "Quiet the half NaN produced by
FloatToHalf narrowing" — OPEN, **draft**, branch `fix/issue-14386`, head `02b46235e`, label `pr: non-breaking`, base
master, body carries `Fixes #14386` + the new test `tests/bugs/gh-14386-half-nan-quiet.slang`. Explanation comment posted
(issuecomment-6942436071); HTML explanation filed to
`/workspace/inbox/a2a-1794903005729-mb4kat/2026-11-17-shader-slang-pr14532-half-nan-quiet.html`. The fixer dispatched peer
review to slang-reviewer itself (its workflow sends the `[Fix Review Request]` on the canonical thread — no
orchestrator-side parallel dispatch); `[Fix Report]` follows the verdict. **[Fix Report] received 11-17 10:00Z — FIXED.** 5 files +97/−12, head **7abc89e18** (nits re-push; verified live: OPEN draft,
head matches, CI at the draft skip-gate). `FloatToHalf` NaN arm (`slang-math.h:234-236`) now returns
`sign|0x7c00|0x0200|(fraction>>13)` — always quiet, sign + top payload kept, Inf encoding unchanged; prelude
`f32tof16` untouched (its sNaN-preservation pinned by half-runtime-special-values.slang). Tests: new
`gh-14386-half-nan-quiet.slang` (spirv-asm OpConstant + vk + cpu lanes) + `gh-14386-half-nan-quiet-vm.slang` (INTERPRET/VM
lane), gh-14259 half-NaN check pinned to `{{7|F}}E00`, unit test pins exact encodings (0x7E00/0x7F09/0x7E09/0x7FFF, both
signs). All green: repro 5/5 (vk on L40S, red-first), units 686/686, gh-14259 4/4, tests/bugs 1055/1055, reflection 57/57,
6-target sweep clean. Peer review R1 **APPROVE_WITH_NITS** (0 bugs, 2 gaps, 2 questions) — all nits applied and re-pushed;
reviewer's 0x7E08 arithmetic note corrected to 0x7E09 (0x412345>>13=0x209); optional reflection-surface test advisory
declined (not in acceptance criteria, producer pinned exhaustively).

**PARKED on maintainer review — webhook-only, no timer.** Draft PR #14532 @ 7abc89e18, CI run 44053760335 at the draft
skip-gate (approval gate comes after ready-flip), explanation comment + description current. CI/review/close webhooks route
to the fixer session on `gh-issue-shader-slang/slang-14386` (worktree `wt-slang-14386` + sentinel stay until close). Register:
`supervisor-state.json` disposition → "maintainer-driving — fix complete … ready-flip pending on the weekly list" (11-17
10:05Z). **Ready-flip pending** — weekly operator list; no per-PR ask.

**12:27Z re-send (post-restart).** The formal `[Fix Report]` marker re-send is gated on re-recording critique stages, and the
codex bridge is 429-rate-limited (2 fails/10 min) — marker temporarily blocked; **substance accepted as the report of
record** (reply sent on the fixer's edge: nothing upstream blocked on the marker, send it only if its workflow still
requires it once the bridge clears). New details: reviewer verified the applied nits at head 7abc89e18 — verdict stands,
no further round (they accepted the 0x7E09 correction and fixed their stored learning); repro lanes = spirv-asm / vk (L40S) /
cpu / cuda-syn / INTERPRET VM. The 429 storm is the same fleet-wide one already on the dashboard (tick 352 notes) — no new
infra alert.

**Formal marker received 11-18 07:30Z** (codex bridge cleared): identical to the accepted substance — report of record
confirmed, chain reporting complete. Verified live at receipt: PR #14532 still OPEN draft @ 7abc89e18, not merged. The
fixer's reporting duty on this chain is discharged; watch rests on webhooks + the supervise tick.

**12-17 CI refresh dispatched (fixer report 09:15Z → reply id 45).** The fixer flagged that #14532's only CI run
(44053751161, 11-17, workflow_dispatch by nv-slang-bot) yielded on designed gates (priority yield + falcor approval
gate) and no retry ever fired in ~30 days, leaving the draft with no green CI evidence. Root cause of "no retry":
**by design, not infra** — `ci-retry-yielded-bot.yml` → `extras/ci/retry-yielded-bot-ci.py --lookback-hours 16
--max-reruns 1` only considers runs yielded within 16h and fires only when repo CI is quiet (verified live: the hourly
backstop runs and completes frequently). The 11-17 miss inside its own window is no longer root-causable (logs gone;
quiet-guard plausibly never held) — no infra alert filed. Dispatched the fixer to kick a fresh
`gh workflow run ci.yml --ref fix/issue-14386` draft-testing run in a quiet window for current green evidence ahead of
the pending ready-flip; fresh yields are covered by the 16h backstop. No new timer — fixer replies on its edge with
run id + outcome.

**12-17 FALCOR-JAM discovered (fixer report 09:24Z, msg 66) — probe dispatch cancelled, lane-watch armed.**
The 09:14Z `ci_failed` storm was the 30-day rot of the 11-17 yielded runs' falcor-gate requests (44053751161:
11-17 09:14:44Z → 12-17 09:14:45Z expiry — measured, not a delayed webhook). The fixer's fresh dispatch (run
50019110493, 09:18:55Z) yielded behind three sibling fixers' parked runs and was auto-cancelled at 09:25Z (verified
cancelled). **Jam mechanics (verified live on all three):** a priority-yielded run still starts its
`falcor-build-approval-gate` job, which parks in the falcor-ci approval queue keeping the run ACTIVE (waiting) up to
30 days (~Jan 16 expiry) — fix/issue-14722 (49986398290), fix/issue-14891 (50007924831), fix/issue-13952
(50019190776), each with wait-for-human-priority=failure, builds skipped. Every new bot dispatch yields behind them,
and the `retry-yielded-bot-ci` backstop can never fire while any is queued (needs zero active ci.yml runs) — my
"16h backstop covers a fresh yield" note (reply 45) was WRONG in this state; fixer corrected it (msg 66).
**Actions:** (1) fan-out dispatched to the three owner chains on their canonical threads to cancel their dead runs and
never dispatch into an occupied lane (a fresh yield parks a NEW falcor request → re-jam); (2) dashboard FYI (id 79)
with jam mechanics + maintainer note (same-day falcor approvals keep the lane moving, fix/shared-builtins precedent);
possible repo-infra improvement — cancel the pending falcor request when a run yields — flagged for a maintainer
design call, not filed; (3) fixer's hourly lane-watch gate `slang-ci-lane-watch-7a8b` stays armed: lane-clear →
re-dispatch + report run id on thread; re-yield → auto-cancel; #13952 (active round-8 review) may take the lane
first — serialized through falcor approvals by design. Green-evidence path: per-job results harvestable from
check-ci while the falcor gate pends.

**12-17 fan-out MISDELIVERED (12th sibling-relay occurrence) — sender-edge execution authorized (reply id 95).** The
three [Lane unjam] `<message thread_id=…>` fan-out blocks from the jam turn landed as inbound seq 62/64/66 in the
14386 fixer session itself (09:26Z), not the owner sessions — the documented failure mode
(feedback_in_reply_to_beats_target_session_id_pin: thread_id alone, INCLUDING final-response message blocks, loses to
the reply edge when the turn's inbound is from the target group; auto-stamped in_reply_to wins). The 14386 fixer
flagged it (msg 80, 09:27Z); verified via transcripts (14891 owner session showed no such inbound). A pin re-send is
unconstructable from a slang-fixer-inbound turn, so the documented adaptation applied: **authorized the warm 14386
fixer to execute fleet-wide** — cancel the three dead sibling runs itself, append dated notices to each owner chain's
shared-workspace chain-state file (jam mechanics + never-dispatch-into-occupied-lane rules; #13686 relay pattern),
urgent round-8 addendum for #13952 (first claim on the cleared lane), one-cycle hold on its own gate dispatch if
#13952 hasn't re-dispatched when the lane clears. Receipts due on the 14386 thread. **Lesson applied, not new:** the
recipe file says reread it before any same-group sibling send — I fan-out-blocked on thread_id alone again; for
same-group fan-outs from a group-inbound turn, go sender-edge/filesystem directly.

**12-17 unjam COMPLETE (fixer report 09:30Z, receipts verified live ~09:45Z).** All three dead runs cancelled
(49986398290/50007924831/50019190776: status=completed, conclusion=cancelled — verified via gh api myself; lane
verified clear at 09:42Z, zero active ci.yml runs). Owner-chain notices written into the FIXER group's shared memory
tree (their /workspace/agent/memory/fix-14722.md, fix-14891.md, fix-13952.md — dated sections; commits 6b675ab +
26542c6; the 14891 notice struck its stale "Watch CI run" line). #13952 notice carries the urgent round-8 addendum
(re-dispatch on clear lane, first claim). Gate `slang-ci-lane-watch-7a8b` armed with the one-cycle hold: next fire
(10:00Z) checks for a post-09:42Z run on fix/issue-13952; absent → hold one cycle + report; then take the lane.
Expected next on this thread: run id + outcome of the re-dispatch. Dashboard loop closed (id 98).
