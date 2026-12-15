---
okf_version: "0.1"
---

# Orchestrator operational reference

On-demand operational reference for Main, the admin orchestrator. Distilled from
the legacy always-injected `CLAUDE.local.md` dossier (migrated 2026-08-18) —
kept only the facts that are *not* already carried by the auto-loaded composed
spine (`/workspace/agent/CLAUDE.md`). The spine remains canonical for role,
tools, routing, and the Projects table; these pages hold the elaborations and
the one mount detail the spine omits.

## Map

- [Direct Discord reads](discord-direct-read.md) — `curl .../channels/<id>/messages -H "Authorization: Bearer onecli-managed"`; gateway injects real Discord creds from Main too. One-off thread reads need no slang-discord-support wake.
- [Finding your own session](own-session-thread-id.md) — `env | grep NANOCLAW_SESSION` gives
  your live session's thread (`NANOCLAW_SESSION_THREAD_ID`); no ncl query marks "self". The
  one-command answer when diagnosing which dead handoff bounced into YOUR session.
- [Wiki fold: per-author learnings dir emptied on purpose](wiki-fold-deleted-author-dirs.md) — when live_atoms drop and lineage exits 3: prune moot edges, strip dead cites + remnants (diff vs yesterday's KB), never restore (eval isolation 11-04)
- [Fleet disk: review-eval worktrees](fleet-disk-eval-worktrees.md) — 11-03 eval-slang-reviewer runs left ~330 GB of worktrees on the 2.5 TB shared volume. Covers how to find the writer, the GC blind spot for standalone review clones, and how one fleet-wide alert reaches several Main sessions at once (check siblings first).
- [Container mounts](mounts.md) — the mount map, incl. the `/workspace/project`
  read-only mount the spine's table omits.
- [Spawning agents: create_agent vs SDK Agent](agent-spawning.md) — companion vs
  collaborator framing; when to reach for a stateless subagent instead.
- [Interactive prompts: ask_user_question vs send_card](interactive-prompts.md) —
  which tool blocks, which returns immediately, and the card-routing caveat.
- [/supervise-issues tick runbook](supervise-tick-runbook.md) — **read first every tick**:
  stock SKILL.md pull (cached `tickNNN/pull.sh` override RETIRED per operator 2026-12-11), helper pipeline, delivery/turn discipline.
  - [False-positive shapes](supervise-tick-false-positives.md) — rows scan flags that aren't real, with disposition
    tokens; split 2026-12-10 by subtopic into
    [human-owned](supervise-tick-false-positives-human-owned.md),
    [automation-misread](supervise-tick-false-positives-automation.md),
    [own-filings](supervise-tick-false-positives-own-filings.md),
    [timing](supervise-tick-false-positives-timing.md),
    [disposition-tokens](supervise-tick-false-positives-disposition-tokens.md),
    [cost-approver](supervise-tick-false-positives-cost-approver.md).
  - [Scan blind spots](supervise-tick-blind-spots.md) — real stalls scan misreads, with detectors.
    - [Stalled / deaf owner sessions](supervise-tick-blind-spots-session-stalls.md) — shapes 1–6, 12, 17, 19.
    - [Turns killed mid-flight](supervise-tick-blind-spots-dead-turns.md) — shapes 10, 11, 13, 14, 18 (restart, gateway 422/429/5xx, overflow).
    - [GitHub state scan can't see](supervise-tick-blind-spots-github-state.md) — shapes 7, 8, 9, 15, 16, 21.
  - [Pipeline pitfalls](supervise-tick-pull-pitfalls.md) — router; pull/cache, state, CI-cell, GitHub-API and worktree-GC traps split by stage into [tick-pitfalls/](tick-pitfalls/index.md).
    - [Helper history](supervise-tick-helper-history.md) — per-tick helper changes + dispositions; new per-tick notes land here, never in the runbook's step 2 (2026-11-20 split; 11-28 split → [tick-history archive](supervise-tick-history-archive.md), ticks ~300–401; **compressed 12-02/03/06/10/11** — all recorded ticks are a few lines each, the move-verbatim-to-archive convention is retired: regrowth means compress oldest ticks in place; durable gotchas go to tick-pitfalls/ stage files, new false-positive shapes to the false-positives pages, new blind spots to the blind-spots hub).
  - [Tick-history archive](supervise-tick-history-archive.md) — frozen verbatim notes for ticks ~300–401, moved out of the live log 11-28; audit only, never appended to.
  - [Degraded ticks](supervise-tick-degraded.md) — probe first; credential-401 and `ncl`-congestion procedures.
  - [Scheduler: gated-series stall (closed tick 282)](scheduler-gated-series-stall.md) — false-gate stall cleared after the 10-14 06:06Z restart; the 11 per-issue i1xxxx gates were deleted (R10 cleanup, nanoclaw PR #1948) — never re-create them.
- [Self-modification: packages & MCP servers](self-modification.md) —
  install_packages vs workspace pnpm install; add_mcp_server + the vault
  credential-placeholder flow.
- [task-hygiene CLOSED rule drops post-merge checks](task-hygiene-closed-rule-post-merge.md) — a
  re-check whose PR merged is cancelled within the hour, even if its job is post-merge.
- [Placeholder one-shot tasks fire immediately](task-one-shot-placeholder.md) — create
  with the real prompt + future time in one call; read it back before quoting the id. Also: `ncl tasks update` is a write and never a probe; read a prompt back with `ncl tasks get` (`list` truncates it).
- [Coworker timer sessions are blind to the owner](coworker-timer-session-blind-to-owner.md) - a peer's `system:tasks:*` one-shot re-reports an old answer as new; check the chain record + GitHub, reply not-actionable, never re-dispatch (#10232 11-05)
- [Fixer reports drift to Main](fixer-fix-reports-drift-to-main.md) - slang-fixer `[Fix Report]`s often land on Main, not the handing-off triager; forward to the triager (cases 10-22→10-29)
- [Bot cannot close issues](bot-issue-close-hook-blocked.md) - a hook blocks the bot's issue close, even as text in a grep. The coworker replies "ready to close" and the maintainer closes it. Never put a close step in a dispatch (#12897 11-06).
- [Re-ask cap](reask-cap-park-after-final-ask.md) - operator re-ask series get one announced final ask, then park in supervisor-state.json; never re-ask indefinitely
- [Filing verified issues](filing-verified-issues-policy.md) - reproduced+deduped shader-slang bugs are filed without operator approval; external-repo filings, scope requests and fixer fan-out are asked/reported
- [Un-draft asks → weekly list](undraft-asks-replaced-by-weekly-list.md) - no per-PR 'may #N leave draft?' asks; maintainers flip drafts themselves; one weekly list (P0/P1 excepted); holds rules + current pending-state table
  - [Un-draft weekly-list history](undraft-asks-weekly-list-history.md) - append-only dated log of list sends, carry-over dispositions and RESOLVED removals; new dated entries land here, never in the policy record (2026-11-26 split)
- [Infra-alert dedupe](infra-alert-dedupe-across-sessions.md) - parallel Main sessions re-alert the same infra event (8× disk on 11-04); grep the dashboard's last rows first, post only new facts
- [Disk-pressure incident 2026-12](disk-pressure-2026-12.md) - OPEN 12-11: shared 2.5T volume, 240→183 GB free 14:07–23:07Z (~8–10 GB/h, ETA ~12-13); attribution posted (slang-fixer 717 G + eval 294 G ≈ 1 TB; priced levers); ~25 duplicate reports absorbed; re-escalate only on the triggers in the page
- [Gate-report moratorium pattern](gate-report-moratorium-pattern.md) - hourly gate fires are fresh sessions whose task prompt beats per-group memory moratoriums; page+self-retract = ledger-only, identical refires absorbed silently; durable fix is an operator edit to the gate prompt (check moratorium BEFORE sending)
- [Grafana session-mailbox-size alert PARKED](grafana-session-mailbox-size-alert.md) - largest session DB 2.04 GB static (3 identical firings 12-09 at ~6h cadence); disk healthy (817G free); alert-tuning ask posted (msg #517709); absorb future identical refires silently, re-raise only on material growth or real disk pressure. Same page covers the **"supervisor no tick in 4h" alert** — four shapes: in-flight tick (never start a second), wedged scheduler (force `ncl tasks run` + host escalation), healthy-idle (gate log shows hourly `wake=false` — absorb silently), **skipped state save (12-12 tick 487: tracker-vs-`_meta.tick` diff is the distinguisher; repair `_meta` in place, msg #518463)**. Tuning ask (raise toward the 12h full-pass cadence) posted msg #518301
- [Compliance-check skill patch](compliance-check-fix-2026-11-16.md) - R10 author filter + R7 judge truncation fixed in a verified patch, **PARKED per re-ask cap 11-30** — 5 vacuous R10 weeks; the operator holds the tested patch, apply instructions, and both notices (11-16 delivery, 11-23 final re-flag); re-engage only on operator ask or material shape change. R1/R5/R9 zero-pass = real drift vs the unmerged upstream PR format, not a check bug
- [Optional doc tweaks from Q&A triage](optional-doc-tweaks-from-qa-triage.md) - dispatch only a genuinely missing fact (one sentence, diffed against the whole page); never promise the reporter a doc PR (#12938 closed as redundant 11-04)
- [CI babysitter deferred-rerun tuning watch](ci-babysitter-deferred-rerun-tuning.md) - deferred `--job` reruns land moot when external full-run reruns beat the fire (#14993 12-10, #15091 12-12); handling already matches the shared deferred-verdict learning — HOLD the defer-window/attempt-count tuning; operator diff only on a 3rd occurrence
