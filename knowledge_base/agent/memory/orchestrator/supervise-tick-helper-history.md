---
type: reference
name: supervise-tick-helper-history
description: "Per-tick history of the /supervise-issues helper scripts — recent ticks compressed to a few lines each. NEW per-tick notes append a `## tick NNN` section at the END of this file; durable pipeline gotchas go to the tick-pitfalls/ stage files, not here."
metadata:
  node_type: memory
  type: reference
---

# Supervise-tick helper history

Split out of [[orchestrator/supervise-tick-runbook.md]] step 2 on 2026-11-20; the durable rules live in the
runbook. **New entries append a `## tick NNN` section at the END**; a pipeline gotcha goes to the matching
[[orchestrator/tick-pitfalls/index.md]] stage file, a new false-positive shape to
[[orchestrator/supervise-tick-false-positives.md]], a new blind spot to
[[orchestrator/supervise-tick-blind-spots.md]] — not here. Compressed through **12-09** (ticks 405–467 to a few
lines each). The move-verbatim-to-archive convention is **retired** (the ~8 KB
[[orchestrator/supervise-tick-history-archive.md]] cannot absorb a block without crossing the same cap). When this
file regrows, compress the oldest sections the same way; a detail survives only if it is in no runbook /
false-positives / pitfalls / blind-spots page — per-chain dispositions live in the chain records.

Stable facts (kept here so the compressed entries can drop them):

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
opened his own PR #14807 → advisory:maintainer-driving. 4 🆕; 1 CI-rebase nudge
(rhi-989). **Held slang 14775/14782 BEHIND refreshes: yield-gate deadlock** (~18 bot
dispatch runs waiting on falcor-build-approval-gate; a merge-master would enqueue zombies).

## tick 427 (12-02 15:00 gate)

Nudge flag (14814) false — own Terminal filing → filed-only. 3 real 🔼 (14732 design
answers → draft #14813). Yield-gate deadlock persists (177 waiting) → BEHIND held again.

## tick 428 (12-02 19:00 gate)

Nudge flag (14641) REAL — @jkwak-work on draft #14643's issue → chain-nudge sent+verified.
**Yield-gate deadlock CLEARED (177→17)** → released the tick-425 hold. 2 🆕 mid-tick
(14816 human, 14817 own filing → filed-only). Relaycheck: 1 NOT-FOUND (14744 — active
sibling Main answering on-GitHub). 8 real 🔼. Pointer → tick428.

## tick 431 (12-03 02:00 gate)

Nudge chain 14782 was a tick-430 repeat: nudged but never stamped nudgedAt → re-flagged;
dispositioned (swoods-nv APPROVED draft #14784). Lesson promoted to stable facts above.
Pointer → tick431.

## tick 432 (12-03 13:00 gate)

Nudge chain 14834 TRUE positive (skiminki-nv batch fixer silent ~1.6h past build ETA);
nudge landed seq 10, nudgedAt stamped same tick. lo-cache rebuilt from tick431/payload3 —
key by the chain dict key, NOT a `threadId` field ([[orchestrator/tick-pitfalls/pull-cache.md]]).
3 🆕 w/ drafts; 7 🔼 all real. Pointer → tick432.

## tick 436 (12-03 22:00 gate)

3 nudge chains (14843/44/45) TRUE flags of own #14671 filing batch but FALSE nudges →
filed-only. Paste-typo recurrence (tick-362 family): msg2 typed "#14883" for "#14683" —
caught by grepping file vs sent text, corrected inline. Pointer → tick436.

## tick 437 (12-04 05:00 gate)

#14653 TRUE flag, FALSE timing — fixer mid-turn (blind-spot shape 21; nudge sent anyway
per the 1-per-flagged-row invariant). Gotchas → stage files: GC `find` exit-1 broke the
`&&` chain ([[orchestrator/tick-pitfalls/worktree-gc.md]]); re-read copied notes.json
before rewriting ([[orchestrator/tick-pitfalls/state-merge.md]]). Pointer → tick437.

## tick 441 (12-04 22:00 gate)

#14864 TRUE flag, FALSE timing (shape 21 again; sent anyway, no disposition). 1 CI-rebase nudge: slangpy-1260
(PR #1261 APPROVED but BEHIND — later the tick-445 escalate). #14856 MERGED; #14825 auto-merge MERGED → #14822
archived. Siblings ran 438–440. Pointer → tick441.

## tick 444 (12-05 18:00 gate)

#14882 FALSE — own issue_opened bubble dispositioned at intake (resolved-elsewhere, author's open PR #14878; shape
now on [[orchestrator/supervise-tick-false-positives-own-filings.md]]). #14864 postmortem: our #14870 superseded by
author's merged #14867; learning appended. Pointer 441 → 444.

## tick 445 (12-05 23:00 gate escalate tick)

slangpy-1260 escalate TRUE: PR #1261 APPROVED + CI 14/14 green, merge BLOCKED solely on
pending requested reviewers (jhelferty-nv/dshreiner-nv) → operator, 23rd escalate-list
key. split.py m3 bug fixed (b-overflow rows silently dropped) →
[[orchestrator/tick-pitfalls/state-merge.md]]. Pointer 444→445.

## tick 446 (12-06 10:00 gate nudge tick)

#14885 FALSE (own bot Terminal docs filing → filed-only). botprs.py self-clobber →
[[orchestrator/tick-pitfalls/plumbing.md]]. First sessions fetch TRUNCATED at exactly
10,000 rows (runbook's 20000 limit held). Pointer → tick446.

## tick 447 (12-06 22:00 gate nudge tick)

slangpy-1313 FALSE ("human spoke last" = automated pr-board-sync notice + coderabbit;
tick-414/#14745 shape) → advisory:awaiting-maintainer-review. Note-marker pitfall
(🆕/🔼 leads v[1], not v[0]) → [[orchestrator/tick-pitfalls/state-merge.md]]. Pointer → tick447.

## tick 449 (12-08 01:00 gate nudge tick)

10 raw nudge rows → 8 verified false + 2 real recovery (#14889/#14890); #14771 proved DISTINCT (artifacts posted,
Fixes→Relates); #14902/#14908 second provider failures → operator recovery, no more retries. split.py header bug
(m2 2/2→2/3 when m3 non-empty) → [[orchestrator/tick-pitfalls/state-merge.md]]. Pointer 447→449 (448 sibling-run).

## tick 450 (12-08 16:31 gate nudge+escalate tick — recovered three died attempts)

03:33/10:15/16:25 sessions died mid-pipeline; reused the pre-staged dir and refetched. disp-overrides: curated 8 +
10097/14889/14920 as advisory:operator-decision. A terminal:superseded override re-flagged 14118 → overlay the live
state entry instead ([[orchestrator/tick-pitfalls/state-merge.md]]). **A supervisor nudge cannot reach a main-group
session — two Main dispatch sessions provider-failed BEFORE routing (14917/14924), so the tick completed the
dispatches itself: the dispatch IS the nudge for that shape.** Pointer → tick450.

## tick 451 (12-08 17:00 gate nudge tick — #14359 wake verification)

#14118/#14359 had already been woken in the post-450 recovery pass and responded;
slang-rhi#1010 was a `parked:` token false positive → re-tokenized `active:human-debate`.
must_nudge 0. AM sweep: GraphQL 502'd 5× → REST fallback, 4 armed slang PRs all
human-owned. Pointer → tick451.

## tick 452 (12-08 18:00 gate nudge tick)

Gate nudge list of 20 = the 11-16 redrive-wave "Sorry" rows resurfacing (scan.py's failed-turn limb re-armed on stale
lo-cache `last_outbound_text`). Verified each row's REAL newest outbound with `ncl sessions messages --reverse
--limit 3` — `--reverse` lists newest first, so take the FIRST regex match (m[-1] grabs the OLDEST). 33
provider-failure probes sent (12 live groups; 21 queued into paused approver groups — the queue file is the real
re-dispatch mechanism; added missing slang#13032/#13050). #10097's fixer resumed 58 s after its probe. Pointer → tick452.

## tick 456 (12-09 01:00 gate nudge+escalate tick)

Gate's 9 nudge flags ALL false — FIRST occurrence of the pre-botbind gate phantom-nudge shape (now on
[[orchestrator/supervise-tick-false-positives-timing.md]]); verified all 9 with `gh pr view … closingIssuesReferences`,
must_nudge 0, sent 0 ✓. botprs.py self-clobber 3rd recurrence ([[orchestrator/tick-pitfalls/plumbing.md]]).
Archived 2: #10097 (our #14938 merged), #14896 (human #14935 same-day; postmortem: a never-expiring `advisory:`
provider-recovery hold parked a same-day-fixable regression — such holds should carry an R11 re-check). Pointer → tick456.

## tick 453 (12-08 20:00 gate nudge tick)

Gate's 2 nudge rows both FALSE, verified against GitHub: slang#14932 = own-bot Terminal docs filing →
filed-only; slangpy#1313 = bot answered with an explicit handoff → active:human-debate (sent 0 ✓). botprs.py
self-clobber 2nd recurrence. #12339 PR-discovery artifact (pull returned pr:None while #12340 was OPEN) →
art-override added. Archived 2 (14359 our #14362 merged; 14916 closed by human #14925). Pointer tick452 → tick453.

## tick 457 (12-09 03:00 gate nudge tick)

Gate's 11 nudge flags ALL false, a new flavor: not pre-botbind (tick 456) but the gate's incremental scan MISSING
dispositions — full-pull scan parks all 11 as `human-owned: advisory` ×3 / `read-only-role` ×6 (paused approver) /
`pr-open` ×2. 22 🔼: only #13330 real (R3 verdict applied+verified on draft #14939); the other 21 = the paused-approver
cohort flap (shape on [[orchestrator/supervise-tick-false-positives-cost-approver.md]]). AM sweep: GraphQL listed
slang#934 armed+DIRTY but REST showed `auto_merge: null`, human author — false read; GraphQL 502'd → REST fallback.
Pointer → tick457.

## tick 460 (12-09 09:00 gate nudge+escalate tick)

tick459 helpers, `since=` → 07:00. Gate's 9 nudge flags ALL false (pre-botbind phantom shape —
[[orchestrator/supervise-tick-false-positives-timing.md]]). 23 standing escalations re-ridden. 🆕 1: #14951 own-bot
Terminal filing → `advisory:filed-only` (chain record). 0 CI nudges; AM armed set all human. prfix 1 correction
(#11877 → PR #12162); botbind bound slangpy#1154/#1155/#1173. Pointer 457 → 460.

## tick 461

- **`--limit 10000` truncation hit LIVE**: sessions list returned exactly 10,000 rows (real total 11,465) — 1,465
  sessions (incl. gh-issue chains) nearly dropped silently. Rule promoted to runbook step 1.
- **`prev-la-blind.json` is NOT in the step-2 copy list** (blind.py/moved.py need it) — promoted to runbook step 2.
- 10 gate nudges all false (4th consecutive phantom tick, 458–461). 3 new chains (slang#14957/58/59, triaged
  same-morning, parked). Auto-merge: slang#14950 merged; 5 armed, all human-owned. GraphQL 502s →
  REST fallback. Board 3 parts (101371/101373/101375); both guards OK.

## tick 464

- **Sibling Main sessions write `memory/supervisor-state.json` MID-tick** (17:15 write during the 17:01–17:20 tick)
  and **notes.json can quote PRIOR-DAY timestamps** — both durable, promoted to [[orchestrator/tick-pitfalls/state-merge.md]].
- 9 gate nudges all false (5th consecutive phantom tick). 22 phantom 🔼 demoted (21 paused-approver cohort + #12339
  bookkeeping); 3 real: #13747 (rebase done, CI ⏳), #14698 (chain closed, superseded-in-part by merged #14721),
  #14924 (unassigned → triage-meeting park). 🆕 1 (#14964, triaged 16:38Z, parked). Board 3 parts
  (102231/102233/102235); both guards OK. Pointer 461 → 464.

## tick 466 (12-09 20:00 gate nudge+escalate tick)

- **Gate phantom-ESCALATE variant (new):** 21 `escalate` flags = the ENTIRE paused-approver cohort after the gate
  pull's step-1 `ncl groups list --json 2>/dev/null` failed SILENTLY → empty `folder_by_group` → scan.py
  `is_read_only_role_only` fails closed. Full shape + the chain-side hardening (`advisory:paused-approver`
  dispositions for all 21 — the HUMAN_OWNED park needs NO folder map) on
  [[orchestrator/supervise-tick-false-positives-cost-approver.md]]; registry-side fail-loud fix with the operator.
- 9 gate nudges all false (6th consecutive phantom tick, botbind binds them). 23 standing escalations re-ridden.
- **Paste defect (mine):** part-2 send appended 6 standing-escalation rows from the tick-465 TRACKER excerpt —
  "paste only from THIS tick's msgN.md" promoted to runbook step 7.
- rl5xx: a "DEAD" verdict CAN recover (sess-…20re4u) — promoted to blind-spots-dead-turns shape 18.
- Archived +2 (own merges #13747/#14687). Board 3 parts (105811/105815/105817); both guards OK. Pointer 464 → 466.
## tick 467 (12-09 21:00 gate nudge+escalate)

Clean copy-paste tick from tick466 helpers; no pipeline changes. Gate flags all false / already-presented: the same 9
phantom nudges (**7th consecutive tick** — botbind rebound byte-identically; spot-verified PR #14096 closes #13061,
PR #12602 closes #12587–#12589) and the 23 standing escalations. must_nudge 0, sent 0 ✓. 🆕 0, 🔼 3 real
(14875/14917/14964, all fresh bot PRs with CI ⏳; #14964's bounce-resolution live mid-tick). Archived +2, both closed
COMPLETED 20:58Z by maintainer PRs — #13486 (saipraveenb25 #13677; bot-filed side-find) and #14958 (jkwak-work
#14961; triage-only) — no learning (no bot work superseded). relaycheck: 6 MISSING all no-chain albertrodriguezclo
merge-narration bursts, 1 real comment DELIVERED. eval-slang-reviewer 429s all RECOVERED. Board 3 parts
(106163/106165/106167); both guards OK. Pointer → tick467.

## tick 469 (12-10 00:00 gate escalate tick)

Clean copy-paste tick from tick468 helpers. Gate flags: 20 `escalate`, ALL shown-again human-owned:advisory
(slang#12567/#12749/#13032/#13050/#13127/#13151/#13154/#13181/#13204/#13231/#13303/#13316/#13328/#13353/#13369/
#13370/#8809, slang-rhi#881, slang-vs-extension#41, slangpy#1088) — full-pull scan reads every one
`awaiting_human`/`action=none`; the known gate-vs-full-scan pattern, no new escalation. must_nudge 0, sent 0 ✓.
🆕 1 (slang#14974 Metal multisample GPU hang, filed 00:08Z mid-tick — appeared in the step-6 sessions re-list,
NOT in payload; added the chain entry + its 2 sessions to payload5 by hand, re-ran scan → `dispatched`/
fresh-dispatch, triager running), 🔼 2 (14917 draft PR #14969 awaiting review; 14972 maintainer follow-up,
worker running). Two self-inflicted recoveries: (1) `python3 botprs.py payload2.json >botprs.json` CLOBBERS
botprs.json with the log — botprs.py writes the file itself, never redirect its stdout (botbind then dies on
empty JSON); (2) ci.py/titles.py need payload5.json+scan-out3.json to EXIST before bgall.sh — with empty
disp-overrides, cp payload3→payload5 + scan-out1→scan-out3 first, then re-run runs/ci/titles. Auto-merge sweep:
`gh pr list` GraphQL 502 again — direct `gh api graphql` pagination fallback; 5 armed, all human-owned
(jkiviluoto-nv, szihs, jvepsalainen-nv ×2, jkwak-work), 0 bot-armed. relaycheck 4 LANDED / 0 MISSING.
eval-slang-reviewer 429 bursts all RECOVERED. GC: 630 GB free (25.4%), no gaps/residue; paused groups
slang-pr-approver + legacy_slang-reviewer. Board 3 parts (106853/106855/106857); both guards OK.
Pointer → tick469.

**Tick 470 (2026-12-10 01:00Z):** gate wake `nudge` ×1 (slang#14972 — false positive: maintainer polling another
maintainer; recorded `active:human-debate`, rescan must_nudge=0, 0 nudges sent). **NEW scan.py divergence:** the
skill's scan.py (failed-turn check, ~12-09) now outranks the human-owned advisory park — it promoted all 21
paused-approver chains (dead sessions since the 11-16 06:47Z fleet failure; 12-08 nudges never landed) to
`escalate`; tick-side tickNNN/scan.py copies are the OLD logic. Escalated as ONE dashboard question (timed out,
operator offline), `escalatedAt` set on all 21, escalate-list.json 23→44. **runstop.py needs
`prev-sessions2.json`** (copy prev tick's sessions2.json — not in the runbook step-2 copy set).
lo-cache: payload3 `chains` is a DICT keyed by thread — iterate `.items()`, not a list. Blind-spot catch:
slang#14964 [Resolution] → PR #14968 recorded ready-flip pending (weekly-list history). Board 3 parts
(107177/107179/107181); both guards OK. Pointer → tick470.
