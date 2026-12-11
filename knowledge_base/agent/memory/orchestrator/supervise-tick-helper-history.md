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
[[orchestrator/supervise-tick-blind-spots.md]] — not here. Ticks 405–456 (11-25 → 12-09) are compressed to the
digest below (done 12-11); ticks 453+ remain per-tick entries. The move-verbatim-to-archive convention is
**retired** (the ~8 KB [[orchestrator/supervise-tick-history-archive.md]] cannot absorb a block without crossing
the same cap). When this file regrows, compress the oldest sections the same way; a detail survives only if it is
in no runbook / false-positives / pitfalls / blind-spots page — per-chain dispositions live in the chain records.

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
  418/451/457; the 476 entry below has the cursor gotcha).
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

9 nudge flags all false (pre-botbind phantom shape). 23 escalations re-ridden. 🆕 #14951 → filed-only. botbind bound
slangpy#1154/55/73; prfix 1 correction (#11877 → PR #12162). Pointer 457 → 460.

## tick 461

`--limit 10000` truncation hit LIVE (10,000 rows vs real 11,465) → runbook step 1; `prev-la-blind.json` added to the
step-2 copy list → runbook step 2. 10 gate nudges all false (4th phantom tick, 458–461). 3 new chains
(slang#14957/58/59, parked). Pointer 460 → 461.

## tick 464

Sibling Main sessions write `supervisor-state.json` MID-tick + notes.json can quote prior-day timestamps →
[[orchestrator/tick-pitfalls/state-merge.md]]. 9 nudges false (5th phantom). 3 real 🔼 (#13747, #14698 closed,
#14924 triage-meeting park). 🆕 #14964. Pointer 461 → 464.

## tick 466 (12-09 20:00 gate nudge+escalate tick)

Gate phantom-ESCALATE variant: 21 `escalate` flags = the whole paused-approver cohort after the gate pull's
`ncl groups list` failed silently (fail-closed `is_read_only_role_only`) →
[[orchestrator/supervise-tick-false-positives-cost-approver.md]]. Paste defect → "paste only from THIS tick's
msgN.md", runbook step 7. A "DEAD" rl5xx verdict CAN recover → blind-spots-dead-turns shape 18. 9 nudges false
(6th phantom). Archived +2 (own merges #13747/#14687). Pointer 464 → 466.

## tick 467 (12-09 21:00 gate nudge+escalate)

7th consecutive phantom tick (botbind rebound byte-identically); must_nudge 0, sent 0. 🔼 3 real (fresh bot PRs).
Archived +2 closed COMPLETED by maintainer PRs (#13486, #14958) — no learning. Pointer → tick467.

## tick 469 (12-10 00:00 gate escalate tick)

20 `escalate` flags all shown-again human-owned:advisory (known gate-vs-full-scan pattern). 🆕 #14974 appeared in the
step-6 re-list, NOT the payload — chain entry + sessions hand-journaled into payload5. botprs.py stdout-clobber 4th
recurrence + empty-disp-overrides payload5/scan-out3 variant → [[orchestrator/tick-pitfalls/plumbing.md]]. Pointer →
tick469.

## tick 470 (12-10 01:00 gate nudge tick)

1 nudge flag false (slang#14972, maintainer polling maintainer → `active:human-debate`). **NEW scan.py divergence
(live):** the skill's scan.py failed-turn check outranks the human-owned advisory park → all 21 paused-approver
chains promoted to `escalate`; tick-side scan.py copies are the OLD logic. Shape + disposition on
[[orchestrator/supervise-tick-false-positives-cost-approver.md]]; escalated as ONE dashboard question (timed out,
operator offline), escalate-list.json 23→44. runstop.py needs `prev-sessions2.json` → runbook step 2. Pointer →
tick470.

## tick 474 (12-10 07:00 gate nudge tick)

Gate's 10 nudge flags all false (shown-again set: 6 read-only-role paused-approver, 2 human-owned:advisory, 2
pr-open — the gate-incremental-vs-full-pull phantom pattern). must_nudge 0, sent 0 ✓. 23 escalations re-ridden
(byte-identical to the standing list, unchanged since tick 468); all 21 scan-`updated` rows are paused-approver
classification flips (11-16 06:47–06:51Z outage stamps) — kept out of real-updates.json, notes demoted. slang#12587
closed COMPLETED by maintainer jkwak-work's narrower #14971 (merged 02:37Z) while our broader PR #12602 stays OPEN
for #12588/#12589 — overlap flagged on those rows' Next cells; #12587 never had a bot chain (branch sibling only),
nothing to archive/postmortem. Bot PR #14981's auto-merge (armed 06:13Z at tick 473) did not hold — disarmed,
BLOCKED, reviewDecision reset. AM sweep: 7 armed, ALL human-authored. Archived +0; closed 1,474. GC 621 GB free,
gaps 0, coverage fresh. rl429/rl5xx: 3 eval-slang-reviewer one-shots 429ed 07:11–07:14Z, ALL RECOVERED. Tracker
append + state save both asserted (tick 474). Pointer tick473 → tick474.

## tick 476 (12-10 11:00 gate nudge tick)

Same phantom, 9th tick: gate's 10 nudge flags (shown-again set) all `awaiting_human`/`action=none` on the fresh
full pull; must_nudge 0, sent 0 ✓; 23 escalations byte-identical to the standing list. Two operational notes:
(1) **`gh pr list --json number,autoMergeRequest,...` 502'd 3× on shader-slang/slang mid-tick** (REST stayed up) —
worked around with direct paginated `gh api graphql`; a hand-fabricated `after:` cursor silently re-returns page 1
(same #10769 twice) — always feed `pageInfo.endCursor`. (2) board274.py `FileNotFoundError: real-updates.json` —
the step-2 copy glob omitted it though the runbook names it; wrote `[]` (0 🔼 tick) and re-rendered. Archived +1:
slang#14875 closed COMPLETED 10:26Z by jkwak-work merging his own superseder #14976 (chain already TERMINAL-dispositioned
at tick 474; state key dropped 1,254→1,253, no trigger referencing it; chain record updated, approver-queue entry
for #14976 moot). GC 591 GB free (23.8%), reclaim 3 (0 GB). rl429/rl5xx: 5+13 eval-group sessions 429ed 08:50–11:28Z,
ALL RECOVERED (eval-runner owns retries). Tracker append + state save both asserted (tick 476). Pointer tick474 → tick476.

## tick 478 (12-10 18:00 gate nudge+escalate tick)

Same phantom, 10th tick: gate's 12 nudge flags all `awaiting_human`/`action=none` on the fresh full pull (2 human-owned:advisory, 6 read-only-role paused-approver, 4 pr-open ball-human); must_nudge 0, sent 0 ✓. 23 escalations byte-identical to the standing list (spot-verified slangpy#1260 OPEN/APPROVED/BEHIND, slang#14102, slang#13028). 🆕 5 (#14984/#14985/#14987/#14988/slangpy#1323 — all triaged same-day, artifacts verified live). 🔼 1 (slangpy-samples#45, internal ack only). Archived +2: slang-rhi#954 (COMPLETED 14:13Z, "Fixed in #1007", closers empty → no postmortem per rule, no bot branch) and slangpy-samples#50 (bot PR #50 closed unmerged 15:53Z, superseded by maintainer PR #59 merged 15:44Z → postmortem learning appended; `postmortem.done` recorded on both `_archived` entries). CI cells byte-identical to tick 477 (0 rebase nudges). AM sweep: 5 armed, ALL human-authored (one transient GraphQL 502, retry clean — same flake class as tick 476's). GC 435 GB free (17.7%) — 591→511→435 GB trend across 476/477/478 flagged on the board (~1 day to the 10% docker line at the eval-driven rate). rl429/rl5xx: 7+17 eval-group 429s 14:01–18:17Z, ALL RECOVERED. blind 0 / killed 0 / budget 0 / runstop 0; relaycheck all LANDED (1 NOT-FOUND = #14984 relay announce row). Tracker append + state save both asserted (tick 478). Pointer tick477 → tick478.

## tick 479 (12-10 22:00 gate nudge+escalate tick)

Same phantom, 12th tick: gate's 12 nudge flags all `awaiting_human`/`action=none` on the fresh full pull (2 human-owned:advisory, 6 read-only-role paused-approver, 4 pr-open ball-human); must_nudge 0, sent 0 ✓. 23 escalations byte-identical to the standing list (0 new). 🆕 21 (slang#14991/#14995/#15000/#15002–#15019 — all triaged same-day, awaiting_human, relaycheck all LANDED). 🔼 0 real (slangpy#1223 delta = CI babysitter's 20:06Z sweep heartbeat on its home thread). Archived +0 (closed 1,482; _archived 1,511→1,511). CI cells ≈ 478 (⏳199/⏸️72/✅39; 0 rebase nudges). AM sweep: 2 armed, both human (slang#10769, slangpy#934, both DIRTY) — ran inline per-repo `am1-<repo>.json` + filter (tick478 left no am1.py to copy). GC 406 GB free (16.4%); trend 591→511→435→406, decline slowed to ~29 GB. rl429/rl5xx: 2 eval-slang-fixer sessions DEAD on 429 waves (21:27Z, 22:13Z) — non-prod, eval-runner owns. blind 2 benign / killed 0 / budget 0 / runstop 6 benign (completed turns). **botprs.py stdout-clobber, 5th recurrence** — `python3 botprs.py > botprs.json` truncates the file the script writes internally; run `> botprs.log` instead ([[orchestrator/tick-pitfalls/plumbing.md]]). Tracker append + state save both asserted (tick 479). Pointer tick478 → tick479.
