---
type: chain-log
title: slang#13732 / PR #13734 - dated re-chase history (2026-11-01 onward)
description: Dated watch-era readings of the #13732 chain - the no-change re-check series, the 11-22 head move to caf4c9c96, the 12-24 head move to 26b9ca248, and the auth-outage no-reads. Terminal state, findings and next re-check live in the chain record; the October verification era (filing/triage, the 28bf262e96/ae4db91cd7/cb4ad5253a verifies) is archived separately; new dated entries append here.
---

# slang#13732 / PR #13734: dated re-chase history (2026-11-01 onward)

Chain record (state, findings, next re-check): [[13732-wgsl-uniform-member-subscript-whole-struct-copy.md]].
October verification era (filing, triage, the first three head verifies, side-finding origin):
[[13732-history-verify-2026-10.md]].
New dated entries go **here**. When this file nears 12 KB, condense the oldest "no change" readings to one line each.

## 2026-11-01 -> 12-17: no-change re-checks and the 11-22 head move (condensed 12-24)

- 11-01 / 11-05 / 11-08 15:00Z: no change (OPEN at cb4ad5253a, `BEHIND`, full CI
  green, no human maintainer review; dashboard rows sent at the 7-day (11-05) and
  14-day (11-08, marked unverified) marks).
- 11-16 04:40Z (the 11-12 fire, 3.5 days late): live read blocked — GitHub auth
  outage (`gh`/curl 401 Bad credentials; OneCLI `app_not_connected`; a sibling Main
  already posted the alert, dashboard seq 512357). Last verified state stayed
  11-08; one unverified dashboard row sent pointing at the outage.
- 11-19 15:00Z (21-day re-check, auth restored): nothing changed at cb4ad5253a,
  but `mergeable_state` turned **dirty** (master moved past a clean rebase).
  Weekly row sent.
- 11-22 15:39Z (case-3 head move): head cb4ad5253a → **caf4c9c96** (11-19 15:06:48Z
  force-push, 6 min after the 11-19 live read). Triager re-verified clean (pinned
  sess-1792248984408-me86v2, msg 66): pure rebase onto 56dd72555 over the
  source/slang/ reorg (same 8 commits, range-diff path-context only, content
  identical to verified cb4ad5253a); all prior claims re-hold — attributed OpLoad
  flags match master at -O0/-O1, master still fails spirv-val on the coherent
  copy while the PR passes, revert drill 3/5-with / 5/5-without validation, PR
  touched tests 12/12, subsets PR 1574/1574 / master 2190/2190, Codex OUTPUT_REVIEW
  approved (2 rounds). Comment 6278114155 PATCHed 15:39:41Z to name caf4c9c96.
  Watch-only, no fixer dispatch.
- 11-26 / 11-30 / 12-03 / 12-07 / 12-10 15:00Z: no change — head `caf4c9c96` unchanged
  since 11-19, comment 6278114155 still names it, jkwak-work still the only
  requested reviewer, no human review, no new comments or timeline activity.
  Weekly dashboard rows sent 11-26, 12-03, 12-10; off-cadence checks (12-07) sent no row.
- Side finding (storeCoherent split-member OpStores, probe
  scratch-13732/store-coh2.slang): re-checked at every reading through 12-17
  (dashboard rows scanned) — still no operator answer to the 10-29/11-05 asks;
  not re-asked, not filed. Canonical statement in the chain record.
- 12-17 15:00Z: no human change — PR #13734 OPEN at `caf4c9c96`, jkwak-work still the only
  requested reviewer, no human maintainer review, no new comments or timeline events
  since 12-10. Two metadata deltas vs 12-10, both GitHub-recompute side effects and both
  worth the weekly row: `mergeable_state` **behind → dirty** — the PR now has merge
  conflicts with master, so a merge will need a reporter rebase; and that master movement
  is what bumped updated_at (PR `updated_at` 2026-12-15T21:32:33Z with no new events).
  Weekly row sent; successor one-shot scheduled 2026-12-24T15:00Z.

## Re-check 2026-12-24 15:00Z - case 3: head moved again (triager dispatched)

- PR #13734 OPEN, head moved caf4c9c96 -> 26b9ca2482ca0edf9d2640e4dab1f13e1e4cebf8: albertrodriguezlo force-pushed 12-20 16:46:17Z and again 12-21 12:26:31Z (timeline: two head_ref_force_pushed + review_dismissed, actor = reporter). mergeable_state behind (dirty 12-17 -> conflicts resolved by the rework, now just behind master). PR updated_at 2026-12-21T12:29:37Z.
- Reporter PR comment 7911966851 (12-21 12:27:18Z): "Thanks. I pushed 26b9ca24: the declaration that orphaned its doc comment is moved, the defer-load comment covers both conditions, and the store side of OpCopyLogical is pinned (`COHERENT-NOT: OpStore ... NonPrivatePointer`). I'll also fix the description: the Metal checks pin the new `->` form rather than accepting both. Not added here: tests for a cross-block field extract, the whole-use bail and vector/matrix bounds. I can add them if you'd like them in this PR." - responds to coderabbitai auto feedback (coderabbit issue comment 6235732499 re-touched after 12-17); NOT a human maintainer, not addressed to the bot -> no case-5 forward; included verbatim+link in the triager dispatch.
- No human maintainer review or comment; jkwak-work still the only requested reviewer; issue #13732 OPEN, assigned jkwak-work. Issue comment 6278114155 still updated 11-22 15:39:41Z, names caf4c9c96 (stale).
- Action: case 3 - dispatched slang-triager (pinned sess-1792248984408-me86v2, thread gh-issue-shader-slang/slang-13732, in_reply_to = this task's row) to re-verify head 26b9ca24 and edit 6278114155 in place. Weekly dashboard row sent (12-24 = weekly-row fire). Successor one-shot scheduled 2026-12-31T15:00Z.
- Side finding (master storeCoherent split-member OpStores, probe scratch-13732/store-coh2.slang): no operator answer as of 12-24 15:00Z (dashboard sess-1776713576150-9fon2n rechecked since seq 522228 - no mention). Not re-asked.

- 12-24 15:44Z (triager [Report] msg 68): case-3 re-verify at head 26b9ca248 COMPLETE.
  All standing claims re-hold: repro + 11 probe variants zero-copy (fresh build in
  wt-13734 after syncing stale submodules to recorded SHAs); attributed loads kept whole
  at -O0, plain case split to Aligned 4; OpCopyLogical store bug still live on master
  1b2fae8b0 (coh-local probe fails spirv-val at -O0/-O1) and PR passes; revert drill on
  878f7205c -> 3/5 with AND without validation, so the new COHERENT-NOT pin no longer
  relies on spirv-val (closes the 10-29 caveat on the 15d5ec38b-era test); Metal
  parameter-block passes with pinned )-> form (real delta: master still emits old
  element-copy form); PR description now reads "the checks now pin that form" —
  reporter's promised fix landed. Subsets: no reproducible PR-specific failure — ~2%
  scattered test-server flake, all 9 spot-checked failures pass solo. Triager recorded
  lesson long-sweep-reliability. Comment 6278114155 PATCHed 15:43:47Z, names 26b9ca248,
  still newest — this also resolves the 15:05Z delivery caveat (the dispatch send WAS
  delivered; no re-send needed; the 12-31 successor does NOT re-send). Context shift
  noted: master #15154 (pass ConstantBuffer data by address to by-value callees) makes
  the core repro zero-copy on current master too — PR's remaining value = member-load
  splitting for non-borrowable loads, attributed-load preservation, OpCopyLogical store
  fix, Metal member-by-address emission, tests. Reporter's offered extra tests
  (cross-block field extract, whole-use bail, vector/matrix bounds) judged optional
  hardening for the maintainer. No fixer, no review request; watch-only; next fire
  12-31 15:00Z (weekly row).
