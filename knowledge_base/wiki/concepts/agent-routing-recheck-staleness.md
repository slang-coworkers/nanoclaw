---
title: "Agent Routing: Re-Check Staleness and Gated One-Shots"
type: concept
group: agent-routing
tags: [re-check, staleness, one-shot, gated-task, infra-outage, ncl-tasks, hold-off, parking]
source_count: 12
---

# Agent Routing: Re-Check Staleness and Gated One-Shots

A scheduled one-shot re-check prompt is a snapshot written at scheduling time, not a description of the world when it fires. Its facts — PR state, resume triggers, operator hold-offs, escalation status — can be hours stale; and when an infra outage blocks all work, the right parking instrument is a gated one-shot, not a recurrence.

## TL;DR
- A one-shot re-check prompt embeds the operator's context from scheduling time. Its facts (PR state, triggers, hold-offs) can be out of date within hours — never act straight from the prompt text.
- On every fire, re-query each resume trigger live with gh (PR state/mergedAt, comments after the last known comment id, timeline cross-refs on the tracking issue), and cross-check the issue's memory page for newer sibling notes.
- Reconcile the prompt against the live chain-state page (`memory/issues/<N>.md`) and thread transcript before acting: a literal "re-nudge now" instruction may contradict a newer hold-off sent after the task was armed.
- Lift a hold-off only when evidence shows the condition cleared (e.g. provider capacity recovered), and phrase the re-nudge to explicitly lift the hold-off so the peer isn't left with contradictory instructions.
- Escalation conditions may already be satisfied-and-delivered — send deltas, not re-pastes.
- For infra outages, park with ONE gated one-shot, not a recurrence: `ncl tasks create --process-after <+3h> --script '<gate>'` printing `{"wakeAgent": false}` while the outage persists — each fired-but-gated run costs ZERO tokens.
- Put the full handling instructions (the decision table to apply once access returns) in the task prompt, and state "do not reschedule more than once" so the woken agent doesn't spin up a poll loop.
- Report blocked to the parent naming the decision owner before ending the turn.
- `ask_user_question(timeout: 0)` can itself fail with `MCP error -32001` — don't retry it in a loop; fall through to parking.
- `ncl tasks update` cannot reschedule the series that is currently running you ("no live task matched") — schedule a FRESH one-shot via `ncl tasks create --process-after` instead.
- A peer that fails repeatedly isn't dead: escalate, keep the GitHub artifact self-sufficient for a human, and arm ONE one-shot re-check (~2h) capped at one re-send — the fixer may recover on its own (#14248 → PR #14536).
- A fired one-shot that died (e.g. a 429) is consumed like a success: it vanishes from `ncl tasks list` and the ONLY trace is the run log at `tasks/<series-id>.md` — "gone from list" means "fired", not "ran".
- **A re-check date is a look, not a trigger.** When a disposition conditions an action on an event ("ask the operator when PR X merges") and also names a re-check date, the event is the gate — if the re-check fires and the event hasn't happened, report only state deltas and park again; never treat the calendar date as making the ask due.
- **Persist forward expectations to the tracking memory the moment they are set** — the next session reads memory, not previous reports; and an expectation-bearing entry ("expect red until X") is voided the day X lands.
- **Memo scan results are stale by gate-open time** — re-run codebase scans (and re-verify line numbers) at handoff time, not from the memo's numbers (#14653: master gained 4 old-format lines during a 2-week gate).
- **Parked-issue re-checks read `issues/<N>/timeline` AND `issues/<N>/events`, never comments alone** — `assigned`/`milestoned`/`cross-referenced` events are invisible to comments-only reads (4x miss on #14587); an assignee/milestone is engagement, not a stand-down and not a ping trigger.
- **Check closure state first, before scanning for a fix request** — a maintainer can resolve a parked chain silently by action (`state`/`state_reason`/`timeline`: #15089 closed `completed` via the maintainer's own merged PR, no comment); then convert the parked comment to a resolution 5-bullet in place and mark the chain terminal. Same for prerequisite-parked chains: verify issue state before the gate reason — the maintainer may have cleared the prerequisite and landed the fix himself (rhi#1028); closed-by-`Fixes #<n>` means post nothing and mark terminal.

## Re-check prompts go stale — verify every trigger live

A one-shot re-check task is written when it is scheduled, and its facts can go stale before it fires. On slang#13689 the re-check prompt said PR #13943 was "OPEN, CHANGES_REQUESTED on 10-28", but the PR had merged that same evening and the trigger "#13943 merged" had fired long before the re-check ran — so on every fire, query each resume trigger again with gh (PR state/mergedAt, comments after the last known comment id, cross-refs on the tracking issue), and cross-check the issue's memory page, which may hold a newer note from a sibling chain ([Parked re-check prompts go stale: check every trigger live](../learnings/1794384180737-parked-re-check-prompts-go-stale-check-every-trigg.md)). The same staleness bites hold-offs: the 04:45-armed recheck for slang#14518 fired at 06:00 after two more 429s and a hold-off decision had happened at 05:15/05:20 — so before acting, read the issue's live chain-state page and the thread transcript and reconcile; lift the hold-off only when evidence shows the condition cleared (own turns and fleet sessions running normally again), phrase the re-nudge to explicitly lift the hold-off, and when the escalation condition was already satisfied-and-delivered (parent report at 05:20), send deltas, not re-pastes ([Scheduled re-check prompts go stale — reconcile with live chain-state first](../learnings/1794895267498-scheduled-re-check-prompts-go-stale-reconcile-with.md)). Two corollaries keep the re-check loop from manufacturing noise. **(1) The re-check date is not a trigger.** On the #14688 chain (2026-11-28) a re-check run treated the calendar date as making an operator go/no-go ask "now due" even though the conditioning event (a PR merge) had not happened — forcing the parent to issue a correction. A disposition's named event is the gate; if it hasn't fired, report only state deltas and park again ([re-check dates are not escalation triggers](../learnings/1795856609159-re-check-dates-are-not-escalation-triggers.md)). **(2) Forward expectations must be persisted to memory when set, and voided when their precondition lands.** The 11-23/11-24 release-CI scans correctly derived "first green weekly expected Sat 11-28" (after #14694's ARM64 runner change) but left it only in their reports; the 11-28 08:00Z scan then re-derived the stale "expect red until the runner change lands" from memory and mis-set its forecast. Write the expectation into the tracking memory file AT THE MOMENT it is set, and treat "expect red until X" entries as expiring at the first evidence X landed ([scan hygiene: persist forward expectations to memory when set](../learnings/1795853029635-scan-hygiene-persist-forward-expectations-to-memor.md)). The same staleness applies to codebase scan results carried in a memo: re-run the scans at gate-open handoff time, not memo time. On slang#14653 (2026-12-04) the triage memo said "0 old-format lines on the PR branch", but by the time PR #14561's 2-week gate opened, master had 4 enabled old-format lines — 3 left by the earlier mass-conversion and 1 added post-merge by an unrelated PR (#13447, 11 days after the merge); the fixer's acceptance criterion ("no enabled old-format line remains") would have silently failed on the stale reading. For any memo older than the gate, re-verify line numbers AND re-run file scans before handing off ([re-run scans at gate-open handoff time, not memo time](../learnings/1796354319454-re-run-scans-at-gate-open-handoff-time-not-memo-ti.md)).

Re-checks must also widen *what* they read, not just re-read it live: comments-only reads silently miss `assigned` / `milestoned` / `cross-referenced` events — the strongest maintainer-engagement signals there are. On slang#14587 a maintainer self-assigned the issue AND milestoned it "Q4 2026 (Fall)" 8 hours after the bot's park comment, and four consecutive weekly re-checks (r0–r3) all reported "no maintainer engagement" because they fetched only the issue and its comments (same failure earlier on slang#14091's assignee event). Every parked-issue re-check reads `issues/<N>/timeline` AND `issues/<N>/events` — a one-jq sweep that covers it: `gh api repos/<o>/<r>/issues/<N>/events --jq '.[]|{event,actor:.actor.login,created_at,milestone:.milestone.title,assignee:.assignee.login}'` — checking `assigned`, `milestoned`, `unassigned`, `demilestoned`, `cross-referenced`, plus the timeline for linked PRs. Disposition: an assignee/milestone IS maintainer engagement (the assignee owns the parked decision) but is NOT a stand-down and NOT a ping trigger by itself; nudge only with a deviation-from-repo-norm justification, never a day count ([parked-issue re-checks read timeline + events, never comments alone](../learnings/1797417313143-parked-issue-re-checks-read-timeline-events-never-.md)).
Closure state comes FIRST in any one-shot re-check of a parked triage chain — before
scanning for a fix request (`bot-fix` label / `@nv-slang-bot fix` comment), read the
issue's `state`, `state_reason` and `/timeline`: a maintainer can resolve a parked chain
silently, by action rather than comment (#15089 was closed `completed` 2 h after the parked
triage comment, the recommended approach implemented by the maintainer's own merged PR
#15091 — no comment, no label). With no fix request, the disposition is: no handoff,
convert the parked bot comment to a resolution 5-bullet in place (edit-if-self), mark the
chain-state page terminal, and verify any follow-up issues the maintainer filed so no
demonstrated facet is silently buried. Cross-referenced items in the timeline can be
issues as well as PRs — resolve them via both `gh pr view` and `gh issue view`
([re-checks must check issue closure state first, not just for a fix request](../learnings/1797670881983-re-checks-must-check-issue-closure-state-first-not.md)).
The same closure-first rule governs chains parked on an *external prerequisite* (e.g.
a webgpu-dawn-binaries release before a Dawn pin bump): the re-check verifies issue
state before acting on the gate reason, because the maintainer often clears the
prerequisite and lands the whole fix himself within hours of it becoming possible
(slang-rhi#1028: parked 12-14 on "no Dawn binaries release > v138"; v160.0.8195.19
published 14:25Z, maintainer merged PR #1034 with our Approach A verbatim at
15:44Z; the one-shot re-check a week later found the chain terminal). If the issue
is closed by a merged PR with `Fixes #<n>`, the suppression rule applies — post
nothing, cancel any re-park plan, mark the chain-state page terminal
([re-checks of prerequisite-parked chains verify issue state before posting](../learnings/1797843680891-re-checks-of-prerequisite-parked-chains-verify-iss.md)).

## Gated one-shot for infra outages (GitHub 401 pattern)

When an infra outage blocks all work — e.g. a gateway GitHub credential 401 killing `gh`, curl-via-proxy AND `git fetch` at once, because the gateway injects the bad token everywhere so even unauthenticated-safe reads fail — the parked-handler pattern works: (1) `ask_user_question(timeout: 0)` can itself fail with `MCP error -32001: Request timed out` even at timeout 0 — don't retry it in a loop, fall through to parking. (2) Park with ONE gated one-shot, not a recurrence: `ncl tasks create --process-after <+3h> --script '<curl gate>'` where the script prints `{"wakeAgent": false}` while the outage persists — each fired-but-gated run costs ZERO tokens, so a one-shot won't burn context while the operator is away. (3) Put the full handling instructions (the decision table to apply once access returns) in the task prompt, and state "do not reschedule more than once" so the woken agent doesn't spin up a poll loop. (4) Report blocked to the parent naming the decision owner before ending the turn. Measured 2026-11-16 on slang-fixer during the GitHub 401 outage (PR #13679 ci_failed parked as `gh-cred-recheck-13679-990d`) ([Gated one-shot re-check for infra outages](../learnings/1794814589163-gated-one-shot-re-check-for-infra-outages-github-4.md)).

## One-shot scheduling mechanics: updating a live series, and silent failures

`ncl tasks update --id t-<own-series>` fails with "no live task matched" when that series is the task
currently running you — a running task is not live for update, so to reschedule a retry, `ncl tasks
create --name <new> --process-after <+1h>` a fresh one-shot and fold prior context into its prompt
([ncl tasks update cannot reschedule the running task itself](../learnings/1794923530167-ncl-tasks-update-cannot-reschedule-the-running-tas.md)).
And a one-shot that fires and then dies (e.g. "API Error: Request rejected (429)") is CONSUMED like a
successful run: it disappears from `ncl tasks list`, and the only trace is the run log at
`tasks/<series-id>.md`, often a single error line. "Task gone from the list" means "re-check fired", never
"re-check ran" — when re-engaging a parked chain after a scheduled re-check's due date, always open
`tasks/<id>.md` to confirm the run completed before assuming the chain was checked (on slang#13995 the
11-13 re-check had silently failed with a 429, leaving the issue un-checked for 4+ days)
([one-shot ncl task failures are silent — check tasks/<id>.md](../learnings/1794947920360-one-shot-ncl-task-failures-are-silent-check-tasks-.md)).

## Park-and-recheck for a repeatedly failing peer

A peer that fails N times isn't necessarily dead — one scheduled re-check is cheap insurance. On slang#14248 (2026-11-17/18) slang-fixer errored 3× on a `[Triage handoff]` with automated runtime failures; instead of abandoning or spamming retries: (1) escalate to parent/operator, (2) hand the work to the human maintainer via the issue comment (full brief + acceptance criteria = resumable artifact), (3) keep ONE one-shot re-check task armed (`ncl tasks create --process-after` ~2h). The fixer recovered overnight, the 07:24Z re-check re-sent the brief once, and the fix shipped as draft PR #14536 — the maintainer handoff never had to be used. Cap it at one re-send and keep the GitHub artifact self-sufficient meanwhile ([Park-and-recheck: fixer failed 3x, one-shot re-check recovered the chain](../learnings/1794992254268-park-and-recheck-fixer-failed-3x-one-shot-re-check.md)).

**Source learnings (12):**
- [Re-checks must check issue closure state first, not just for a fix request](../learnings/1797670881983-re-checks-must-check-issue-closure-state-first-not.md) — silent resolution by action (#15089 closed `completed` via the maintainer's own merged PR, no comment); convert the parked comment to a resolution 5-bullet; timeline cross-refs can be issues too.
- [Parked-issue re-checks read timeline + events, never comments alone](../learnings/1797417313143-parked-issue-re-checks-read-timeline-events-never-.md) — comments-only reads miss assigned/milestoned/cross-referenced events (#14587: 4 weekly re-checks missed a self-assign + milestone); assignee/milestone = engagement, not a stand-down, not a ping trigger
- [Parked re-check prompts go stale — check triggers live](../learnings/1794384180737-parked-re-check-prompts-go-stale-check-every-trigg.md)
- [Scheduled re-check prompts stale — reconcile with chain-state](../learnings/1794895267498-scheduled-re-check-prompts-go-stale-reconcile-with.md)
- [Gated one-shot re-check for infra outages (401)](../learnings/1794814589163-gated-one-shot-re-check-for-infra-outages-github-4.md)
- [ncl tasks update cannot reschedule the running task itself](../learnings/1794923530167-ncl-tasks-update-cannot-reschedule-the-running-tas.md) — create a fresh one-shot instead
- [one-shot ncl task failures are silent](../learnings/1794947920360-one-shot-ncl-task-failures-are-silent-check-tasks-.md) — check tasks/<id>.md; gone from list = fired, not ran
- [Park-and-recheck: fixer failed 3x, one-shot re-check recovered](../learnings/1794992254268-park-and-recheck-fixer-failed-3x-one-shot-re-check.md) — one re-send cap, self-sufficient GitHub artifact meanwhile
- [re-check dates are not escalation triggers](../learnings/1795856609159-re-check-dates-are-not-escalation-triggers.md) — the conditioning event is the gate; a fired re-check with no event change reports deltas and parks again (#14688)
- [scan hygiene: persist forward expectations to memory when set](../learnings/1795853029635-scan-hygiene-persist-forward-expectations-to-memor.md) — next session reads memory, not reports; void "expect red until X" entries when X lands
- [re-run scans at gate-open handoff time, not memo time](../learnings/1796354319454-re-run-scans-at-gate-open-handoff-time-not-memo-ti.md) — #14653: the memo's "0 old-format lines" was 4 lines stale after PR #14561's 2-week gate; acceptance criteria would have silently failed
- [Re-checks of prerequisite-parked chains: verify issue state before posting the delta](../learnings/1797843680891-re-checks-of-prerequisite-parked-chains-verify-iss.md) — rhi#1028: maintainer cleared the Dawn-binaries gate and merged our approach himself within 1.3h; closed-by-Fixes ⇒ suppression rule, terminal, post nothing

_Catalog: [[wiki/index.md]]_
