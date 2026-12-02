---
type: reference
name: supervise-tick-helper-history
description: "Per-tick history of the /supervise-issues helper scripts (tick 405 onward; ticks ~300–401 archived 2026-11-28). NEW per-tick notes append a `## tick NNN` section at the END of this file — never back into the runbook's step 2. Durable pipeline gotchas go to the tick-pitfalls/ stage files, not here."
metadata:
  node_type: memory
  type: reference
---

# Supervise-tick helper history

Split out of [[orchestrator/supervise-tick-runbook.md]] step 2 on 2026-11-20: the
"latest tick dir" parenthetical had accumulated one nested note per tick and regrew
the runbook past its 16 KB concept cap. The durable rules the narrative produced
(real-tick-number check, pre-state source, disp-overrides reset, harness timeout
rules) live in the runbook; this page keeps the tick-by-tick detail. **New entries
append a `## tick NNN` section at the END of this file**, not the runbook; a
pipeline gotcha discovered in a tick goes to the matching
[[orchestrator/tick-pitfalls/index.md]] stage file instead. Trimmed 2026-11-25
(regrown past 12 KB): gotchas from ticks 385–401 moved to the stage files, and
the pre-340 helper inventory was compressed. Split again 2026-11-28 (regrown
past the 16 KB cap): ticks ~300–401 moved verbatim to
[[orchestrator/supervise-tick-history-archive.md]]; this file keeps tick 405
onward. When it regrows again, move the oldest block to the archive the same
way — the append convention survives the split.

## tick 405 (2026-11-25 20:00 gate tick)

tick405 = tick404 helpers unchanged, paths repointed, since= reset to
2026-11-25T10:00Z, ghfeeds SINCE/awk re-dated to the same. Gate nudge flags
(slang-14212, rhi-986) both verified false positives: 14212 self-resolved
pre-tick (kaizhangNV's 19:59Z merge-conflict ask answered 20:00–20:01Z,
master merged clean); rhi-986 dispositioned `active:human-debate` (jhelferty-nv's
placement question addressed to @skallweitNV, owning session had evaluated
18:13Z) → re-scan must_nudge 1→0, 0 nudges sent. 4 🆕: 14722 (fix chain, PR
#14725), 14726 (bot-filed side-find of #14611, `advisory:follow-up-backlog`
per filing policy), 5892 (recheck answered), rhi-989 (round-2 cycle, fixer
iterating CI on PR #990). 22 escalates / cost_stopped 14589 unchanged. 14693 +
14703 closed+archived. Runbook "latest tick dir" pointer advanced tick401 →
tick405.

## tick 407 (2026-11-26 10:00 gate full-pass tick)

tick407 = tick406 helpers unchanged, paths repointed, since= reset to
2026-11-25T22:00Z (tick406's start), ghfeeds SINCE/awk re-dated to the same,
relaycheck.py T= re-dated (it was still 2026-11-23 — tick406 had missed it).
Clean cached tick (~15 min): 🆕 slang#14730 (human-filed 08:33Z, triaged 08:40Z,
fix chain self-driving with APPROVE_WITH_NITS patch), 4 🔼 (14611 maintainer
re-approval, 5870 fold-and-run, 14474 pinned resume nudge, slangpy-1223 profiler
flake). Gate's 10 nudge flags all cooldown-class; must_nudge 0, 0 nudges sent;
22 escalates unchanged (retro-wave family). Auto-merge sweep: 6 armed PRs, all
human-authored. GC 871 GB free (35.1%), REAP 7. Runbook "latest tick dir"
pointer advanced tick405 → tick407 — **tick406 never advanced it or appended a
history entry** (its session ended without the bookkeeping; harmless — tick407
copied tick406's helpers directly).

## tick 409 (2026-11-27 01:00 full-pass tick)

tick409 = tick408 helpers unchanged, paths repointed, since= reset to
2026-11-26T12:00Z (tick408's start), ghfeeds SINCE/awk re-dated, relaycheck.py T=
re-dated, closed-since search re-dated (tick408 had missed it — it still read
>=2026-11-25T10:00Z). **tick408 never appended a history entry** (session ended
without bookkeeping, same shape as tick406; harmless — helpers copied forward
cleanly). Clean cached tick (~20 min): 3 🆕 (14731 bot-filed GLSL-types follow-up,
14732 human feature ask, 14734 fix chain PR #14735), 4 🔼 (14359 CI re-dispatched,
14730 patch-review held branch, 9203 new draft PR #14733, slangpy-1223 tracker
outbound). must_nudge 0; 1 CI-rebase nudge sent (rhi-989 PR #990 newly BEHIND,
pinned …-vfgn30, landed in). 22 escalates unchanged (retro-wave). PR #14710
MERGED → #14707/#11357 archived; #14634 closed by human PR #14635 → postmortem
learning filed (rule: bot-filed infra issue + small harness fix → file the PR,
don't wait for maintainer tiebreak). Auto-merge sweep: 6 armed, all human. GC
869 GB free (35.0%), REAP 7, coverage fresh. Runbook "latest tick dir" pointer
advanced tick407 → tick409.

## tick 410 (2026-11-27 12:00 gate tick)

tick410 = tick409 helpers unchanged, paths repointed, since= reset to
2026-11-27T01:00Z (tick409's start), ghfeeds SINCE/awk re-dated, relaycheck.py T=
re-dated, disp-overrides reset to {}. Clean cached tick (~20 min): gate nudge flag
(slang-14737) verified false positive — maintainer umbrella dispositioned 10:29Z,
re-tokenized `advisory:maintainer-driving` via disp-overrides; must_nudge 0, 0
nudges sent. 3 🆕 (14737 dispositioned umbrella, 14738 szihs fix chain self-driving,
14739 albertrodriguezclo fresh dispatch — first session appeared MID-TICK at
12:10Z, caught by step-6 re-list + relaycheck, journaled via minimal payload2b
patch; its title had to be added to titles.json by hand). 1 🔼 rhi-989 CI green
(tick-409 merge-master nudge worked). 22 escalates / cost_stopped 14589 unchanged.
Auto-merge sweep: 6 armed, all human. GC 855 GB free (34.5%), REAP 7. Side-find:
PR #14675 run 44832584798 stuck `waiting` since 11-20 on
falcor-build-approval-gate (all other jobs green) — human-owned, board note only.
Deliv MISSING rhi#987/#975 = albertrodriguezclo on his own human PRs — not our
chains. Runbook "latest tick dir" pointer advanced tick409 → tick410.

## tick 411 (2026-11-27 13:00 gate escalate-flag tick)

tick411 = tick410 helpers unchanged, paths repointed, since= reset to
2026-11-27T12:00Z (tick410's start), ghfeeds SINCE/awk re-dated, relaycheck.py T=
re-dated, closed-since search re-dated, disp-overrides reset to {}. Note:
prev-la-blind.json absent in tick410 — rebuilt it from tick410/sessions.json
({id:last_active}) before running blind.py/moved.py. Clean cached tick (~20 min):
gate escalate flag (slang-14730) verified FALSE positive — fixer answered the
11-26 12:10Z nudge at 12:11Z ("parked by design": fix complete + peer-reviewed on
held branch fix/issue-14730, PR held pending maintainer answer to #8937-conflict
question posted on the issue 11-26 09:16Z, comment 7187704180, zero maintainer
replies ~25h later, inside the fixer's 2–3-business-day re-ping window) →
dispositioned advisory:maintainer-decision via disp-overrides; escalate back to
22 (retro-wave, all carry escalatedAt). must_nudge 0, 0 nudges sent. 0 🆕; 4 🔼
(10234 reporter new 8-bit shape verified vs draft #14640, 14730 disposition,
14738 draft PR #14740 + CI run in flight, 14739 fresh triage/root-cause). Auto-merge
sweep: 6 armed PRs, all human (GraphQL 502 blip mid-tick — REST fallback via
tick410's am-slang.txt worked). GC 846 GB free (34.1%), REAP 7, coverage fresh
(16 ok + 2 operator-paused). cost_stopped 14589 unchanged. Runbook "latest tick
dir" pointer advanced tick410 → tick411.

## tick 412 (2026-11-27 14:00 gate nudge tick)

tick412 = tick411 helpers unchanged, paths repointed, since= reset to
2026-11-27T13:00Z (tick411's start), disp-overrides reset to {}. Clean cached
tick (~12 min): gate nudge flag (slang-14739) verified FALSE positive — the
fixer pushed draft PR #14741 and the reviewer Fix Review Request landed at
14:07Z, after the 14:04 pull (tick-350 line-61 shape) → payload5 patched with
the fresh session + our_last_outbound + pr record, re-scan must_nudge 1→0, 0
nudges sent, reconciliation clean. 2 🔼 (14738 CI re-dispatched 46012545769
after the tick-411 run was cancelled; 14739 as above); 0 🆕. 22 retro-wave
escalates + cost_stopped 14589 unchanged. Auto-merge sweep: 1 armed
(slangpy#934, not ours). GC 845 GB free, coverage fresh (16 ok + 2
operator-paused). Runbook "latest tick dir" pointer advanced tick411 → tick412.

## tick 414 (2026-11-27 22:00 gate nudge tick)

tick414 = tick413 helpers unchanged, paths repointed, since= reset to
2026-11-27T16:00Z (tick413's start), ghfeeds SINCE/awk re-dated, relaycheck.py T=
re-dated, disp-overrides reset to {} (tick413's own since=/SINCE=/T= had been left
at tick-412 values — harmless: no killed/budget/rl429/ghfeeds/relaycheck output
was load-bearing this tick). Note: **tick 413 never appended a history entry**
(same shape as ticks 406/408; helpers copied forward cleanly, and its state
saved _meta.tick=413 correctly). Clean cached tick (~15 min): gate nudge flag
(slang-14745) verified FALSE positive — the "human spoke last" comment is the
automated pr-board-sync-assignment notice (github-actions 17:26Z, do-not-reply;
pull.sh bot_logins covers only nv-slang-bot, so coderabbitai/github-actions read
as human) → dispositioned advisory:awaiting-maintainer-merge, re-scan
must_nudge 1→0, 0 nudges sent, reconciliation clean. 1 CI-rebase nudge sent
(rhi-989 PR #990 ✅⤵️ BEHIND again — master moved 17:09Z after the 01:13Z
rebase; tick 413 had seen the same BEHIND cell and skipped the nudge — pinned
…-vfgn30, landed 22:12Z, nudgedAt recorded). 0 🆕; 6 real 🔼 (13200 maintainer
decline-verify upheld by fixer, 13747/13973/13982 ci_failed webhooks all
classified priority-yield/stale-replay no-action, 14739 PR-CI green via
pull_request_target 46034775896 while the 14:07Z workflow_dispatch run waits at
falcor-build-approval-gate, 14745 as above); slangpy-1223's 🔼 excluded from
real-updates (CI-babysitter sweeps churn the reused session, no chain change).
22 retro-wave escalates + cost_stopped 14589 unchanged. Auto-merge sweep: 1
armed (slangpy#934, human, not ours). GC 813 GB free (32.8%), REAP 8 / KEEP 114,
coverage fresh (16 ok + 2 operator-paused), no residue/gaps. Runbook "latest
tick dir" pointer advanced tick412 → tick414.

## tick 415 (2026-11-28 11:00 full-pass tick)

tick415 = tick414 helpers unchanged, paths repointed, since= reset to
2026-11-27T22:00Z (tick414's start), ghfeeds SINCE/awk re-dated, relaycheck.py T=
re-dated, disp-overrides reset to {}. Clean cached tick (~25 min): 0 🆕; 1 real 🔼
(rhi-989 — fixer recovered from its 22:33Z 4th generic failure, resumed 22:35Z,
base refresh #2 merged origin/main at 72b08ff, PR #990 CI green on new run
46075604312, mergeState BLOCKED = maintainer review; slangpy-1223's scan 🔼 was
CI-babysitter churn, excluded via real-updates). must_nudge 0 = 0 sent,
reconciliation clean; gate's 10 nudge flags all cooldown-class. 13579's CI cell
settled ⏸️ priority-yield (same run id); no CI-rebase nudges owed (all other ❌/✅⤵️
cells carryover). 22 retro-wave escalates + cost_stopped 14589 unchanged (14589:
human Stop decision recorded 11-18 — decision=stop at 16:51:51Z, session quiesced;
its moved.py "running/last_active 09:46Z" row is a delivery-attempt artifact, last
real row is 11-18). Auto-merge sweep: 6 armed PRs, all human. slang#10176 (closed):
reporter JDuchniewicz confirmed fixed (FF 161.0) 02:55Z — no chain, no reply owed
(#14415 precedent). GC 819 GB free (33.0%), REAP 8 / KEEP 114, coverage fresh
(16 ok + 2 operator-paused), no gaps/residue. art-override: dropped 10842→rhi#802
(closed). Runbook "latest tick dir" pointer advanced tick414 → tick415.

## tick 416 (2026-11-28 16:00 gate nudge tick)

tick416 = tick415 helpers unchanged, paths repointed, since= reset to
2026-11-28T11:00Z (tick415's start), ghfeeds SINCE/awk re-dated, relaycheck.py T=
re-dated, disp-overrides reset to {}. Clean cached tick (~16 min): gate nudge flag
(slang-14005) verified FALSE positive — the known gate-no-PR shape (gate payload
lacks the botbind draft-PR link; PR #12014 bound ⇒ awaiting_human) → 0 nudges
sent, must_nudge 0, reconciliation clean. 1 CI-rebase nudge sent: slang-rhi#976
PR #977 newly ✅⤵️ BEHIND (rhi main moved 11-27 17:09Z after the 11-18 green run
44410899727; same shape as tick-414's rhi-989 nudge) — pinned …-syo52i (main
sibling session that owns the chain), landed 16:12Z, nudgedAt recorded in state.
0 🆕; 2 real 🔼 (14005 fixer handled ci_failed webhook 14:33Z = priority yield
no-action; 8183 APKiwi repro answered 14:02Z, held decision parked). Step-6
re-list: 0 new sessions; journaled gh-issue-shader-slang/slang-12231 → _archived
(base chain of the Aug-8 -supersede sub-thread, issue closed by nv-slang-bot;
never previously journaled — found via the suffix-base check). 22 retro-wave
escalates + cost_stopped 14589 unchanged (needs_cost_notice false; 15:47Z
last_active on the stopped session is the delivery-attempt artifact, 3rd
recurrence of tick-415's note). Auto-merge: 6 armed, all human (13542 BEHIND, 5
CONFLICTING). GC 810 GB free (32.6%), REAP 8 / KEEP 113, coverage fresh (16 ok +
2 operator-paused), no gaps/residue. Runbook "latest tick dir" pointer advanced
tick415 → tick416.

## tick 418 (2026-11-29 10:00 gate nudge tick)

tick418 = tick417 helpers unchanged (tick417 itself has no history entry — same
shape as 406/408/413, its state saved _meta.tick=417 correctly), paths
repointed, since= reset to 2026-11-29T05:00Z (tick417's start), ghfeeds
SINCE/awk re-dated, relaycheck.py T= re-dated, disp-overrides reset to {}.
Clean cached tick (~30 min): gate nudge flag (slang-14765) verified FALSE
positive — bot-filed 08:54:58Z side-find from the #14762 review chain; the
webhook-bubble Main session had already dispositioned it 08:55:49Z as
filed-only/no-dispatch (body: root-cause analysis + explicit "not yet
reproduced on hardware" + maintainer-direction asks; #14548 precedent) →
disposition advisory recorded, re-scan must_nudge 1→0, 0 nudges sent,
reconciliation clean. 12 🆕 (charlesjhlee-nv morning wave #14753–#14760,
triager acked all, fixers on 14753/14754/14757/14760 with drafts
#14761/#14764/#14763/#14762; bot side-finds #14765–#14768); 4 real 🔼 (13640
repro validated + answered, 14014 cross-link to #14758, 14082 ⏳→⏸️
priority-yield — the only CI cell move this tick, 14278 function-local hang
variant confirmed covered by #14285). 22 retro-wave escalates + cost_stopped
14589 unchanged. Auto-merge sweep: slang GraphQL 502ing transiently → REST
fallback; 1 armed (slangpy#934 jhelferty-nv, human), slang#13542 no longer
armed. GC 759 GB free (30.6%), REAP 8 / KEEP 120, not under pressure.
State saved _meta.tick=418 (guard passed). Runbook "latest tick dir"
pointer advanced tick417 → tick418.

## tick 422 (2026-11-30 17:00 gate nudge tick)

tick422 = tick421 helpers unchanged (419–421 have no history entries — clean
same-shape ticks), paths repointed, since= reset to 2026-11-30T12:00Z (tick
421's start), disp-overrides reset to {}. Clean cached tick (~25 min): gate
nudge flag (slang-14780) verified FALSE positive — our own bot Terminal filing
by the #14778 fix chain (SCCP INT_MIN/-1 div/rem sibling of PR #14779's
oversized-shift fix; memory/slang/14780-*.md has the chain record; #14548
self-echo rule) → dispositioned `advisory:filed-only`, re-scan must_nudge 1→0,
0 chain-nudges sent, reconciliation clean. 1 real 🔼 (14778 — fixer opened PR
#14779 15:14Z after tick-421's nudge; CI run 46441817885 queued); slangpy-1223
🔼 was churn, excluded from real-updates. 2 CI rebase nudges sent (rhi-976 /
rhi-989, ✅→✅⤵️ BEHIND again hours after tick-421 refreshes; both delivered
17:13Z, direction=in verified). 22 escalates + cost_stopped 14589 unchanged.
slang#14771 runner stall persists (run 46323900094 waiting 17.7h, 51 jobs).
Auto-merge: slang#13542 re-armed + BEHIND, slangpy#934 dirty — both human PRs.
GC 741 GB free (29.8%), REAP 9 / KEEP 121; coverage 16 ok / 2 paused, no
gaps. Board delivered in 2 parts (msg2 carried all 32 inline rows — empty
msg3 skipped, headers retitled 1/2, 2/2). State saved _meta.tick=422 (guard
passed). Runbook "latest tick dir" pointer advanced tick418 → tick422 (419–421
never advanced it).

## tick 425 (2026-12-02 02:00 gate nudge tick — redo of the aborted Dec-1 17:00 run)

The Dec-1 17:00Z tick-425 attempt died mid-run (payload+scan+runs done, no ci/board/state/
tracker — state stayed at tick-424, no nudges sent; preserved as tick425-aborted/). This
tick redid it fresh: tick425 = helpers copied from tick425-aborted (already tick425-pathed;
since= 2026-12-01T04:00Z correct, kept), relaycheck.py T= re-dated to 2026-12-01T04:00:00Z
(aborted run had missed it — still 2026-11-29), disp-overrides reset, lo-cache rebuilt from
tick425-aborted/payload3.json + prev-la from its sessions.json → cached pull ~3 min, refetch
0/0. Gate nudge flag (slang-14806) verified FALSE positive — fixer stood down 00:16Z because
the maintainer reporter (skallweitNV) opened his own PR #14807 36 s after filing; bot
stand-down comment on the issue; dispositioned `advisory:maintainer-driving`, re-scan
must_nudge 1→0, 0 chain-nudges sent, reconciliation clean. 4 🆕 (14791, 14794 fix chains
w/ draft PRs #14793/#14795; 14797 member-driven design ask, parked; 14806 as above). 2 real
🔼 (14783 final head 11efca398, quick checks green; 14481 terminal-parked register-only);
slangpy-1223 🔼 was CI-babysitter churn, excluded from real-updates. 1 CI-rebase nudge sent:
rhi-989 PR #990 green-but-BEHIND again (rhi main moved 12-01 22:49Z; 0 waiting rhi runs) —
pinned …-vfgn30, delivered 02:14Z, nudgedAt recorded. **Held the slang 14775/14782 BEHIND
refreshes:** the slang yield-gate deadlock is back (~18 bot workflow_dispatch runs waiting on
falcor-build-approval-gate, oldest Nov-25; 14783/14791/14794 ⏳ cells are gate-bound priority
yields) — a merge-master would just enqueue more zombie dispatches; board carries the
blocker + per-#13126/#13864 fixer-cancel recommendation. Auto-merge: 3 armed slang PRs (all
human, REST fallback after a GraphQL 502) + slangpy#934. GC 732 GB free (29.5%), REAP 9 /
KEEP 126, coverage fresh, no gaps. 22 retro-wave escalates + cost_stopped 14589 unchanged.
Board delivered in 3 parts; state saved _meta.tick=425 (guard passed); tracker appended.
Runbook "latest tick dir" pointer advanced tick422 → tick425 (423/424 never advanced it).
