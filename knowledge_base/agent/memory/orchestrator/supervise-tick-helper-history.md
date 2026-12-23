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
[[orchestrator/supervise-tick-blind-spots.md]] — not here. Ticks 405–479 (11-25 → 12-10) are compressed to the
digests below (done 12-11); ticks 483+ remain per-tick entries. The move-verbatim-to-archive convention is
**retired** (the ~8 KB [[orchestrator/supervise-tick-history-archive.md]] cannot absorb a block without crossing
the same cap). When this file regrows, compress the oldest sections the same way; a detail survives only if it is
in no runbook / false-positives / pitfalls / blind-spots page — per-chain dispositions live in the chain records.

**⚠️ CORRECTION 2026-12-11 (operator order) — every "phantom gate flag" reading below is WRONG.** Ticks 456–482
recorded the hourly gate's nudge flags as false/phantom ("pre-botbind phantom shape", "Nth phantom tick",
"gate-vs-full-scan pattern"). In fact the flags were REAL: the gate's pull (`.supervise-gate/last/payload.json`)
showed a failed turn (the 2026-11-16 provider-failure outbound) on 10 of the 12 flagged chains, and the tick's
private `lo-cache.json` carried old last-outbound values forward, so those failures never reached the tick's
payload and its scan read action=none. The defect was the tick's private pull — now retired; the tick pulls
through the gate cache (runbook step 2). The chains' parked dispositions (read-only-role / human-owned:advisory /
pr-open) still stand. NOT corrected: the tick-466 escalate-wave root cause (silent `ncl groups list` failure →
empty folder map → fail-closed escalate) and the tick-470 scan.py-divergence escalate wave — both had their own
measured evidence and stand.

Stable facts (kept here so the compressed entries can drop them):

- **Dead ticks are harmless** (406/408/413/417/419–421/423/424): a tick whose session ended
  without bookkeeping still saved `_meta.tick` correctly and the next tick copies its
  helpers forward directly. Never "repair" the gap; the next entry notes it.
- **cost_stopped 14589 is closed** (human Stop 11-18). moved.py's recurring
  "running/last_active" rows on it are delivery-attempt artifacts, not activity;
  `needs_cost_notice` stays false.
- **A tick that sends a nudge MUST stamp nudgedAt (or record a disposition) the same
  tick** — an unstamped nudge re-trips the gate every hour (tick-430/431, 12-03).

## Ticks 405–456 digest (11-25 → 12-09, compressed 12-11)

Everything per-chain (nudge/disposition outcomes, archives, merges) lives in the chain records, and every
pipeline gotcha these ticks hit was promoted at the time to the page the old entry named
([[orchestrator/tick-pitfalls/pull-cache.md]], [[orchestrator/tick-pitfalls/state-merge.md]],
[[orchestrator/tick-pitfalls/plumbing.md]], [[orchestrator/tick-pitfalls/worktree-gc.md]],
[[orchestrator/supervise-tick-false-positives-own-filings.md]],
[[orchestrator/supervise-tick-false-positives-timing.md]], the blind-spots page, runbook steps 1/2/7) — those
lines were dropped here. What survives is only what no other page holds:

- **Bot-filed infra issue + small harness fix → file the PR, don't wait for a maintainer tiebreak** (tick 409
  postmortem).
- **Gate-no-PR shape**: a nudge flag on a chain whose gate has no PR reads as `awaiting_human`, not a nudge
  (tick 416, #14005/#12014).
- **`gh pr list --json …,autoMergeRequest` GraphQL 502s are a recurring slang flake; REST stays up** — the
  standing AM-sweep/auto-merge workaround is the REST / paginated `gh api graphql` fallback (ticks
  418/451/457/476). When paginating `gh api graphql` by hand, a fabricated `after:` cursor silently
  re-returns page 1 (tick 476 saw #10769 twice) — always feed `pageInfo.endCursor`. **Tick 514 (12-20): the
  list path returned a false-empty for ALL 5 known-armed PRs with NO 502s all tick** — the 502 framing is too
  narrow; the field is simply unreliable on the list path. Never trust a bare `[]`; verify the known-armed
  set directly with per-PR REST reads every tick.
- **A supervisor nudge cannot reach a main-group session** — two Main dispatch sessions provider-failed BEFORE
  routing (14917/14924), so the tick completed the dispatches itself: the dispatch IS the nudge for that shape
  (tick 450).
- **`ncl sessions messages --reverse` lists newest first — take the FIRST regex match** (`m[-1]` grabs the
  OLDEST); used to verify each row's real newest outbound (tick 452). Provider-failure probes sent into paused
  approver groups sit in the queue file — the queue IS the real re-dispatch mechanism.
- **A never-expiring `advisory:` provider-recovery hold parked a same-day-fixable regression** — such holds
  should carry an R11 re-check (tick 456 postmortem, #14896).
- Yield-gate deadlock (~18→177 waiting on falcor-build-approval-gate, 12-02) held slang BEHIND refreshes for
  two ticks and **cleared on its own (177→17, tick 428)** — a held refresh needs a re-check next tick, not a
  standing hold.

## Ticks 453–479 digest (12-08 → 12-10, compressed 12-11)

Every gate-nudge reading these ticks recorded ("pre-botbind phantom", "Nth phantom tick", "gate-vs-full-scan
pattern") was **WRONG and is retracted by the 2026-12-11 correction banner above** — the flags were real
failed-turn outbounds that the retired lo-cache pull hid. The two readings that were NOT retracted stand on
their own measured evidence and live on [[orchestrator/supervise-tick-false-positives-cost-approver.md]]:

- **Tick 466 escalate wave**: the gate pull's `ncl groups list` failed silently → empty folder map →
  fail-closed `is_read_only_role_only` → all 21 paused-approver chains escalated at once.
- **Tick 470 scan.py divergence**: the skill's scan.py failed-turn check outranks the human-owned advisory
  park; tick-side copied scan.py copies were the old logic. Foreshadow of the tick-484 stale-scan.py defect
  below.

Every pipeline gotcha these ticks hit was promoted at the time: `--limit 10000` truncation LIVE (461) and
`prev-la-blind.json` / `prev-sessions2.json` copy-list adds → runbook steps 1/2; sibling Main mid-tick
`supervisor-state.json` writes → [[orchestrator/tick-pitfalls/state-merge.md]]; botprs.py stdout-clobber
recurrences (453/469/479) and the empty-disp-overrides variant → [[orchestrator/tick-pitfalls/plumbing.md]];
paste defect → runbook step 7; DEAD rl5xx verdict recovery → blind-spots-dead-turns shape 18. Per-chain
outcomes (archives, maintainer supersessions, #14981 auto-merge disarmed, #12587/#12602 overlap flag) live in
the chain records; GC disk-trend readings moved to [[orchestrator/disk-pressure-2026-12.md]].
## Ticks 483–504 digest (12-11 → 12-17, compressed 12-18)

Every pipeline gotcha these ticks hit was promoted at the time: the stale-inherited scan.py defect and the
registry-copy rule → runbook step 2 (tick 484); the fresh-cron-container 3-row `ncl sessions list` warm-up →
[[orchestrator/tick-pitfalls/plumbing.md]]; the bgall payload5/scan-out3 ordering (applies to ci.py too, tick 504
recurrence) → [[orchestrator/tick-pitfalls/plumbing.md]] (tick 345/469/492); the pkill self-match kill rule (tick
502) and the `since=` ISO-string vs getmtime TypeError + `since_ts` fix (tick 504) →
[[orchestrator/tick-pitfalls/plumbing.md]]; the GraphQL 502 REST fallback (tick 492) →
[[orchestrator/tick-pitfalls/github-api.md]]. What survives is only what no other page holds:

- **The paused-approver nudge-escalation arc is CLOSED (ticks 483–485):** the two timed-out ask_user_question
  escalations ("withhold+queue vs send-into-paused vs patch scan.py") are moot — the registry scan.py now classifies
  the 10 bounce rows `non_nudge_reason: paused-group` on its own; full shape on
  [[orchestrator/supervise-tick-false-positives-cost-approver.md]]. The one non-paused flag (#13383, an
  Orchestrator-group failed turn) took the normal failed-turn limb: nudge pinned with `target_session_id` +
  `thread_id`, landed clean — the first proof the failed-turn nudge path works end-to-end.
- **Own-Terminal filings disposition `advisory:filed-only` same-tick** (#15063 via the PR #12602 review chain,
  #15064 via the TOT-regression chain, both ticks 485-adjacent) — same shape as #14541; without the disposition the
  fresh-dispatch row soft-nudges next tick. Token shapes:
  [[orchestrator/supervise-tick-false-positives-disposition-tokens.md]].
- **Do NOT CI-nudge a decision-parked chain** (tick 492: slangpy#1260 `advisory:awaiting-pickup` — the fixer parked
  it 12-11 by explicit decision; a BEHIND head is not an owed refresh). A maintainer-to-maintainer signal flag
  (#14984, ticks 491–492) processed by the owning triager within 1 min reads `advisory:maintainer-driving` →
  must_nudge 1→0, sent 0 == must 0, clean.
- **Bot-fix chains silent past their own build ETAs get a genuine nudge** (tick 504: #14468, #9148 both flagged,
  nudged 22:04Z, landing verified — sent == must == 2). New bot draft PRs with an active fixer owe nothing
  (tick 504: #15277).
- **A never-expiring `advisory:` provider-recovery hold** recurs as a shape worth an R11 re-check (tick 483 arc);
  the demotion-slice `v[1][2:]` after a 1-codepoint emoji + space prefix is confirmed safe (tick 502).
- Cost-stopped #14589 stays closed (human Stop 11-18); its moved.py rows are delivery-attempt artifacts,
  `needs_cost_notice` false — do not re-post. Dead eval-slang-fixer bedrock sessions are non-prod, eval-runner owns
  them. GC disk trend moved to [[orchestrator/disk-pressure-2026-12.md]].
- **Tick 507 (12-18): hand-typed notes.json/real-updates.json keys dropped the `/slang/` repo segment on 2 of 4
  non-`shader-slang/slang` chains (`gh-issue-shader-slangpy-1223`, `gh-issue-shader-slang-vscode-extension-77`), so
  board274 silently demoted 2 genuine 🔼 rows to `•` and collapsed them — the notes/real-updates entries simply
  never matched.** Same defect class as the 2026-08-07 composed-dispatch key. Fix applied in-tick: validate every
  hand-written key against `scan-out3` row threads before rendering (assert `key in {r['thread'] for r in rows}`,
  drop what fails, re-add from the scanned thread verbatim). Rule for future ticks: never type a `gh-issue-` key
  outside a repo's own prefix — copy it from the scan output or assert it.

- **Tick 516 (2026-12-20 12:00Z):** auto-merge sweep pitfall generalized — the REST **list** endpoint (`pulls?state=open` → `auto_merge`) returns a **false-empty** exactly like GraphQL's `autoMergeRequest` field (tick 380/514): the field is only populated on the single-PR **detail** endpoint. Tick 516's list sweep read as "0 armed anywhere" while all 5 known-armed PRs (#12536/#10769/#12089/#13542 slang, #934 slangpy) were still armed — always verify the known-armed set individually. Also: the auto-merge `gh pr list` call hit repeated GraphQL 502s this tick; REST detail reads worked throughout. Sent-paste defect recurred (self-caught): part-2 send had a hand-mangled URL on the slang#11225 row (slangpy repo for a shader-slang/slang PR) — correction note 143559 sent; the byte-for-byte rule exists for exactly this.

## Tick 518 (2026-12-20 19:00Z)

- **Tick 517's "auto-merge arms all 5 cancelled" reading was WRONG** — per-PR REST detail reads this tick show all 5 known-armed PRs (slang #12536/#10769/#12089 dirty, #13542 behind, slangpy #934 dirty) still `auto_merge`-armed and open. Either they were re-armed within 3 h or 517 misread; the detail endpoint is the trusted source either way. Recurrence of the tick-514/516 lesson: never report an arm change without the per-PR detail read quoted.
- **Tick 517 sent its #15356 nudge but never stamped `nudgedAt`** — recurrence of the tick-430/431 rule ("a tick that sends a nudge MUST stamp nudgedAt the same tick"). Harmless here only because csyonghe's 17:32:58Z follow-up was new material the gate would flag anyway; had nothing changed, the gate would have re-flagged the chain every hour on the unstamped nudge. Stamp it in the same tick as the send, every time.
- The nudge itself worked in seconds: reviewer replied "round 3 starting now" 15 s after the 19:02Z nudge landed (moved.py caught it).

## tick 521 (12-21 04:00Z)

Gate flagged #10232 nudge but the tick scan read action=none — the inverse of the 456–482 shape: the GATE's
cache entry was stale (payload still carried the old CLOSED PR #14332, pre-dating the 12-20 re-filed draft
#15335), and the tick's fresh pull refetched the chain (one of the 2 "changed on GitHub") before scanning.
Resolution recipe when tick scan ≠ gate flag: diff `.supervise-gate/last/payload.json` vs `tickNNN/payload3.json`
on that chain's key (here only `pr` differed), then live-verify with `gh pr view` — if the tick's field is the
fresh one, the flag is discharged by evidence (no nudge, no disposition; the pull already refreshed the shared
cache so the gate will not re-flag). Recorded in state `_meta.note` for 521.

## tick 528 (12-22 04:00Z)

- **Near-miss, wrong carry dir:** built the tick dir from `tick489/` before noticing dir numbers ≠ tracker
  numbers — `tick489/` is the 12-14 recovery tick (tracker tick 489), while the real previous tick was
  `tick527/` (tracker Tick 527, 22:00Z). Symptoms of the wrong base: stale escalate-list (44 legacy entries
  vs tick 527's CLEARED list), 624-entry notes vs 712, different scan.py. Fix: `mv tick490 tick528`, re-copy
  carry files + helpers from `tick527/`, reset `since=` (killed/budget/rl429 now a string
  `since='2026-12-21T22:00:00Z'`) to the previous tick's start, re-run prfix→scan with the fresh payload.
  Rule confirmed: "latest tick dir" = highest-numbered dir matching the tracker's last `## Tick`, verified by
  `ls -dt tick* | head`, not the runbook's stale "latest:" pointer (said tick483) — update that pointer each
  tick or read the dir listing.
- Escalation #15356 verified real and presented on the board: the 24h-stuck flag crossed at ~03:04Z, but the
  ball is only "ours" for round-5 nit verification, which the operator's human-PR review pause (12-21 07:39Z)
  forbids — so the escalate is an operator decision (resume vs park), not a nudge. Not dispositioned; left in
  escalate-list.json for bolding until resolved. The author-answered pause chains #13707/#14147/#14170 ride
  the same pause note in their Next cells.
- tick527's run had already cleared the 44-chain legacy standing-escalation list (escalate-list.json = []),
  so tick 528's escalate-list = just the newly flagged #15356.
