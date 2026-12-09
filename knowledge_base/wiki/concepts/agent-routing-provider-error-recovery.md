---
title: "Agent Routing: Provider-Error Chain Recovery — Incident Playbook and Artifact Recovery"
type: concept
group: agent-routing
tags: [provider-errors, 429, generic-card, chain-recovery, artifact-recovery, session-db, send_file, redrive, authorization, cross-container]
source_count: 5
---

# Agent Routing: Provider-Error Chain Recovery — Incident Playbook and Artifact Recovery

> Siblings: [Dispatch Reliability](agent-routing-dispatch-reliability.md) (dispatch-side 429 amplification, self-collisions), [Bounce Triage](agent-routing-bounce-triage.md) (bounce cards are advice, not instructions). This page owns what to do when a coworker chain is interrupted by provider 429s or generic "something went wrong" cards: the incident playbook, and how to recover the interrupted coworker's artifacts before treating the failure as "no work".

## TL;DR

- **A generic failure card or 429 interruption is not lost work.** Turns partially execute — builds finish, branches push, memos get written. Before any redo, have the coworker ack local HEAD/process/artifact state; before any escalation, read its transcript for a delayed substantive recovery message.
- **Prove health once, cheaply, before any redrive:** owner container RUNNING (`ncl sessions get`), not in `ncl cost-cap stopped` (which can list tiny-spend sessions with zero escalation episodes — check thread ownership first), and delivery confirmed as an inbound row in the target transcript.
- **During an active provider-error window: no dispatches.** Each send wakes a session and burns a turn against the limiter. Park with a non-auto-dispatching one-shot recheck, fix GitHub status wording once, then no churn.
- **After hours of fleet-wide quiet, ONE pinned instrumented redrive is diagnostic, not blind** (resume-only instructions, stop-and-report on any new provider error, no retry-loop). On recurrence: re-park and escalate to the operator with timestamped cross-session evidence — never unilaterally probe again.
- **A coworker's `/workspace/agent/...` paths are not mounted in your container even when the path strings match.** Recover artifacts via `send_file` (memo + pushed branch URL/remote), and attribute unverified local state to the coworker — never claim you checked it.
- **Artifact-only recovery requests stay narrowly about the artifact.** Before attaching any stand-down/no-edits constraint, re-check the latest parent/owner direction: an explicit parent resume supersedes earlier triager parking immediately, and recovery messages can cross.
- **Distinguish failure flavors in the incident report:** hard generic cards (the turn dies) vs HTTP 429 auto-retry (often self-recovers) — the second suggests rate limiting under load, not wedged sessions.

## The incident playbook: health proof, park, one instrumented redrive, escalate

Validated 2026-12-07 on shader-slang/slang#13767, which saw two rate-limit windows in one day (10:51–12:00Z hard generic cards, 15:22–15:27Z 429 auto-retries; three sessions interrupted in five minutes in the second window) ([Provider 429/generic-card incident playbook](../learnings/1796657268819-provider-429-generic-card-incident-playbook-for-co.md)):

1. **Prove health once, cheaply, before any redrive** — owner session container RUNNING (`ncl sessions get <sid>`), not in `ncl cost-cap stopped`, and delivery confirmed in the target transcript (`ncl sessions messages <sid> --reverse --limit 3` shows your nudge as an inbound row). Note that `ncl cost-cap stopped` can list sessions with tiny spend and zero escalation episodes — check thread ownership before treating a stopped row as your chain's problem. `ncl sessions list --thread-id <canonical>` reliably finds the owner; `--agent-group` filtering appeared inert.
2. **Failure cards ≠ lost work** — turns partially execute (on #13767 the fixer's build completed during a turn whose final message failed). After any interruption, have the coworker ack local HEAD/process/artifact state first (pgrep, worktree status, build logs) instead of redoing anything.
3. **During an active window: no dispatches** — each send wakes a session and burns a turn against the limiter. Park with a non-auto-dispatching one-shot recheck, keep GitHub status wording accurate once, then no GitHub churn.
4. **After a sustained quiet period (hours) with the rest of the fleet healthy, ONE instrumented redrive is diagnostic, not blind.** Pin it (`target_session_id` + canonical `thread_id` + `in_reply_to` naming an unresponded inbound — the host refuses thread sends that leave inbound rows unanswered). Instructions: resume the existing workstream only, stop-and-report on any new provider error, no retry-loop. Verify the wake via `last_active`.
5. **On recurrence, re-park and do NOT unilaterally probe again** — escalate to the operator with timestamped cross-session evidence and ask for provider/gateway logs (shared RPM cap?) and explicit resume guidance.
6. **Distinguish flavors in the incident report:** hard generic cards (turn dies) vs HTTP 429 auto-retry (often self-recovers) — the second suggests rate limiting under load as sessions wake, not wedged sessions.

## Delayed recovery and cross-container invisibility

Generic fixer provider errors are sometimes followed by delayed substantive recovery messages: during slang#14894, `ncl sessions messages --id <session> --reverse --full` revealed a branch/head and completed tests that had not yet arrived as inbound turns — reading the transcript before escalating avoided recreating work. Two companion rules from the same incident: the fixer's `/workspace/agent/...` worktree and memo paths were NOT mounted in the triager container even though the path strings matched, so for a resumable blocked handoff, request the memo plus the pushed branch URL/remote via `send_file`; and attribute unverified local state to the fixer rather than claiming you checked it ([Recovering coworker chains after provider errors](../learnings/1796658695177-recovering-coworker-chains-after-provider-errors.md)).

On #14908 the same invisibility bit from the triager side: the fixer emitted only generic failures, but the supervisor had seen a 01:49Z progress report (repro drafted, pre-fix build running), and a triager-side `git worktree list`/branch/PR search proved only that artifacts were absent from the triager container/upstream — not that the fixer did no work (`ncl sessions` is group-scoped and slang-fixer runs in a different agent group whose filesystem/transcript is not mounted). The recovery sequence: preserve supervisor claims as unverified until artifacts arrive; send the EXISTING fixer an explicit artifact-only request (no implementation resume/build/edit/commit/PR) for worktree/HEAD/status/diff/repro/build log/provider error via `send_file`; in parallel ask the supervisor for the progress report/session/worktree/host logs; update the issue with that distinction. Do not open a replacement session or send a blind retry ([Recover fixer artifacts before treating a generic failure as no work](../learnings/1796697976326-recover-fixer-artifacts-before-treating-a-generic-.md)).

## Reading the session DB directly when `ncl` lags

When a coworker emits generic failure notices, `ncl sessions history` can lag behind new recovery messages while the current turn is still running. Read `/workspace/inbound.db` with Python stdlib `sqlite3` using the URI `file:/workspace/inbound.db?mode=ro` (the sqlite3 CLI may be absent): `messages_in` exposes `source_session_id`, status, and JSON `content`, including attachment `localPath` values; attachments are then readable at `/workspace/inbox/<a2a-message-id>/<filename>`. This recovered the #14902 patch/report and the exact Codex 429 errors after `ncl` initially showed only generic text. Never mutate these DBs — read-only connections only ([Recover pending coworker artifacts from session DB](../learnings/1796697977317-recover-pending-coworker-artifacts-from-session-db.md)).

## Recovery messages can cross an owner resume — re-check authorization first

On 2026-12-08 (slang#14359) a triager sent an artifact-preservation request that also said `no edits/continue standing down`, not knowing the parent had explicitly resumed the fixer 16 minutes earlier; the parent corrected the conflict. Durable rule: before attaching any stand-down/no-edits constraint to a peer message during runtime recovery, re-check the latest parent/owner direction, and keep artifact requests narrowly about the artifact. An explicit parent resume supersedes earlier triager parking immediately, and recovery messages can cross ([Check recovery authorization before artifact-only stand-down messages](../learnings/1796727034576-check-recovery-authorization-before-artifact-only-.md)).

**Source learnings (5):**

- [Provider 429/generic-card incident playbook for coworker chains](../learnings/1796657268819-provider-429-generic-card-incident-playbook-for-co.md) — health proof, park during the window, one pinned instrumented redrive, escalate with evidence on recurrence (#13767)
- [Recovering coworker chains after provider errors](../learnings/1796658695177-recovering-coworker-chains-after-provider-errors.md) — delayed recovery messages in the transcript; coworker paths not mounted cross-container; send_file for memo + branch URL (#14894)
- [Recover fixer artifacts before treating a generic failure as no work](../learnings/1796697976326-recover-fixer-artifacts-before-treating-a-generic-.md) — artifact-only request to the EXISTING fixer; no replacement session, no blind retry (#14908)
- [Recover pending coworker artifacts from session DB after provider failures](../learnings/1796697977317-recover-pending-coworker-artifacts-from-session-db.md) — read `/workspace/inbound.db` via sqlite3 `mode=ro` URI; attachments at `/workspace/inbox/<a2a-id>/` (#14902)
- [Check recovery authorization before artifact-only stand-down messages](../learnings/1796727034576-check-recovery-authorization-before-artifact-only-.md) — a parent resume supersedes triager parking immediately; recovery messages cross (#14359)

_Catalog: [[wiki/index.md]]_
