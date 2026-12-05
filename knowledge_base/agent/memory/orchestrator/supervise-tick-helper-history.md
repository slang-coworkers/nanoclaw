---
type: reference
name: supervise-tick-helper-history
description: "Per-tick history of the /supervise-issues helper scripts — recent ticks in full, older ticks compressed to one line each. NEW per-tick notes append a `## tick NNN` section at the END of this file — never back into the runbook's step 2. Durable pipeline gotchas go to the tick-pitfalls/ stage files, not here."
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
[[orchestrator/tick-pitfalls/index.md]] stage file, and a new false-positive shape
goes to [[orchestrator/supervise-tick-false-positives.md]], instead of here.
Split 11-20 / trimmed 11-25 / split 11-28 (ticks ~300–401 →
[[orchestrator/supervise-tick-history-archive.md]]); **compressed 2026-12-02**
(ticks 405–416 one line each) and **again 2026-12-03** (ticks 418–431 one line
each) after the file regrew past the 16 KB cap. The old "move the oldest block verbatim to the archive" convention is
**retired** — it relocated bloat instead of removing it (the ~8 KB archive cannot
absorb a block without crossing the same cap). When this file regrows again,
compress the oldest full tick sections to one-liners the same way; a detail only
survives compression if it is in no runbook / false-positives / pitfalls page —
per-chain dispositions already live in the chain records.

Stable facts, kept here so the compressed entries below can drop them:

- **Dead ticks are harmless** (ticks 406/408/413/417/419–421/423/424): a tick whose
  session ended without bookkeeping — no history entry, runbook pointer not
  advanced — still saved `_meta.tick` correctly, and the next tick copies its
  helpers forward directly. Never "repair" the gap; the next entry notes it.
- **cost_stopped 14589 is closed** (human Stop decision recorded 11-18, session
  quiesced; last real row 11-18). moved.py's recurring "running/last_active" rows
  on it (ticks 415/416) are delivery-attempt artifacts, not activity;
  `needs_cost_notice` stays false.
- **A tick that sends a nudge MUST stamp nudgedAt on the chain's state entry
  (or record a disposition) the same tick** — an unstamped nudge re-trips the
  gate every hour (tick-430 sent the 14782 nudge, tick-431 re-flagged it;
  discovered 12-03).

## tick 405 (11-25 20:00 gate)

tick404 helpers, since=2026-11-25T10:00Z. Gate flags (14212, rhi-986) both false
positives; 4 🆕 incl. 14726 bot-filed (advisory:follow-up-backlog); 14693+14703
closed+archived. Pointer → tick405.

## tick 407 (11-26 10:00 full-pass)

🆕 14730 (self-driving, APPROVE_WITH_NITS patch); 10 gate flags all cooldown-class;
relaycheck.py T= re-dated (tick406 had missed it). Pointer → tick407.

## tick 409 (11-27 01:00 full-pass)

closed-since search re-dated (tick408 missed it); 1 CI-rebase nudge (rhi-989 BEHIND)
— landed. #14710 MERGED → #14707/#11357 archived. Postmortem learning: bot-filed
infra issue + small harness fix → file the PR, don't wait for maintainer tiebreak.

## tick 410 (11-27 12:00 gate)

🆕 14739's first session appeared MID-TICK — caught by step-6 re-list + relaycheck;
journaled via minimal payload2b patch; title hand-added to titles.json. Gate flag
(14737) false positive (maintainer umbrella, dispositioned advisory:maintainer-driving).

## tick 411 (11-27 13:00 gate)

Escalate flag (14730) false: fixer "parked by design" (fix complete + peer-reviewed,
held pending maintainer answer on the #8937-conflict question). prev-la-blind.json
absent in tick410 → rebuilt from its sessions.json before blind.py/moved.py (the
pull-cache.md build rule).

## tick 412 (11-27 14:00 gate)

Nudge flag (14739) false: Fix Review Request landed 14:07Z, after the 14:04 pull
(tick-350 line-61 shape) → payload5 patched with fresh session + our_last_outbound
+ pr record (the false-positives tick-350 row).

## tick 414 (11-27 22:00 gate)

Nudge flag (14745) false: the "human" comment was the automated
pr-board-sync-assignment notice — pull.sh's bot_logins covers only nv-slang-bot
(shape now in [[orchestrator/supervise-tick-false-positives.md]]). 1 CI-rebase
nudge (rhi-989 BEHIND again) — landed. 6 real 🔼 incl. 3 stale-replay ci_failed
webhooks classified no-action.

## tick 415 (11-28 11:00 full-pass)

1 real 🔼 (rhi-989: fixer recovered from 4th generic failure, base refresh #2, CI
green, mergeState BLOCKED on maintainer review). 13579 CI settled priority-yield.
14589 moved.py row = delivery artifact (1st note). art-override dropped 10842→rhi#802.

## tick 416 (11-28 16:00 gate)

Nudge flag (14005) false: known gate-no-PR shape (#12014 bound ⇒ awaiting_human).
1 CI-rebase nudge (rhi-976 BEHIND, pinned the main sibling session …-syo52i that
owns the chain). Suffix-base check journaled a never-journaled Aug-8 archived chain
(12231). 14589 artifact 2nd recurrence.

## tick 418 (11-29 10:00 gate)

tick417 helpers (417 = clean dead-tick). Nudge flag (14765) false — our own bot
Terminal filing (#14548 self-echo) → advisory:filed-only. 12 🆕 (charlesjhlee-nv
morning wave #14753–#14760, acked + fixers on 4 with drafts; side-finds
#14765–#14768); 4 real 🔼; slang GraphQL 502 → REST fallback for auto-merge.
Pointer → tick418.

## tick 422 (11-30 17:00 gate)

419–421 clean dead-ticks. Nudge flag (14780) false — our own bot Terminal filing
(#14778 chain; #14548) → advisory:filed-only. 1 real 🔼 (14778 → draft PR
#14779); 2 CI-rebase nudges sent+verified (rhi-976, rhi-989 BEHIND again);
slang#14771 runner stall (17.7h) noted. Pointer → tick422 (419–421 never advanced
it).

## tick 425 (12-02 02:00 gate, redo of the aborted Dec-1 17:00 attempt)

Aborted attempt preserved as tick425-aborted/ (payload+scan done, no
state/nudges); redo fresh off its caches. Nudge flag (14806) false — maintainer
reporter opened his own PR #14807, fixer stood down → advisory:maintainer-driving.
4 🆕 (14791/14794 fix chains w/ drafts #14793/#14795; 14797 member design ask,
parked); 1 CI-rebase nudge (rhi-989 #5). **Held the slang 14775/14782 BEHIND
refreshes: slang yield-gate deadlock** (~18 bot workflow_dispatch runs waiting
on falcor-build-approval-gate, oldest Nov-25; 14783/14791/14794 ⏳ gate-bound
priority yields — a merge-master would enqueue more zombies). Pointer → tick425
(423/424 never advanced it).

## tick 427 (12-02 15:00 gate)

Nudge flag (14814) false — bot Terminal filing (#14732 chain side-find;
#14548) → advisory:filed-only. 3 real 🔼 (14732 design asks answered → draft
PR #14813). Yield-gate deadlock persists (177 waiting runs, oldest bot dispatch
75h) → slang BEHIND refreshes held again; rhi-989 refresh #5 green, BLOCKED on
maintainer review. Pointer → tick427 (426 never advanced it).

## tick 428 (12-02 19:00 gate)

Nudge flag (14641) REAL — @jkwak-work commented on draft PR #14643's issue
(!mat should work; && short-circuit warning) → chain-nudge sent to slang-fixer
19:09:49Z, verified. **Yield-gate deadlock CLEARED** (queued 177→17) → released
the tick-425 hold: CI-rebase nudge for 14775 (#14776 green-but-BEHIND) 19:20:27Z;
14782 fixer self-re-dispatched. 2 🆕 found mid-tick after the pull (14816
human-filed, sibling chain draft #14818; 14817 own bot Terminal filing →
filed-only per #14548; both hand-added to payload5). 8 real 🔼 (incl. 5892
maintainer green-light). Relaycheck: 7 landed, 1 NOT-FOUND (14744 — active
sibling Main answering on-GitHub). Pointer → tick428.

## tick 431 (12-03 02:00 gate)

Gate's nudge chain **14782 was a tick-430 repeat**: tick 430 sent the nudge
(fixer replied "no action owed") but never stamped nudgedAt, so the cooldown
never armed and scan re-flagged at 431 → dispositioned instead of re-nudging
(advisory:maintainer-driving — swoods-nv APPROVED draft #14784 22:33Z;
ready-flip on the 12-07 weekly list). Lesson moved to stable facts above. 2 🔼
verified real (14782 disposition; 14821 fixer ack). Pointer → tick431 (helpers
unchanged through 429/430; 430 was the actual base).

## tick 432 (2026-12-03 13:00 gate nudge tick)

tick432 = tick431 helpers unchanged, paths repointed, since= reset to
2026-12-03T02:00Z (tick 431's start), disp-overrides reset {}, prev-la
rebuilt from tick431/sessions2.json (11,083), lo-cache rebuilt from
tick431/payload3.json (all 2,631 chains incl. 1,289 null-ts — keyed by
the chain dict key, NOT a `threadId` field, the chain dicts carry no
threadId field and keying on it collapses to one None entry). Warm-cache
pull ~5 min, refetch fixed 1 (14834), refetch_none 0. Clean gate tick:
the gate's nudge chain **slang-14834 was a true positive** — new
skiminki-nv batch chain, fixer accepted 11:37Z ("build ETA 20 min") then
silent ~1.6h past it. Nudge sent 13:12:46Z pinned to fixer aeeplu on the
canonical key (copied from sessions list), landed seq 10 direction=in,
nudgedAt stamped same tick, reconciliation clean (1 sent == 1 owed).
3 🆕 (14832 draft #14835, 14833 draft #14836, 14834 as above). 7 🔼 all
verified real: 14212 PR #14220 human-ready-flip 04:36Z; 14376 triage
verdict no-dispatch (our own filing); 14055/14059/14200/14231/14232 our
CI-failure webhook reports (priority-yield classifications, no code
action). 2 fresh ✅⤵️ BEHIND rows HELD (14212 ready+green pre-review;
rhi-989 rebased 12-02 per our nudge, rhi main moved again 13:09Z) — no
yield-gate jam (queue 14, human PR CI + 2 May zombies). Auto-merge: 2
armed (14826/14825) both MERGEABLE, nothing dirty. Escalates 22 +
cost_stopped 14589 (no re-post) + cold 8 unchanged. GC 828 GB free
(33.4%), REAP 9 / KEEP 98, coverage fresh, no gaps. Board delivered in 3
parts (ids 87135/87137/87139); state saved _meta.tick=432 (guard passed);
tracker appended (guard passed). Runbook "latest tick dir" pointer
advanced tick431 → tick432.

## tick 436 (12-03 22:00 gate nudge tick)

tick436 = tick435 helpers unchanged, paths repointed, since= reset to
2026-12-03T19:01 (tick 435 start, per its pre-state mtime), disp-overrides
reset {}, prev-la from tick435/sessions2.json (11,116), lo-cache from
tick435/payload3.json (all 2,636 chains). Warm pull ~5 min; refetch 0.
Clean gate tick: the gate's 3 nudge chains (14843/14844/14845) were ALL
TRUE-positive flags of our own nv-slang-bot filing batch (20:20–21Z, the
#14671 staged split per #14883→#14683 direction) but FALSE-positive
*nudges* — dispositioned advisory:filed-only after GitHub verification,
re-scan → must_nudge 0, reconciliation clean. 4 🆕 incl. 14848 (Defender
FP, triaged+parked, recheck armed); 3 🔼 verified real (14671/14840/
rhi-1010). Paste-typo lesson recurrence (tick 362 family): the msg2 paste
typed "#14883" for "#14683" in one cell despite the on-disk file being
correct — caught by grepping the file vs the sent text, corrected inline
in part 3. Auto-merge: #14825 BEHIND held (CI ⏳, only review DISMISSED);
14826 + slangpy#934 human-owned. Escalates 22 + cost 14589 + cold 8
unchanged. GC 817 GB (32.9%), REAP 8 / KEEP 83. Board 3 parts (88567/
88569/88571); state _meta.tick=436; tracker appended (both guards OK).
Runbook "latest tick dir" pointer advanced tick435 → tick436.


## tick 437 (12-04 05:00 gate nudge tick)

tick437 = tick436 helpers unchanged, paths repointed, since= reset to
2026-12-03T22:02 (tick 436 pre-state mtime), disp-overrides reset {},
nudged/real-updates reset [], notes carried (sibling Main sessions had
already edited notes.json post-tick-436 with 12-04 01:4x–03:4x events —
restored their richer 14256/14263/14277/14278 entries after an over-
shallow overwrite; re-read copied notes BEFORE rewriting them), prev-la
from tick436/sessions2.json (11,125), lo-cache from tick436/payload3.json
(all 2,641 chains). Warm pull ~5 min; refetch 0; 11,131 sessions.
Gate nudge #14653: TRUE flag, FALSE-positive *timing* — fixer mid-turn
(re-check fired 03:18Z, handoff acked, codex PLAN_REVIEW approved, commits
84d2d934/c9a0234b/5b65ca12 pushed by 03:53Z, slang-test live at 05:09Z;
scan blind spot: pushed commits invisible while no PR). Nudge SENT anyway
per the enforced 1-per-flagged-row invariant (harmless to a running
container; delivery verified seq-6 05:14Z) and NO disposition persisted
(false-positives page: advisory tokens never expire). Reconciliation clean
(1 sent == 1 owed). 6 🔼 all verified real (14653/14256/14263/14277/14278/
14840). 0 🆕. GC step gotcha: `find` exit 1 (a Permission-denied dir)
broke the `&&` chain so wt-dirs.txt was never written — run the find with
`2>/dev/null` and WITHOUT `&&` chaining to the while-loop (gc_resolve then
fails FileNotFoundError). #14825 auto-merge: CI now green+settled but 0
approvals → held merge-master nudge (blocked on human, not staleness).
#13370 newly BEHIND = human PR (codex/resolve-link-time-payload),
read-only-role chain — not ours. Escalates 22 + cost 14589 + cold 8
unchanged. GC 909 GB (36.6%). Board 3 parts (89063/89065/89067); state
_meta.tick=437; tracker appended (both guards OK). Runbook "latest tick
dir" pointer advanced tick436 → tick437.

## tick 441 (12-04 22:00 gate nudge tick)

tick441 = tick440 helpers unchanged, paths repointed, since= reset to
2026-12-04T18:00 (tick 440 start per its file mtimes), disp-overrides
reset {}, nudged/real-updates reset [], notes carried + demoted, prev-la
from tick440/sessions2.json (11,153), lo-cache from tick440/payload3.json
(all 2,642 chains). Warm pull ~3 min; refetch 0; 11,160 sessions.
Gate nudge #14864: TRUE flag, FALSE-positive *timing* — fixer mid-turn
(commit 5129c16 pushed to fix/issue-14864 22:05:31Z, after the pull
snapshot; pr-body written 21:46). Nudge SENT anyway per the enforced
1-per-flagged-row invariant (tick-437 precedent; delivery verified seq-10
22:15Z), NO disposition persisted. 1 CI-rebase nudge: slangpy-1260 —
PR #1261 APPROVED but flipped BEHIND (slangpy main moved after 12-03);
nudged slangpy-fixer 22:24Z so the maintainer merge unblocks (serves the
standing escalation). Reconciliation clean (2 sent == 1 owed + 1 CI-lane).
4 🔼 real (14295/14297/14749/14786); slangpy-1223 updated row folded as
CI-babysitter parent-edge sweep (per false-positives table). #13994 PR
#14856 MERGED 21:08Z (archived by sibling Main at 21:11Z before this
tick); #14825 auto-merge MERGED 11:25Z → #14822 archived. Fresh BEHIND
rows 14821/rhi-989 HELD (awaiting human review; tick-432 precedent).
Escalates 23 unchanged (none new) + cost 14589 unchanged + cold 8
unchanged. GC 894 GB (36.1%), REAP 13 / KEEP 96. Board 3 parts (90763/
90765/90767); state _meta.tick=441; tracker appended (both guards OK).
Runbook "latest tick dir" pointer advanced tick440 → tick441. Note:
helper-history has NO tick-438..440 entries (sibling sessions ran them);
entries resumed here.
