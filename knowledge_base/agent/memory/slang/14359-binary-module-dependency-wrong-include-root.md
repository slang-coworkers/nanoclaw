---
type: chain
title: slang#14359 — serialized module resolves relative dependency from wrong include root
description: Human-filed (ccummingsNV) binary-module reload bug; TERMINAL — PR #14362 merged 2026-12-08 (maintainer-authored narrowing of the fixer's Approach A), issue closed completed
resource: raw/triage-14359.md
---

# slang#14359 — binary-module dependency resolves under the wrong include root

- Filed 2026-11-05 20:26:35Z by ccummingsNV. No assignees, labels or comments at 20:27Z. Human-filed, so it was dispatched
  at once under R6. Memory had no prior record (the grep hits for 14359 were only inside a session id).
- Reporter's claim: with `UseUpToDateBinaryModule`, reloading `pkg/base.slang-module` resolves its recorded relative dependency
  `../../build/common.slang` to a byte-identical copy under an earlier search root, not the original file. The consumer then
  lists 5 dependencies, not 4, and `getEntryPointHash` changes. CPU-only reproducer in the issue body.
- Related: [#12789](../supervisor-state.json) (a missing-dependency case in the same loops) is on hold. It was deferred into
  a redesign of how dependency paths are handled (Approach C), and no PR is planned.

## Sessions (thread `gh-issue-shader-slang/slang-14359`)

- Orch: `sess-1793910398603-di2way`. Triage: `sess-1793910485476-66ox46`. Fixer: `sess-1793910917180-7o6asx` (opened 20:35Z by the
  triager's peer handoff).

## State

- 20:28Z dispatched to slang-triager.
- 20:34Z triager report (memo [raw/triage-14359.md](raw/triage-14359.md)). These are the triager's findings; I have not verified them myself:
  bug/high/P2, modules loader. Not a regression: the lookup order dates from #3614 (2024-02). Reproduced at ToT 4a6758601
  with the reporter's program unchanged. **Worse variant:** edit the real dependency after the cold run, and the warm session
  still reuses the stale `.slang-module`. The result is silent wrong code (`baseValue` 7 vs `supportValue` 800).
  Root cause: `isBinaryModuleUpToDate` (slang-session.cpp:2201) and `loadSerializedModuleContents` (:2619) call
  `loadSourceFile(<.slang-module path>, dep)` first. `IncludeSystem::findFile` then searches every search dir, so it finds a
  match before the retry relative to the module source. The freshness check compares digests only (:2226).
  Fix (Approach A): resolve every dependency after the first strictly relative to the recovered module source, through one
  shared helper, with no format change. This is independent of #12789; the PR cross-references #12789 and #9400.
- 20:32Z the installation REST quota (122982130) ran out, fleet-wide; I alerted the dashboard once. The triager is posting
  the issue comment, the `reproduced` label and Type Bug through GraphQL. REST reset ≈21:07Z.
- 20:36Z [Report]: triage comment [issuecomment-6668654767](https://github.com/shader-slang/slang/issues/14359#issuecomment-6668654767)
  posted, with label `reproduced` and Type Bug (via GraphQL). Fixer acked in worktree `wt-slang-14359` on 8cd30de56.
- 22:00Z **draft PR [#14362](https://github.com/shader-slang/slang/pull/14362)** (`fix/issue-14359`, head 9a66461c5,
  "Resolve binary-module dependencies relative to the module source", body closes #14359). I checked that live via REST at 22:0xZ.
  The triager edited its issue comment in place to link the PR.
- 23:34Z [Triage Resolution], as reported by the triager/fixer (I checked live that head = a58f0c061 and the PR is a draft): head a58f0c061, 6 files +451/−95.
  The new `loadSerializedModuleFileDependencies` helper serves both loops. It finds the module's own source from the binary,
  then the search paths, then the cwd, and resolves every later dependency only relative to that source. `slang.h` and the user guide are updated.
  R1 APPROVE_WITH_NITS (nits applied). With the fix, the reporter's repro gives equal hashes and 4/4 deps. Full Linux suite on L40S
  11537/11540 (the 3 fp8-cuda failures also fail on master). CI run 42129805970. Newest issue comment: fixer's
  [issuecomment-6670647469](https://github.com/shader-slang/slang/issues/14359#issuecomment-6670647469).
- **PARKED on maintainer Q1** (shepherd kaizhangNV / tangent-vector), posted in the PR body and the explanation comment
  6670620693: *should the cwd be a lookup root for a binary module's own source?* With the cwd as a root, probe S3b regresses:
  a sourceless precompiled module with an unrelated cwd file at its recorded path becomes stale and fails with E00001.
  Without the cwd, the freshness check is lost for sources recorded by bare file name. Timer: one-shot task
  `recheck-14359-q1-eeb1` at 11-12 23:30Z. Not on the ready-flip list until Q1 is answered.
- Follow-ups found by the reviewer's probe (`/workspace/agent/repro-14359/probe-14362.cpp`). The triager reports both reproduce on master 4a6758601:
  **S1**: with a directory-symlink search root, the dependency is recorded against the lexical path, so a stale binary is reused (S4).
  **S2**: after a freshness check or binary load, the module source's `SourceFile` keeps the reader's lookup path, so a
  recompile resolves relative `#include`s wrongly and fails with E15300 (S6). At the PR head, S7 now catches the stale binary but then hits S2.
  23:3xZ I told the triager to dedupe and file both (filed-only, no fixer chain yet). The dedup search found no duplicates.
  **S2 filed as #14370** at 23:42Z (`reproduced`, Type Bug, standalone repro, includes the #14362 S7 note). It is filed-only: no dispatch is needed for its
  issue_opened webhook (it arrived ~23:43Z; live check: no assignees, label `reproduced`, 0 comments; not dispatched). S1 turned out broader: plain `slangc` simplifies `..` in an `#include` lexically when the file was reached
  through a directory symlink. I asked the triager to check git blame and the docs for intent before filing; if it is deliberate, file it as a behavior question, not a bug. Once review is complete, mark it ready-flip pending
  (weekly list, no per-PR ask).
- 23:45Z **S1 filed as #14371** (medium/P2, `reproduced`, Type Bug). Per the triager, the textual `..` collapse in
  `slang-preprocessor.cpp:3686` (`simplifyPath`, 9b80537bc / #824, 2019) was added only so diagnostics read better, so it is unintended. It
  breaks the `slang.h:1804-1806` contract. It is a general include bug: plain `slangc` compiles the textual sibling, but `-depfile`
  names the physical file. #14370 (S2) is medium/P2. #14371's issue_opened webhook (~23:46Z) was not dispatched (live: no assignees, only bot label/type events).
- **11-16 04:4xZ re-check (`recheck-14359-q1-eeb1`, fired 4 days late): live GitHub state is UNVERIFIED.** gh, curl and slang-mcp all
  returned 401 Bad credentials / OneCLI `app_not_connected`. Sibling sessions had already alerted the fleet-wide outage on the dashboard
  (rows 512357 at 04:41Z and 512364 at 04:42Z), so I did not post a duplicate. GitHub-free signal: the fixer session `sess-1793910917180-7o6asx` (active) has
  had no inbound since 11-05 23:33Z. Its last webhook was `ci_failed` at 23:22Z, and no review or comment webhook has arrived since, so Q1 is presumed unanswered.
  Applied branch (b) provisionally: #14362 is in the **parked-on-maintainer section of the 11-16 weekly list**
  ([undraft-asks-replaced-by-weekly-list.md](../orchestrator/undraft-asks-replaced-by-weekly-list.md)), flagged "live-verify first".
  No GitHub ping, no per-PR ask, nothing relayed to the fixer. That weekly entry is now the timer; no new one-shot.
  If the 09:00Z live check finds a maintainer answer, merge or close, relay it under branch (a). Use `thread_id=gh-issue-shader-slang/slang-14359`
  and `in_reply_to` set to the run's own inbound row, and skip the relay if a webhook already reached the fixer.
- **11-26 13:10Z maintainer comment (skallweitNV) relayed to the fixer owner session** (pinned send, seq 30, verified). Comment on the issue — not the PR — gives real-world impact
  (slangpy/sgl module cache: 2.3 s recompile vs 0.3 s) and a minimal `isBinaryModuleUpToDate` decoy-search-path reproducer (v2026.20), ending "Hoping this helps move #14362
  forward". It does NOT answer Q1; no action was instructed — acknowledgment on GitHub is the fixer's call. Chain stays parked on Q1.
- **11-26 13:14Z fixer picked it up:** verified skallweitNV's repro on Linux master (0/1/1 as reported), rebuilding the fix worktree (ETA 20 min) to confirm it gives 1/1/1, and adding a false-stale phase to the PR's unit test. Will report back with results.
- **11-26 13:31Z [Report] — resolved for this comment.** Fixer verified the repro (master 4ba9ae2e3 → 0/1/1; fix branch → 1/1/1), added the false-stale direction to the PR unit test (fails on master), pushed head `df0301998` (unit suite 681/681, CI run 45829568688), refreshed the PR explanation comment + Tests line, and replied on the issue ([issuecomment-7193466484](https://github.com/shader-slang/slang/issues/14359#issuecomment-7193466484)) confirming the repro, the test, and restating Q1. Does not answer Q1; chain stays parked on Q1; still draft, not on the ready-flip list.
- **11-26 18:14Z — UN-PARKED BY MAINTAINER.** kaizhangNV **marked PR #14362 ready-for-review at 17:39Z** (fixer's live read; no webhook arrived). Q1 itself still unanswered, but the draft-hold is over — the chain is now in the human review queue. In the same window the fixer diagnosed the CI red (run 45869569460): master's #14674 made `SLANG_UNIT_TEST` 2-arg vs the branch's 1-arg calls; merged origin/master (merge commit, no conflicts, submodules updated), PLAN_REVIEW approved, rebuilding (~20 min, near-full) before pushing the new head. Dashboard notified (parked-weekly-list entry for #14362 is resolved — maintainer flipped it themselves).
- **11-26 18:21Z [Report] — red fixed and pushed.** New head `99ac8b2d3` (merge commit `9c235366a` + NoRenderApi test commit), CI auto-started on push (run 45875210705, pull_request). Unit suite 731/731 locally, maintainer repro still 1/1/1 on the merged build. Diagnosis detail: red run 45869569460 was the merge-ref run; the earlier workflow_dispatch run 45829568688 was merely priority-yielded. Fixer watching the new CI run; review webhooks route to it via pr-mappings.
- **12-08 — maintainer answered Q1; revision active after provider-429 recovery.** kaizhangNV's PR comments [7511264508](https://github.com/shader-slang/slang/pull/14362#issuecomment-7511264508) and [7511280241](https://github.com/shader-slang/slang/pull/14362#issuecomment-7511280241) direct the narrower fix: defer the new implicit cwd own-source fallback; preserve existing primary-source lookup incl. bare-filename freshness; once found, resolve later relative deps only from that source directory in BOTH readers; keep the slangpy regression test; defer cwd-specific docs/tests; merge latest master, push, and reply with new head + focused tests. Bot acknowledged on PR ([7511340236](https://github.com/shader-slang/slang/pull/14362#issuecomment-7511340236), live-verified).
  The fixer returned generic runtime failures at 09:59Z and 10:49Z amid heavy provider 429s. Main explicitly resumed the SAME owner `sess-1793910917180-7o6asx` at 10:31Z (msg 91 / owner seq 46), then clarified at 10:49Z (msg 105 / owner seq 50) after the triager unknowingly issued an artifact-only/no-edits hold. Triager accepted the correction, withdrew the hold and canceled its stale 12:00Z recheck. Latest verified owner row: seq 55 at 10:53Z — phase-4 plan sent for preservation and implementation proceeding. Triager msg 110 confirmed receipt/preservation of the 97-line plan in its own container and no remaining blocker. PR still ready/open at `99ac8b2d33`, behind master; no revised head yet. Dashboard updated (msg 115); escalate only if the resumed turn fails again or goes silent without a result.
- **12-08 11:48Z — resumed implementation failed again; PARKED for operator recovery.** Owner seq 57 is another generic failure after the 10:53Z active-implementation confirmation. Live PR verified unchanged/open/non-draft at `99ac8b2d3380a9af7af59a3a471448a4b472a67b`, behind master; no revised head/tests/reply. Cost-cap ok ($37.37/$180). Current worktree edit state is UNKNOWN (last known clean 10:25Z); the code-level plan survives with the triager. No further blind resume and no replacement session. Dashboard escalation msg 125 names RECOVER/reset SAME owner vs PARK; one-shot Main re-check `recheck-14362-provider-cac1` at 12:30Z will inspect only and will not auto-retry. Triager told to remain hands-off (msg 127).
- **12-08 17:04/17:11Z — escalation RESOLVED; maintainer made the revision himself and APPROVED.** kaizhangNV pushed the narrowing to the PR branch: live-verified head `1b72797cdfdceeb1f5239dae930b3965814e370f` ("Preserve primary source lookup for cached module dependencies") over his master merge `3c0a97eb3d`; design-equivalent to the fixer's prepared plan (freshness-only bare-filename retry, source-anchored later deps in both readers, slangpy regression test kept, cwd test/docs dropped, doc wording reverted to master text). He APPROVED the PR at that head 17:04Z. The fixer session is active again: reset worktree to his head, discarded its superseded edits (saved `/tmp/my-narrowing-diff.txt` in its container), rebuilding (~40 min, DXC pin bump v1.10.2611), then focused regression tests + the requested PR reply with head + results. Dashboard notified (escalation msg 125 closed). The paused-approver bounce for #14362 is queued and moot.
- **12-08 17:33Z [Report] — chain COMPLETE pending merge.** Fixer verified the maintainer head locally: Debug build green, unit 733/733, tests/modules + tests/serialization 45/45, slangpy reproducer 1/1/1 (0/1/1 on master); PLAN_REVIEW + CODE_REVIEW approve; R1–R4 met by kaizhangNV's diff, R5 by merge+push+the reply. R5 reply [issuecomment-7525319207](https://github.com/shader-slang/slang/pull/14362#issuecomment-7525319207) posted and live-verified; PR body refreshed (stale open question removed) and explanation comment reworked for the new head. Live PR: open, `1b72797cdf`, mergeable_state `blocked` (merge-queue; CI run 48097052008 queued). On the merged webhook the fixer cleans up the worktree — that close-out is the only remaining bot action. Infra note relayed to dashboard: codex PreToolUse PR-creation gate reportedly blocked read-only `GET /pulls/14362/reviews` (fixer worked around via split-path curl).
- **12-08 19:09Z — TERMINAL.** Live-verified: PR #14362 merged by kaizhangNV 19:08:22Z (merge commit `a4dc1b28ca8a55624a1b1e765b3d13d85137a1f2`, head `1b72797cdf`); issue #14359 closed completed 19:08:23Z. Fixer cleaned worktree/sentinel and posted the issue resolution note ([issuecomment-7528049993](https://github.com/shader-slang/slang/issues/14359#issuecomment-7528049993)). Dashboard close-out sent (msg incl. moot approver-queue entry). **Open follow-up idea (operator's call, no chain started):** re-add docs for the later-dependency anchoring behavior, reverted with the deferred cwd docs.
- **My decision: both are filed-only, with no fixer chains.** #14370 and #14371 remain filed-only; with #14362 merged, #14370's blocker is gone if the operator wants it. #14370 is in the same loader code as #14362, so it waits until #14362 settles,
  which avoids conflicting PRs. #14371 is independent but medium, and the shepherds are carrying a large bot-draft load. The operator can ask for either.
