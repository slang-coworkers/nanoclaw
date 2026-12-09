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
Compressed 12-02 / 12-03 / 12-06 / **12-08** (ticks 405–450 to a few lines each; only the
newest tick stays full). The move-verbatim-to-archive convention is **retired** (the ~8 KB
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

slangpy-1260 escalate TRUE: PR #1261 APPROVED + CI 14/14 green, merge BLOCKED solely on
pending requested reviewers (jhelferty-nv/dshreiner-nv) — tick-441's "push dismissed the
approval" guess corrected; escalated to operator, added as the 23rd escalate-list key.
0 nudges; 3 🔼 real (all sibling-Main pause-queue intake dispositions on human PRs).
split.py m3 bug fixed (b-overflow rows silently dropped) →
[[orchestrator/tick-pitfalls/state-merge.md]]. Board 3 parts; _meta.tick=445; pointer 444→445.

## tick 446 (12-06 10:00 gate nudge tick)

Gate nudge #14885 FALSE (own bot Terminal docs filing, never journaled by the sibling →
advisory:filed-only). 3 🔼 real. botprs.py self-clobber recurrence recorded in
[[orchestrator/tick-pitfalls/plumbing.md]]. First sessions fetch TRUNCATED at exactly
10,000 rows (runbook's 20000 limit held). Board 3 parts; _meta.tick=446.

## tick 447 (12-06 22:00 gate nudge tick)

Gate nudge slangpy-1313 FALSE ("human spoke last" = automated pr-board-sync notice +
coderabbit summary; tick-414/#14745 shape) → advisory:awaiting-maintainer-review. 4 🔼
real; 🆕 5 (14889 = own bot verified filing from the #14887 analysis → filed-only).
Note-marker pitfall (🆕/🔼 leads v[1], not v[0]) →
[[orchestrator/tick-pitfalls/state-merge.md]]. Board 3 parts; _meta.tick=447; pointer 446→447.

## tick 449 (12-08 01:00 gate nudge tick)

🆕 7, 🔼 13 real; 10 raw nudge rows → 8 verified false + 2 real recovery (#14889/#14890)
+ 4 blind-spot/bookkeeping wakes; 6 msgs landed + nudgedAt stamped. #14771 proved DISTINCT
(artifacts posted, Fixes→Relates); #14902/#14908 second provider failures → operator
recovery, no more retries. split.py header bug fixed (m2 2/2→2/3 when m3 non-empty) →
[[orchestrator/tick-pitfalls/state-merge.md]]. Board 3 parts; _meta.tick=449; pointer
447→449 (448 sibling-run).

## tick 450 (12-08 16:31 gate nudge+escalate tick — recovered three died attempts)

03:33/10:15/16:25 sessions all died mid-pipeline (state never saved, board never
delivered); the run reused the pre-staged dir and refetched (11,358 sessions, --limit
20000). disp-overrides: kept the curated 8 + added 10097/14889/14920 as
advisory:operator-decision. Pitfall: a terminal:superseded override re-flagged 14118 as
action=nudge → overlay the live state entry instead
([[orchestrator/tick-pitfalls/state-merge.md]]). Two Main-group dispatch sessions
provider-failed BEFORE routing (14917/14924); a supervisor nudge cannot reach a
main-group session, so the tick completed the dispatches itself — the dispatch IS the
nudge for that shape. 3 archived; CI 12 changes, 0 CI nudges. Board 3 parts;
_meta.tick=450.

## tick 451 (12-08 17:00 gate nudge tick — #14359 wake verification)

tick451 = tick450 helpers, paths repointed, `since=` reset to 2026-12-08T16:31,
disp-overrides reset, notes carried + demoted, prev-la from tick450/sessions4,
lo-cache from tick450/payload3. Warm pull 2,666 chains / 6,206 sessions in
~1.5 min; no new chains (tick450 already journaled the day's filings). Raw 3
nudge rows → verified before sending: #14118 and #14359 had been woken during
the post-450 recovery pass and already responded (14118 status comment PATCHed
17:08Z; 14359 fixer resumed and is verifying kaizhangNV's pushed narrowing);
slang-rhi#1010 was a `parked:` token false positive and was re-tokenized to
`active:human-debate`. Final must_nudge 0; #14882's merged-PR validation wake
(97393) is carried as the tick's in-flight recovery. Blind sweeps: moved 3,
blind/runstop/killed/rl429/budget all clear; rl5xx shows recovered eval 429s
only. AM sweep: `gh pr list` GraphQL 502'd 5× on slang; REST fallback found 4
armed slang PRs, all human-owned (slangpy/rhi armed rows also human-owned) — no
bot auto-merge repair. GC 883 GB free (35.6%), coverage fresh 16 ok / 2 paused,
no gaps. Board 3 parts (97649/97651/97653); state _meta.tick=451 + tracker
appended (both guards OK). Runbook pointer advanced tick450 → tick451.

## tick 452 (12-08 18:00 gate nudge tick)

Gate nudge list of 20 = the 11-16 redrive-wave "Sorry" rows resurfacing: scan.py's
failed-turn limb (trumps every park except closed-by-us) re-armed on the stale
lo-cache `last_outbound_text`. Pull: foreground run (nohup died with the 120 s
shell again — foreground-with-long-timeout is the only working pattern).
33 must_nudge, all provider-failure probes; verified each row's REAL newest
outbound with `ncl sessions messages --reverse --limit 3` before sending (beware:
`--reverse` lists newest first — m[-1] on the regex grabs the OLDEST of the
window; take the FIRST match). 2 false positives from stale cache text corrected
in payload5.json (14118: fixer Terminal bookkeeping landed 17:08Z; 14758: the
"Sorry" was an INBOUND failureNotice, not our outbound) → re-scan 35 → 33.
33 nudges sent = must_nudge ✓ (12 live groups incl. 3 to own main-group threads
via to="orchestrator"; 21 queued into paused approver groups — queue file is the
real re-dispatch mechanism; added the 2 missing entries slang#13032/#13050).
#10097's fixer resumed 58 s after its probe. 2 🆕 own-bot Terminal filings
(14929, 14932) → filed-only, no dispatch. AM sweep: GraphQL 502'd again → REST
fallback (list pages filter draft=false, per-PR GET auto_merge) — 5 armed slang
PRs all human/unapproved; nothing actionable. GC 871 GB free, clean. Board 3
parts (98133/98135/98137); _meta.tick=452 + tracker appended (both guards OK).
Runbook pointer advanced tick451 → tick452.

## tick 456 (12-09 01:00 gate nudge+escalate tick)

tick455 helpers, paths repointed, `since=` → 2026-12-08T22:15, disp-overrides reset,
notes carried + demoted (6), lo-cache from tick455/payload3 (2,669 chains, ts:null
included), prev-la from tick455/sessions2. botprs.py self-clobber RECURRED (stdout
redirect again — 3rd time; consider deleting the `> botprs.json` from the runbook
step): re-ran without redirect. Gate's 9 nudge flags ALL false the same way: the
gate's incremental scan runs pre-botbind; full-pull botbind bound each to a live
OPEN closer PR (verified all 9 with `gh pr view … closingIssuesReferences`) →
awaiting_human/pr-open, must_nudge 0, sent 0 ✓. 23 escalate rows = standing
escalate-list unchanged since tick 445, no re-presentation. Archived 2: #10097
(our #14938 merged — no postmortem), #14896 (human #14935 same-day; postmortem
learning: root cause was already in our triage brief — a never-expiring
`advisory:` provider-recovery hold parked a same-day-fixable regression; holds on
those should carry an R11 re-check). CI: 25 ❌-stale all awaiting_human → 0 CI
nudges. AM sweep: 2 armed, both human DIRTY. Sweeps blind/killed/budget/rl429
clean; moved.py 4 rows = 2 real 🔼 (#13330 R3 verdict, #14653 conflict resolved)
+ #14589 delivery artifact + slangpy#1223 babysitter. GC 844 GB free (34%),
coverage fresh, 16 ok / 2 paused. Board 3 parts (100105/100107/100109);
_meta.tick=456 + tracker appended (both guards OK).

## tick 453 (12-08 20:00 gate nudge tick)

Gate's 2 nudge rows both FALSE, verified against GitHub before any send:
slang#14932 = own-bot Terminal docs filing → advisory:filed-only; slangpy#1313 =
bot answered the filer's Jetson-Orin repro 18:55Z with an explicit handoff →
active:human-debate (both via disp-overrides + re-scan; must_nudge 2 → 0,
sent 0 = 0 ✓). 23 escalate rows = the standing escalate-list unchanged since
tick 445, no re-presentation. Pull warm ~5 min (2,668 chains; 11,386 sessions,
--limit 20000 headroom OK). botprs.py self-clobber recurrence: ran with
`> botprs.json` redirect again — the script writes the file itself; stdout
redirect truncates-then-overwrites the JSON head (fixed by re-running without
redirect). #12339 PR-discovery artifact: pull returned pr:None while #12340 is
still OPEN → art-override added, no state trust. Archived 2 (14359 our #14362
merged; 14916 closed by human #14925 after our covered-by-#12218 disposition).
CI: 25 ❌-stale all awaiting_human (parked on review) → 0 CI nudges. AM sweep:
GraphQL worked this tick; 2 armed PRs both human-owned DIRTY. GC 843 GB free
(34%), 16 ok / 2 paused, clean. Board 3 parts (98799/98801/98803);
_meta.tick=453 + tracker appended (both guards OK). Runbook pointer advanced
tick452 → tick453.
