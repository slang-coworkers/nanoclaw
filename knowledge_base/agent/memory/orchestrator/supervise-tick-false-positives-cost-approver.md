---
type: runbook
description: /supervise-issues false-positive shapes around COST notices (needs_cost_notice re-arms, stopped fixer/reviewer targets) and the PAUSED-APPROVER cohort (state flap, gate escalate wave). Split from supervise-tick-false-positives.md 2026-12-10.
---

# False positives: cost notices & the paused-approver cohort

Parent: [[orchestrator/supervise-tick-false-positives.md]]. Verify the row, record the disposition in
`disp-overrides.json`, re-scan.

| Shape | Detector | Disposition |
|---|---|---|
| `needs_cost_notice` on a chain a maintainer superseded (their own PR closed ours), where the stopped fixer re-tripped only because Main misrouted a hand-off to it (#13107, tick 322) | escalation row is new `pending`, but the chain's newest `out` says "our side is done" and a fresh session did the post | don't post; board it as "operator: Stop <sid> (moot)" |
| Operator presses **Continue** (not the Stop the board asked for) on a fixer whose chain is superseded and whose newest `out` says a one-off post was "blocked, run it in a session with budget" — another session already posted it (#14204, tick 323) | `ncl cost-cap status --session` shows `decision: continue`; the post exists on GitHub | not a flag, but a duplicate-post risk on its next wake: send one pinned stand-down naming the existing comment URL |
| `needs_cost_notice` re-armed by a PR merge or a moved activity stamp | `ncl cost-cap escalations --group <folder>` shows the **same** `pending` `cst-…` row and state has a live `costNoticeUrl` (#13555 twice) | don't re-post |
| The **paused-approver cohort state flap** (ticks 457–458): ~21 chains whose only pending step is an approver verdict (both approvers operator-paused) flip `awaiting_human ↔ awaiting_us` on the pull clock alone, producing ~21 phantom 🔼 rows per tick and inflating the `awaiting_us` summary count by exactly the cohort size | every flagged row's last outbound is the 2026-11-16 provider-outage "Sorry, something went wrong" notice and `notes.json` carries the tick-457 text "no real change … approver operator-paused … nothing to nudge"; `nudgedAt` ~19:03Z same-second batch = the provider-failure retry probe | bookkeeping-only: keep them out of `real-updates.json`, demote the carried 🔼 note to •, no nudge, no escalation — the blocker is the operator's approver-unpause decision, not the chain |
| The same cohort as a gate **escalate** wave (tick 466): the hourly gate woke on 21 `escalate` flags — every one a paused-approver chain. Root cause: the gate pull's step-1 `ncl groups list --json 2>/dev/null` failed SILENTLY under ncl congestion → empty `folder_by_group` → `group_folder=""` on every session → scan.py `is_read_only_role_only` fails closed → the whole cohort leaves the read-only-role park and escalates at once (20:00 summary `awaiting_us` 71 vs 40 with folders, same cache; the gate pull report listed `slang/slang` unreachable that hour) | gate-flagged set == the known bounce-log/pause-queue cohort byte-for-byte; the tick's full pull (folders intact) parks all 21 `read-only-role`; a rebuilt gate payload + same scan.py reproduces the park | `advisory:paused-approver — …` disposition per chain (recorded tick 466 for all 21): the HUMAN_OWNED park precedes the read-only check and needs NO folder map, so even a folder-less gate payload now parks them. Durable fix (fail-loud/retry the groups call in pull-universe.sh step 1) is registry-side → operator |
| The same cohort as an **escalate** wave from a **scan.py version divergence** (tick 470, 12-10): the skill's scan.py (failed-turn check added ~12-09) now outranks the human-owned advisory park, promoting all 21 paused-approver chains (dead since the 11-16 06:47Z fleet failure) to `escalate`; the tick-side tickNNN/scan.py copies are the OLD logic and still park them | escalate-list.json jumps 23→44 in one tick with the whole cohort flagged at once | escalate ONCE as a single dashboard question naming the divergence (tick 470: timed out, operator offline; `escalatedAt` set on all 21); the durable fix (re-sync tick-side scan.py with the skill copy) is operator-held |

**Cost-notice target** is the PR the stopped reviewer was reviewing, which can differ from the chain's own PR (the
#13489 chain's PR is #13502, but its reviewer was on #13514). Read the stopped session's newest inbound
`[Fix Review Request]` to find it. A stopped **fixer** works the same way: post on the PR whose verdict sits unprocessed
in its newest inbound (tick 315: the #13685 chain's PR is #13700, but fixer `yiuh5a` stopped holding #14081's R2
`[Review Verdict]`).
