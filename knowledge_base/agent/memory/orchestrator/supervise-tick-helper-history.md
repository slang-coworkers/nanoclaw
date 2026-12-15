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
  re-returns page 1 (tick 476 saw #10769 twice) — always feed `pageInfo.endCursor`.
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

## tick 483 (12-11 13:00 gate nudge tick — FIRST on the retired-lo-cache stock pull)

First tick after the operator's 12-11 pull-rule retirement: stock `pull-universe.sh` through the gate cache, 14.7 s, 0 GH API calls, 2,239 chains. The 12 gate-nudge flags are REAL in the fresh scan (must_nudge 13→12 after dispositioning #15053): 10 are the 2026-11-16 06:47Z host-redrive wave into the PAUSED approver groups + 2 fixer-silent (#12588/#12589). **Nudged 2** (fixers zqgcvr/4casyp, landed 13:09Z, containers running). **Withheld 10** per the standing no-re-send-into-paused-group order (8 with unpause-queue entries; #11225 decision recorded/moot; #13383 failed session = Main sibling superseded by its recorded disposition) → emitted [SUPERVISOR INVARIANT VIOLATION] (sent 2 != must 12) and escalated via ask_user_question — **timed out 240 s, no operator answer; recurs every tick until a standing rule is picked** (options on the card: withhold+queue / send-into-paused / patch scan.py). notes.json carries the ⚠️ WITHHELD text forward so tick 484 reuses it. #15053: triager core-team-skip Terminal → dispositioned `advisory:core-team-skip` via disp-overrides.json (apply_disp → re-scan), which correctly dropped it from must_nudge — the disposition mechanism works when no failed-turn overrides. 🆕 5 (slang#15050/#15051/#15053/#15056/#15057, all triaged same-day, relaycheck all LANDED). 🔼 3 real (12778 + 13272 disposition EXPIRED after our later activity; 14005 PR #12014 newly bound); other 80 deltas = lastState/lastActivityAt churn. Archived +0. CI 0 rebase nudges (the 2 action=nudge CI rows, #12452 ✅⤵️ and #12716 ❌recheck, are withheld-row chains with NO fixer session; #12452 human-authored). AM sweep: 2 armed, both human (slang#10769, slangpy#934 UNKNOWN). GC **258 GB (10.7%)** — 591→…→295→258, −37 GB this tick, ~1–2 ticks to the 10% docker line. rl429: 8 eval-slang-fixer bedrock-opus sessions, 7 RECOVERED + 1 DEAD (7quao6 13:17Z; non-prod, eval-runner owns); rl5xx 19 RECOVERED; blind 13 / runstop 15 benign; killed/budget 0. Cost-stopped 1 (#14589, notice already posted, needs_cost_notice=false). Tracker append + state save both asserted (tick 483). Pointer tick482 → tick483 (runbook "latest" path bumped).

## tick 484 (12-11 14:00 gate nudge tick — stale-inherited-scan.py defect found + fixed)

**DEFECT: the runbook step-2 `cp tickN-1/*.py` glob had propagated a STALE `scan.py` since the registry gained the
`last_turn_failed` check.** Tick-484's copied scan.py (md5 8b17a6…) predates `FAILED_TURN_NOTICE`; on byte-identical
payload rows it classified all 10 gate-flagged failed-turn chains `action=none` (read-only-role / pr-open /
human-owned:advisory) → tick-side `must_nudge 0` against the gate's 10. Same shape as the retired-lo-cache divergence
(gate vs tick disagreeing on the same data), different mechanism: not the pull, the SCANNER. Fix in-tick: re-copied
`scan.py` from the registry (`.agents/skills/supervise-issues/scripts/scan.py`, md5 2a5ce4…) and re-ran on payload3 →
`must_nudge 10`, matching the gate exactly. **Durable rule: `scan.py` and `worktree-gc.py` are REGISTRY scripts —
copy them fresh from `.agents/skills/supervise-issues/scripts/` every tick, never inherit from the previous tick dir**
(the runbook fast path already says they "live at" the registry path for direct invocation; the copy-glob silently
overrode that). Runbook step 2 amended.

The 10 gate flags are the same 2026-11-16 06:43–08:15Z host-redrive wave as tick 483, verified per-chain (sessions
stopped since 11-16; both approver groups still `paused=1`; queue file covers the 8 approver chains). **Nudged 0,
withheld 10** (notes.json carried the ⚠️ WITHHELD rows forward verbatim) → [SUPERVISOR INVARIANT VIOLATION]
(sent 0 != must 10) on the board + ask_user_question escalation **timed out 120 s** (tick 483's 240 s ask also timed
out). The standing-rule decision (withhold+queue / send-into-paused / patch scan.py) is STILL unresolved after two
asks; the 10 re-flag every gate run (~4 h REPRESENT_AFTER_S). 🆕 1 (slang#15060, triaged same-day, comment
7622353049, relaycheck LANDED). 🔼 3 real: #12588/#12589 tick-483 nudges LANDED (fixers running, outbounds
13:53Z/13:19Z on draft #12602) — proof the nudge path works when the target group is live; #15056 triager active.
Archived +0 (closed 1,092; _archived 1,513). CI 0 rebase nudges (only ❌/✅⤵️ action=nudge rows are withheld-wave
#12452/#12716). AM sweep: 3 armed, ALL human (slang#15058 + #15054 jkwak-work BLOCKED; slangpy#934 jhelferty-nv
UNKNOWN). GC **245 GB (~10.2%)** — 591→…→258→245, AT the 10% docker line; a sibling Main already posted the
disk-pressure alert 14:08Z (240 GB, ~19–20 h to full) — deduped, no second alert. REAP 11 / KEEP 103 / STALE-OPEN 232
/ NO-PR 11; coverage 16 ok / 3 paused, gaps 0, dormant 0. rl429 4 RECOVERED; rl5xx 25 events, 1 DEAD
(eval-slang-fixer choo4c 14:11Z; non-prod, eval-runner owns); killed/budget/blind/runstop 0; relaycheck 6 LANDED.
Cost-stopped 1 (#14589, notice not re-posted). Tracker append + state save both asserted (tick 484).

**Tick 485 (2026-12-11 17:00Z).** Registry scan.py now classifies the 10 paused-approver bounce rows
`non_nudge_reason: paused-group` → action=none (the two timed-out ask_user_question escalations of ticks 483–484 are
moot for them; they stay documented in notes.json as ⚠️ WITHHELD rows). must_nudge was 2: **slang#15063** — the gate
flag — dispositioned `advisory:filed-only` (own Terminal filing by the PR #12602 review chain; the filing session had
already reported it 15:34Z; same shape as #14541), dropping it to action=none; and **slang#13383** — failed turn 11-16
06:51Z in an **Orchestrator-group** session (not paused → paused-group exception inapplicable). Unlike ticks 483–484
(which withheld it via a notes.json override), the failed-turn limb was applied as written: nudge pinned with
target_session_id + thread_id → SENT 17:06Z, LANDED (seq 86, msg 114425; session running by 17:08Z). sent 1 ==
must_nudge 1, clean. The disposition parks the chain once the retried turn answers. Also dispositioned 🆕 #15064
`advisory:filed-only` (own Terminal filing by the 16:00Z TOT-regression chain) — without it the fresh-dispatch row
would have soft-nudged next tick. 🔼 7 real updates (12588/12589 PR #12602 pushes, 14614, 14991 resolved-elsewhere
via maintainer PR #15001, 15060, slangpy-1260, slangpy-1323); the other 30 scan deltas were awaiting_us→awaiting_human
classification flips with no activity change. GC **206 GB (8.3%) — below the 10% line**; already operator-handled this
hour (GC-gate escalation 17:07Z → sibling Main decision of record 17:09Z: force-reap of the 10 STALE-OPEN DECLINED);
remaining lever named on the board: operator-only docker reclaim. rl429 8/8 RECOVERED (7quao6, DEAD at tick 483,
recovered by 14:32Z); rl5xx 25 RECOVERED; relaycheck 7 LANDED. Tracker append + state save asserted (tick 485).

## tick 492 (12-14 20:00 gate nudge tick — bgall ordering dependency + two transport transients)

**Ordering: `ci.py`/`titles.py` read `payload5.json` + `scan-out3.json`, so those two files must exist BEFORE
`bgall.sh` launches.** When dispositions are applied by jq-edit + re-scan (Step 3) rather than by
`apply_disp.py`, payload5/scan-out3 only come into existence after the re-scan — tick 492 launched bgall right
after scan-out1 and got `ci.done=1`/`titles.done=1` (`FileNotFoundError: payload5.json`); re-running both after
`cp payload3.json payload5.json` + the jq re-scan recovered them in ~2 min. Rule: do the
`payload5 = payload3` / `scan-out3 = scan-out1` (or jq-rescanned) copies BEFORE bgall, not after.

**Transient 1:** the tick's first `ncl sessions list --limit 20000 --json` returned a well-formed envelope with
only **3 rows** (fresh-cron-container warm-up; no error); an immediate retry returned 12,013. The step-1 row-count
assert (runbook: "assert the row count is below the limit") should also assert it is ABOVE ~10k — a 3-row success
silently passes a `< 20000` check.

**Transient 2:** shader-slang/slang GraphQL `gh pr list` 502'd ×4 over ~2 min while slangpy GraphQL and all REST
reads stayed up. REST fallback for the AM sweep: `gh api repos/<o>/<r>/pulls?state=open&per_page=100` works, but
`--paginate` 401s on page 2 through OneCLI (page-2 path not covered — per the onecli-gateway rule, not an outage,
no connect link shown). Sweep completed best-effort on page 1 (0 bot-authored PRs in newest 100 open).

Tick itself: 1 gate flag (slang#14984) = maintainer-to-maintainer signal processed by the owning triager within
1 min of the webhook (same shape as tick 491's three flags) → `advisory:maintainer-driving`, must_nudge 1→0,
sent 0 == must 0. CI candidates: slangpy#1260 → `advisory:awaiting-pickup` (fixer parked 12-11 by explicit
decision — do NOT CI-nudge a decision-parked chain); slang#12728 (4-month-old, cooldown) left standing.
State save + tracker append both asserted (tick 492).
