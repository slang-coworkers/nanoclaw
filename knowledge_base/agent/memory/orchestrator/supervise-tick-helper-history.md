---
type: reference
name: supervise-tick-helper-history
description: "Per-tick history of the /supervise-issues helper scripts — recent ticks in full, older ticks compressed to one line each. NEW per-tick notes append a `## tick NNN` section at the END of this file — never back into the runbook's step 2. Durable pipeline gotchas go to the tick-pitfalls/ stage files, not here."
metadata:
  node_type: memory
  type: reference
---

# Supervise-tick helper history

Split out of [[orchestrator/supervise-tick-runbook.md]] step 2 on 2026-11-20. The durable
rules (real-tick-number check, pre-state source, disp-overrides reset, harness timeout
rules) live in the runbook. **New entries append a `## tick NNN` section at the END**; a
pipeline gotcha goes to the matching [[orchestrator/tick-pitfalls/index.md]] stage file, a
new false-positive shape to [[orchestrator/supervise-tick-false-positives.md]], a new
blind spot to [[orchestrator/supervise-tick-blind-spots.md]] — not here.
Compressed 12-02 / 12-03 / **12-06** (ticks 405–444 one line each; only the newest tick
stays full). The move-verbatim-to-archive convention is **retired** (the ~8 KB
[[orchestrator/supervise-tick-history-archive.md]] cannot absorb a block without crossing
the same cap). When this file regrows, compress the oldest full sections the same way; a
detail survives compression only if it is in no runbook / false-positives / pitfalls /
blind-spots page — per-chain dispositions live in the chain records.

Stable facts, kept here so the compressed entries below can drop them:

- **Dead ticks are harmless** (406/408/413/417/419–421/423/424): a tick whose session ended
  without bookkeeping still saved `_meta.tick` correctly and the next tick copies its
  helpers forward directly. Never "repair" the gap; the next entry notes it.
- **cost_stopped 14589 is closed** (human Stop 11-18). moved.py's recurring
  "running/last_active" rows on it are delivery-attempt artifacts, not activity;
  `needs_cost_notice` stays false.
- **A tick that sends a nudge MUST stamp nudgedAt (or record a disposition) the same
  tick** — an unstamped nudge re-trips the gate every hour (tick-430/431, 12-03).

## tick 405 (11-25 20:00 gate)

tick404 helpers. Gate flags (14212, rhi-986) both false positives; 4 🆕 incl. 14726
bot-filed (advisory:follow-up-backlog); 14693+14703 closed+archived. Pointer → tick405.

## tick 407 (11-26 10:00 full-pass)

🆕 14730 (self-driving, APPROVE_WITH_NITS patch); 10 gate flags all cooldown-class;
relaycheck.py T= re-dated. Pointer → tick407.

## tick 409 (11-27 01:00 full-pass)

closed-since search re-dated; 1 CI-rebase nudge (rhi-989 BEHIND) — landed. #14710 MERGED
→ #14707/#11357 archived. Postmortem learning: bot-filed infra issue + small harness fix
→ file the PR, don't wait for maintainer tiebreak.

## tick 410 (11-27 12:00 gate)

🆕 14739's first session appeared MID-TICK (step-6 re-list + relaycheck caught it);
journaled via minimal payload2b patch; title hand-added to titles.json. Gate flag (14737)
false (maintainer umbrella).

## tick 411 (11-27 13:00 gate)

Escalate flag (14730) false: fixer "parked by design". prev-la-blind.json absent in
tick410 → rebuilt from its sessions.json before blind.py/moved.py.

## tick 412 (11-27 14:00 gate)

Nudge flag (14739) false: Fix Review Request landed after the 14:04 pull (tick-350 line-61
shape) → payload5 patched with fresh session + our_last_outbound + pr record.

## tick 414 (11-27 22:00 gate)

Nudge flag (14745) false: pr-board-sync-assignment notice read as human (shape now in the
false-positives page). 1 CI-rebase nudge (rhi-989) — landed. 6 real 🔼 incl. 3 stale-replay
ci_failed no-action.

## tick 415 (11-28 11:00 full-pass)

1 real 🔼 (rhi-989: fixer recovered, CI green, BLOCKED on maintainer review). 13579 CI
settled. 14589 moved.py row = delivery artifact (1st). art-override dropped 10842→rhi#802.

## tick 416 (11-28 16:00 gate)

Nudge flag (14005) false: gate-no-PR shape (#12014 ⇒ awaiting_human). 1 CI-rebase nudge
(rhi-976 BEHIND, pinned the owning sibling session). Suffix-base check journaled an Aug-8
archived chain (12231). 14589 artifact 2nd recurrence.

## tick 418 (11-29 10:00 gate)

tick417 helpers (clean dead-tick). Nudge flag (14765) false — our own bot Terminal filing
(#14548 self-echo) → advisory:filed-only. 12 🆕 (charlesjhlee-nv morning wave #14753–60 +
side-finds #14765–68); 4 real 🔼; slang GraphQL 502 → REST fallback for auto-merge.

## tick 422 (11-30 17:00 gate)

419–421 clean dead-ticks. Nudge flag (14780) false — own bot Terminal filing (#14778) →
filed-only. 1 real 🔼 (14778 → draft #14779); 2 CI-rebase nudges (rhi-976, rhi-989);
slang#14771 runner stall (17.7h) noted.

## tick 425 (12-02 02:00 gate, redo of aborted Dec-1 17:00 attempt)

Aborted attempt preserved as tick425-aborted/. Nudge flag (14806) false — maintainer
opened his own PR #14807 → advisory:maintainer-driving. 4 🆕 (2 fix chains w/ drafts,
14797 design ask parked); 1 CI-rebase nudge (rhi-989). **Held slang 14775/14782 BEHIND
refreshes: yield-gate deadlock** (~18 bot dispatch runs waiting on
falcor-build-approval-gate; a merge-master would enqueue more zombies).

## tick 427 (12-02 15:00 gate)

Nudge flag (14814) false — bot Terminal filing → filed-only. 3 real 🔼 (14732 design
answers → draft PR #14813). Yield-gate deadlock persists (177 waiting runs) → BEHIND
refreshes held again.

## tick 428 (12-02 19:00 gate)

Nudge flag (14641) REAL — @jkwak-work on draft #14643's issue → chain-nudge sent+verified.
**Yield-gate deadlock CLEARED** (177→17) → released the tick-425 hold (14775 nudge;
14782 self-re-dispatched). 2 🆕 mid-tick post-pull (14816 human, 14817 own filing →
filed-only; hand-added to payload5). 8 real 🔼. Relaycheck: 7 landed, 1 NOT-FOUND (14744 —
active sibling Main answering on-GitHub).

## tick 431 (12-03 02:00 gate)

Gate's nudge chain **14782 was a tick-430 repeat**: tick 430 nudged but never stamped
nudgedAt, so scan re-flagged → dispositioned instead (swoods-nv APPROVED draft #14784;
ready-flip on the 12-07 weekly list). Lesson promoted to stable facts above. Pointer →
tick431.

## tick 432 (12-03 13:00 gate)

Clean helpers, since reset to tick-431 start, lo-cache rebuilt from tick431/payload3.json
(all 2,631 chains — key by the chain dict key, NOT a `threadId` field; see
[[orchestrator/tick-pitfalls/pull-cache.md]]). Nudge chain **14834 TRUE positive** — new
skiminki-nv batch fixer silent ~1.6h past its build ETA; nudge sent pinned to the fixer on
the canonical key, landed seq 10, nudgedAt stamped same tick, reconciliation clean. 3 🆕
w/ drafts (#14835/#14836); 7 🔼 all real (ready-flip + our CI webhook reports); 2 BEHIND
rows HELD (no yield-gate jam). Board 3 parts; state saved _meta.tick=432; runbook pointer
advanced → tick432.

## tick 436 (12-03 22:00 gate)

Clean gate tick. The gate's 3 nudge chains (14843/44/45) were TRUE flags of our own
nv-slang-bot filing batch (#14671 staged split) but FALSE nudges → advisory:filed-only
after GitHub verification, must_nudge 0. 4 🆕 incl. 14848 (Defender FP, recheck armed);
3 🔼 real. Paste-typo lesson recurrence (tick-362 family): msg2 typed "#14883" for
"#14683" — caught by grepping file vs sent text, corrected inline. #14825 BEHIND held.
Board 3 parts; _meta.tick=436; pointer advanced → tick436.

## tick 437 (12-04 05:00 gate)

Gate nudge #14653: TRUE flag, FALSE timing — fixer mid-turn, commits invisible while no
PR (blind-spot shape 21; nudge sent anyway per the 1-per-flagged-row invariant, no
disposition persisted). 6 🔼 all real; 0 🆕. Gotchas moved to stage files: GC `find` exit-1
broke the `&&` chain ([[orchestrator/tick-pitfalls/worktree-gc.md]]); re-read copied
notes.json before rewriting — restored sibling Main's richer entries
([[orchestrator/tick-pitfalls/state-merge.md]]). #14825 merge held on human approvals;
#13370 newly BEHIND = human PR, not ours. Board 3 parts; _meta.tick=437; pointer →
tick437.

## tick 441 (12-04 22:00 gate)

Gate nudge #14864: TRUE flag, FALSE timing — fixer mid-turn (shape 21 again; sent anyway,
verified seq-10, no disposition). 1 CI-rebase nudge: slangpy-1260 (PR #1261 APPROVED but
BEHIND; nudged so the maintainer merge unblocks). #14856 MERGED (archived by sibling Main
before this tick); #14825 auto-merge MERGED → #14822 archived. 4 🔼 real. Fresh BEHIND
rows 14821/rhi-989 HELD. Siblings ran ticks 438–440 (no entries here).

## tick 444 (12-05 18:00 gate)

Gate nudge #14882: FALSE — Main's own issue_opened bubble that dispositioned at intake
(resolved-elsewhere, author's own open PR #14878; tick 443's 🆕 note had misread it as
"triager dispatched" — shape now on the false-positives page). Step-7 postmortem for
#14864: our #14870 superseded by the author's own merged #14867; learning appended.
CI: zero cell changes. AM sweep: #14880/#14881 merged. Board 2 parts; _meta.tick=444;
runbook pointer advanced 441 → 444 (siblings ran 442/443 without advancing it).

## tick 445 (12-05 23:00 gate escalate tick)

tick445 = tick444 helpers unchanged, paths repointed, since= reset to
2026-12-05T18:00, disp-overrides reset {}, nudged/real-updates reset [],
notes carried + demoted (2 stale 🆕/🔼), prev-la from tick444/sessions2.json
(11,178), lo-cache from tick444/payload3.json (all 2,646 chains). Warm pull
~4 min; refetch 0; 11,179 sessions.
Gate escalate slangpy-1260: TRUE positive, verified live — PR #1261 APPROVED
(ccummingsNV) + CI 14/14 green + head 6/0 vs main; merge BLOCKED solely on
requested reviews from jhelferty-nv (board-sync shepherd) + dshreiner-nv;
reviewDecision=APPROVED stands, so tick-441's "push dismissed the approval"
guess was WRONG (block = pending requested reviewers, not a dismissal) —
note corrected, escalated to operator, added as the 23rd escalate-list key.
0 nudges (must_nudge 0, cooldown 51) — clean reconciliation. 3 🔼 real
(12136/12446/slangpy-1223), all traced to sibling-Main pause-queue intake
dispositions of pr_ready_for_review webhooks on HUMAN PRs (jvepsalainen ×2,
CI-babysitter sweep for 1223); #14883's gh-pr- session = the dispatching
Main's own intake bubble (queued for paused approver) — NOT a new chain.
CI: #12446 ✅→✅⤵️ BEHIND, #12136 fresh green run — no bot lanes moved, no
CI nudge. AM sweep: 6 armed, all human-owned, unchanged. GC 958 GB (38.6%),
REAP 14 / KEEP 82. **split.py m3 bug fixed this tick: `m3=''` meant b-overflow
rows were never written to msg3.md — b=1 row (slangpy#1232) was silently
dropped from chat; recovered from inline_rows.md and sent as part 3/3. m3 now
composed from b when non-empty (tick-444 and earlier only escaped it because
b=0).** Board 3 parts (92189/92191/92193); state _meta.tick=445; tracker
appended (both guards OK). Runbook pointer advanced tick444 → tick445.

## tick 446 (12-06 10:00 gate nudge tick)

tick446 = tick445 helpers unchanged, paths repointed, since= reset to
2026-12-05T23:45, disp-overrides reset {}, nudged/real-updates reset [],
notes carried + demoted (4 stale 🆕/🔼), prev-la from tick445/sessions2.json
(11,179), lo-cache from tick445/payload3.json (all 2,646 chains). Warm pull
~4 min; refetch_lo 0, refetch_none 0 (one "deeper" sess-1792038484337-jmv3wy,
benign); 11,188 sessions both fetches (first fetch at --limit 10000 TRUNCATED
at exactly 10,000 rows — the runbook's 20000 limit held).
Gate nudge slang#14885: FALSE — our own nv-slang-bot[bot] Terminal docs filing
by slang-discord-support (08:18Z filed-only intake disposition already in the
session transcript; never journaled to state by the sibling) → disp-overrides
`advisory:filed-only`, re-scan must_nudge 0. 3 🔼 real (14016 CI-yield webhook
on follow-up #14050 re-dispatch 47612443420; 14334 ⏳→⏸️ priority yield;
14752 new community compile-cost data comment 08:16Z). CI label churn:
4 advisory chains dropped `(recheck)` ❌→❌ same run id; #14872/#14875 new
draft-PR lanes ⏳ running; slangpy-1260 ✅⤵️→✅ (head current again; escalated
item unchanged — still blocked on requested reviews). AM sweep down to 1 armed
(slangpy#934, human). GC 1,019 GB (41.1%). Board 3 parts (92589/92591/92593),
all verified byte-for-byte vs msg files; state _meta.tick=446; tracker
appended (both guards OK). NEW plumbing pitfall recorded: `python3 botprs.py
> botprs.json` clobbers the output — the script writes botprs.json itself and
its stdout print lines flush at exit over the JSON head (botbind then fails
"Expecting value: char 0"); redirect stdout to a log file, never to the
script's own output file ([[orchestrator/tick-pitfalls/plumbing.md]]).

## tick 447 (12-06 22:00 gate nudge tick)

tick447 = tick446 helpers unchanged, paths repointed, since= reset to
2026-12-06T10:00, disp-overrides reset {}, nudged/real-updates reset [],
notes carried + demoted (4 stale 🆕/🔼), prev-la from tick446/sessions2.json
(11,188), lo-cache from tick446/payload3.json (all 2,646 chains). Warm pull
~5 min (2,652 chains); refetch 0/0 (same benign "deeper" sess-…-jmv3wy);
sessions 11,206 both fetches.
Gate nudge slangpy-1313: FALSE — "human spoke last" is the automated
pr-board-sync-assignment notice (github-actions) + coderabbit summary, both
non-nv-slang-bot so is_bot=false (tick-414/#14745 shape); disp-overrides
`advisory:awaiting-maintainer-review`, re-scan must_nudge 0. Draft PR #1314
healthy (nits applied, CI ✅, parked on maintainer + external aarch64
nightly, recheck 12-08). 4 🔼 real (12392 community re-engage answered
in-chain; 12446 human head push → CI ❌(recheck) BLOCKED, read-only surfaced
only; 14408 fresh community repro after terminal advisory — maintainer owns;
9643 bot community answer). 🆕 5: 14887/14890/14891 human issues (triagers
live, recheck tasks on 14890/14891), 14889 our own bot verified filing from
the #14887 analysis (filed-only), slangpy-1313. CI: #14053/#14334 ⏸️→⏳ window
churn; #14887 new lane ⏳; slangpy-1260 ✅ standing escalation unchanged. AM
sweep 0 armed (slangpy#934 dropped off). GC 1,002 GB (40.4%), REAP 8 / KEEP
77. Note-writing pitfall hit once (self-caught before delivery): the 🆕/🔼
marker must lead the NEXT cell (notes v[1]) for split.py's last-cell detection
and board274 priority — putting it in v[0] rendered 0 new/upd in split.
Board 3 parts (93159/93161/93163), verified byte-for-byte vs msg files;
state _meta.tick=447; tracker appended (both guards OK); runbook pointer
advanced tick446 → tick447.

## tick 449 (12-08 01:00 gate nudge tick)

tick449 = tick448 helpers (sibling-run tick), paths repointed, since= reset to
2026-12-07T10:00, disp-overrides reset {}, nudged/real-updates reset [],
notes carried + demoted (2 stale 🆕/🔼), prev-la from tick448/sessions2.json
(11,210), lo-cache from tick448/payload3.json (all 2,652 chains). Warm pull
2,658 chains + mid-tick #14912 = 2,659; 11,265 sessions / 6,184 gh-issue at
pull; refetch_lo 2 (incl. gate chain #14902), refetch_none 0. 🆕 7,
🔼 13 real. Raw 10 nudge rows → 8 verified false positives + 2 real recovery
(#14889/#14890); 4 further blind-spot/bookkeeping wakes (#14771/#14902/
#14908/#14817). Six total messages, all landed + nudgedAt stamped; final
must_nudge 0. #14890 posted its maintainer reply + cancelled stale recheck;
#14771 proved DISTINCT, posted both artifacts + re-scoped Fixes→Relates;
#14902/#14908 second provider failures → operator recovery, no more retries.
CI 4 changes, zero CI nudges; AM sweep 3 human-owned; newly archived 5;
#14840's existing postmortem learning recorded without duplication. GC 915 GB,
coverage 16 ok / 2 paused. **split.py header bug fixed: m2 said 2/2 even when
m3 non-empty; now rewrites to 2/3 when b is non-empty, verified idempotent
byte-for-byte against the delivered files.** Board 3 parts (94995/94997/94999),
state _meta.tick=449 + tracker appended (both guards OK); runbook pointer
advanced tick447 → tick449 (tick448 was a sibling run).
