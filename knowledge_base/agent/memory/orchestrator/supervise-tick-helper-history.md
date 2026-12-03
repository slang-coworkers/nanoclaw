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
after it regrew past the 16 KB cap a third time: ticks 405–416 are one line each
below. The old "move the oldest block verbatim to the archive" convention is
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
variant confirmed covered by #14285). 22 retro-wave escalates + cost_stopped 14589
unchanged. Auto-merge sweep: slang GraphQL 502ing transiently → REST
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

## tick 427 (2026-12-02 15:00 gate nudge tick)

tick427 = tick426 helpers unchanged (tick426 has no history entry — clean same-shape
tick; its state saved _meta.tick=426 correctly), paths repointed, since= reset to
2026-12-02T05:00Z (tick 426's start; tick426 itself had left since= at 12-02T02:00 —
a missed reset, harmless), relaycheck.py T= re-dated to 2026-12-02T05:00:00Z (also
stale in tick426, still 12-01T04:00), disp-overrides reset. Clean cached tick
(~25 min): gate nudge flag (slang-14814) verified FALSE positive — bot Terminal
filing by the #14732 fix chain (side-find: direct ConstantBuffer<ParameterBlock<T>>
space-0 layout; repro+root-cause, master 58de4a3cc2; #14548 self-echo) →
dispositioned `advisory:filed-only`, re-scan must_nudge 1→0, 0 nudges sent,
reconciliation clean. 3 real 🔼 (14732 author answered all 4 design asks → triage
resolution + bot draft PR #14813; 14587 re-check r1 read-only, still parked;
13571 month-old ci_failed = priority-yield, fixer handled); slangpy-1223 🔼 churn
excluded. Yield-gate deadlock persists: 177 waiting slang runs, oldest bot
workflow_dispatch 75h (#14771) → slang BEHIND refreshes held again (tick-425
disposition); rhi queue clean, rhi-989 refresh #5 landed (green, BLOCKED on
maintainer review). Auto-merge: 3 armed human PRs (slang#14805/#14711 behind,
slangpy#934 dirty). GC 869 GB free (35.0%), REAP 8 / KEEP 115, no pressure. 22
retro-wave escalates + cost_stopped 14589 unchanged. Board delivered in 3 parts
(ids 84715/84717/84719); state saved _meta.tick=427 (guard passed, 0 dropped
keys); tracker appended. Runbook "latest tick dir" pointer advanced tick425 →
tick427 (426 never advanced it).

## tick 428 (2026-12-02 19:00 gate nudge tick)

tick428 = tick427 helpers unchanged, paths repointed, since= reset to
2026-12-02T15:00Z (tick 427's start), relaycheck.py T= re-dated to
2026-12-02T15:00:00Z, disp-overrides reset, prev-la-blind rebuilt from
tick427/sessions2.json. Clean cached tick (~30 min): gate nudge flag
(slang-14641) verified REAL — @jkwak-work commented 18:23Z on draft PR
#14643's issue (!mat should work; && needs short-circuit warning), our last
outbound Nov-19 → chain-nudge sent to slang-fixer 19:09:49Z (maintainer words
quoted verbatim; direction=in verified), re-scan must_nudge 1→0,
reconciliation clean. **Yield-gate deadlock CLEARED** (queued 177→17, oldest
real ~25h, no stuck bot dispatches) → released the tick-425 hold: 1 CI rebase
nudge sent for 14775 (PR #14776 green-but-BEHIND) 19:20:27Z, delivered;
14782's fixer self-re-dispatched (⏳); 14771 run 46323900094 still `waiting`
3d (chronic, operator has it). 2 🆕 discovered mid-tick after the pull
(14816 human-filed, already triaged+draft PR #14818 by sibling chain;
14817 our own bot Terminal filing — filed-only per #14548, disposition in
state; both hand-added to payload5 + titles re-fetched before final scan).
8 real 🔼 (14641 nudge, 14687/14738/14782 fixer activity, 14742/14744/14752
maintainer inbound, 5892 maintainer green-light). Relaycheck: 7 landed, 1
NOT-FOUND (14744) — owned by active sibling Main answering on-GitHub, live.
Auto-merge: 4 armed human PRs (slang#14805/#14711/#13542 behind, slangpy#934
dirty); slang GraphQL 502s again → REST pulls auto_merge fallback. 22
retro-wave escalates + cost_stopped 14589 unchanged. GC 901 GB free (36.4%),
REAP 8 / KEEP 116, coverage 16 ok / 2 paused (known), no gaps. Board
delivered in 3 parts (ids 85171/85173/85175); state saved _meta.tick=428
(guard passed); tracker appended. Runbook "latest tick dir" pointer advanced
tick427 → tick428.

## tick 431 (2026-12-03 02:00 gate nudge tick)

tick431 = tick430 helpers unchanged, paths repointed, since= reset to
2026-12-03T00:00Z (tick 430's start), relaycheck.py T= re-dated to
2026-12-03T00:00:00Z, disp-overrides reset {}, prev-la rebuilt from
tick430/sessions2.json, lo-cache rebuilt from tick430/payload3.json (all
2,631 chains incl. null-ts — warm-cache pull ~1 min, refetch fixed 0).
Clean gate tick: the gate's nudge chain **slang-14782 was a tick-430
repeat** — tick 430 sent the nudge (fixer replied 00:11:56Z "no action
owed") but **never stamped nudgedAt in supervisor-state**, so the
cooldown never armed and scan re-flagged it at 431. Dispositioned instead
of re-nudging: advisory:maintainer-driving (swoods-nv APPROVED draft
#14784 22:33Z; ready-flip on the 12-07 weekly list; CI ⏸️ yield-gate) →
awaiting_human, re-scan must_nudge 1→0, reconciliation clean (0 sent == 0
owed). 2 🔼 verified real (14782 disposition; 14821 fixer ack 00:17Z).
Escalates 22 + cost_stopped 14589 unchanged; no postmortems (14670/14823
closed by jkwak-work, closedByPullRequestsReferences empty → no
postmortem per detect rule). **Lesson: a tick that sends a nudge MUST
stamp nudgedAt on the chain's state entry (or record a disposition) the
same tick — an unstamped nudge re-trips the gate every hour.** Runbook
"latest tick dir" pointer advanced tick428 → tick431 (helpers unchanged
through 429/430; 430 was the actual base). Board delivered in 3 parts
(ids 86493/86495/86497); state saved _meta.tick=431 (guard passed);
tracker appended (guard passed).
