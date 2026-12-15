---
name: supervise-issues
license: MIT
description: Periodic supervisor for in-flight GitHub issue chains. Lists active issue sessions, computes stuck-time, nudges silent chains, checks each PR's CI and nudges the fixer to rebase master when a run is stale or behind, verifies a resumable GitHub artifact exists for every chain, and escalates blockers to the operator. Runs from one hourly `ncl tasks` cron whose zero-token gate wakes it when a chain needs a nudge or an escalation, and at least every 12 hours for the full pass.
---

# /supervise-issues — Issue chain supervisor

You are the orchestrator (or a coworker it delegated supervision to). Every tick, walk all
in-flight issue chains, find the stuck ones, and nudge or escalate. It runs from one hourly gated
task (see *Scheduling*); each tick is a fresh session.

Lookup tables, command snippets, and the rationale behind each rule live in
[reference.md](./reference.md). This file is the rules and the procedure.

## What "in-flight" means

A chain is in-flight when you hold a session whose `thread_id` is `gh-issue-<owner>/<repo>-<num>`
and the issue is still open with no merged fix. A chain is real **whether or not it produced a PR
of ours** — many resolve at triage and are then driven by an external contributor, a maintainer, a
human design debate, or a self-close. `thread_id` names the chain, not the work product: a
coworker session is reused across issues, so never infer a chain's PR (or which issue a PR fixes)
from `thread_id`. Resolve the real PR with `gh` (see reference.md → *Resolving a chain's real PR*).

## Core rules

These hold across every step below; the steps reference them by number rather than restating them.

- **R1 — Discover live every tick.** The chain universe is `ncl sessions list --limit 10000 --json`
  filtered client-side to `thread_id` starting `gh-issue-` (the default limit is 200 which silently
  truncates — `--limit 10000` is mandatory; there is **no** `--thread-prefix` flag — `ncl` silently
  ignores unknown flags and returns *all* sessions, so the prefix filter MUST happen in your pipe;
  see reference.md → *Live discovery + the scan script*), unioned with the keys in
  `supervisor-state.json`. The tracker and state JSON are the *prior snapshot* (for deltas), never
  the list of chains. Any `gh-issue-` session not already journaled is a 🆕 NEW chain to add this
  tick. Hand the per-chain payload to `scripts/scan.py` for the deterministic classification
  (NEW-set math, the by-us activity clock, ball-direction, PR↔issue resolution) — the rules that
  kept getting re-derived wrong are now tested code.
- **R2 — Dedup on keys, not prose.** "Already journaled" means a top-level or `_archived` *key*
  exists for the chain. An issue number appearing somewhere in narrative text does not count.
  Compute novelty as a set operation on keys: `NEW = {live gh-issue threads} − {top-level keys} −
  {_archived keys}`. An "awareness: session pending" note never becomes a key — re-evaluate it
  every tick and promote it the instant a session exists.
- **R3 — Every chain needs a resumable GitHub artifact, at all times.** An open PR, a comment on
  the PR, or a comment on the issue — something a human can land on and pick up from, whether the
  chain is in progress or parked. For a no-PR chain the artifact is its triage/review comment and
  its disposition rides in the `next` field (see reference.md → *No-PR chain dispositions*). A
  chain you can give neither an artifact nor a disposition is the loudest thing in your report.
- **R4 — "Activity" means activity by us.** Stuck/silent clocks measure `last_activity_by_us` (our
  outbound, our commit/push, or a bot comment/review). A human comment, maintainer review, or CI
  event *starts* our responsiveness clock; it never resets it.
- **R5 — Route by `thread_id`, never `in_reply_to`.** Set `thread_id="gh-issue-<owner>/<repo>-<num>"`
  on every nudge/dispatch and add nothing else. `in_reply_to` overrides `thread_id` and can land
  the message in a reused session for a different issue. One `send_message` per chain on its canonical
  key — never a consolidated dump from a thread-less session.
- **R6 — Closest-to-the-state authors; the supervisor enforces, never substitutes.** The coworker
  holding a verdict writes the GitHub comment for it. You verify the comment exists and nudge if it
  doesn't — you do not post it on their behalf.
- **R7 — Deliver once, `to="orchestrator-dashboard"`, verbatim from the on-disk tracker.** One
  session, one complete board, posted as the last step. Inline board first, file second. (A
  delegated supervisor uses `to="parent"`.) See reference.md → *Delivery*.
- **R8 — Never remove worktrees or builds from the supervisor session.** Every group that holds
  checkouts reclaims its own through its hourly `worktree-gc` task (`scripts/worktree-gc-run.sh`,
  zero tokens); the host gives that task to every such group and repairs it. You read the
  coverage and escalate; you do not dispatch removals, never create or edit the task, and never
  reap on the `prunable` flag your read-only mount shows.
- **R9 — Read CI yourself; nudge the fixer to rebase, never re-dispatch CI.** The orchestrator
  computes each PR-bearing chain's CI from its own container (`gh` works there) — no dependency on
  the babysitter, which keeps its own separate rerun/eviction job. Our PRs sit in draft and drive
  CI by `workflow_dispatch`, so the signal is the **latest `workflow_dispatch` run per
  `fix/issue-<num>` branch**, not the PR's auto checks. The only remedy you dispatch is
  **rebase/merge master** (re-runs CI on a stable base); you never call `gh run rerun` yourself.
  See reference.md → *CI status + rebase nudge*.
- **R10 — Never schedule a recurring task for a single issue/PR.** R1's scan and GitHub webhooks
  already cover state changes, and a per-issue cron never self-cancels — it wakes a fresh container
  forever. For a one-time future check use `--process-after` (no `--recurrence`); for a human blocker,
  escalate (R7). The only recurrences you schedule are this skill's own hourly gated task and the
  hourly `task-hygiene` gate (below).
- **R11 — A re-chase is structured and capped.** Before scheduling a one-shot re-chase/re-check
  for a parked chain, run `python3 /app/skills/supervise-issues/scripts/task-hygiene.py next
  <thread_id>` (it reserves the slot — run it only when about to schedule; reuse the name on a
  retry) and use its `name` and `prompt_prefix` verbatim (`--name rechase-<repo>-<n>-r<k>`,
  prompt opening `Re-chase gh-issue-<owner>/<repo>-<n> (r<k>):`). Exit code 3 / `allowed: false`
  means the chain has used its `MAX_RECHASES` (3) re-chases: **do not schedule another** — it is
  parked and goes into the weekly parked-chains digest. Name every other issue/PR the re-chase
  depends on as `owner/repo#n`. See *Re-chase one-shots* below.

## Procedure

### 1. Build the status table

**Use `scripts/pull-universe.sh` (preferred).** It exhaustively enumerates all `gh-issue-*` sessions
via `ncl --limit 10000`, fetches PR/comments/outbound for each chain via `gh`/`ncl`, stamps each
session's live cost-cap status from one `ncl cost-cap stopped` call (so `scan.py` can tell a session that's
merely idle apart from one deliberately `stopped` pending a human cost decision — see Step 2), filters
out closed issues (skips expensive fetches), and pipes the result directly into `scan.py`:

```bash
flock .supervise-gate/lock bash scripts/pull-universe.sh --state memory/supervisor-state.json \
  --cache-dir .supervise-gate/cache > payload.json
python3 scripts/scan.py < payload.json > scan-out.json
```

The tick pulls through the hourly gate's cache, under the gate's lock, with no time budget. The
cache refetches only what changed since the gate's last run, so the pull takes minutes, not the
full pull's hour, and the tick reads every chain from the same data the gate flagged it from. No
other pull replaces this one, whatever a memory runbook says: a pull with its own cache of last
outbounds misses a turn that failed after the cache was built, so its scan reads that chain as
waiting on a human while the gate's scan, correctly, reads it as a failed turn to nudge.

The output `scan-out.json` contains `{rows, summary, state}` — read `rows` for the board, write
`state` back to `memory/supervisor-state.json`. Keep `payload.json`: Step 3 records declined nudges
in it and scans again. Closed issues appear with minimal data (`issue_open: false`) so scan.py can
archive them; active issues get full PR/comments/outbound.
Report **total** (all chains) and **active** (open issues) counts in the board header.

**Fallback (manual assembly):** if the script fails, discover the universe live (R1) and dedup
against journal keys (R2). For each chain, resolve its real PR with `gh` and confirm the target
issue from the PR body (reference.md → *Resolving a chain's real PR*); if the PR `Fixes` a
different issue than the `thread_id` suggests, record it under the issue the PR actually fixes and
flag the mismatch. Journal no-PR chains too, with their disposition and triage-comment artifact (R3).
For PR-bearing chains, also read the CI cell (R9) and record the latest `workflow_dispatch` run id
(reference.md → *CI status + rebase nudge*). Build one row per chain:
`repo / issue / thread_id / pr / ci / last_activity_by_us / state`.

Compute a delta vs. the snapshot in `supervisor-state.json` and tag each row **🆕 NEW** /
**🔼 UPDATED** (cite what changed) / **• same**. Write fresh snapshots back at the end of the tick.

### 2. Classify each row

For each chain, compute `last_activity_by_us` (R4) and the direction of the ball, then assign a
state from the classification table (reference.md → *Classification states + thresholds*). The
discriminator that matters most: bot spoke last → `awaiting_human` (leave alone); human spoke last
and we haven't answered → `awaiting_us` (stuck now, nudge immediately, regardless of how recent the
human comment is and without waiting for any stale window). **Exception — bot-last is ambiguous:**
a fixer-owned chain with no live (OPEN/MERGED) PR and no human-owned disposition that has gone silent
is a promise we still owe, not a handoff → `awaiting_us`, nudge the fixer (reference.md → *Classification states*,
fixer-owned carve-out; root cause of slang#12002). A self-stop disposition (`stood-down` /
`closed-by-us` / `awaiting-pickup`) stops parking the chain once we act on it after it was recorded
— the row shows `disposition_expired` (reference.md → *No-PR chain dispositions*; #13073). **Bounce limb (additive):** a fixer-owned, no-PR
chain whose owning container is `stopped` with an error-class last outbound (`last_outbound_error_class`
∈ transient|unknown) has *bounced* — it will not self-recover, so it is `awaiting_us` even if the
silence clock is still fresh (the #12097 shape). **Cost-stopped (highest priority — checked before
all of the above):** a session that hit its Tier-2 cost ceiling is `cost_stopped`, never `awaiting_us`
or `silent`, regardless of who spoke last or how long it's been quiet — see Step 3 for what that
becomes on the board (a factual notice, not a nudge). `scan.py` emits the decision as `action` (`nudge`
iff `needs_nudge`, else `none`) plus an enum `non_nudge_reason` on non-nudge rows — you act on those
fields in Step 3, you do not re-derive the call.

### 2b. CI check (PR-bearing chains)

Read each PR's CI cell (R9) from the latest non-`skipped` CI run for its `fix/issue-<num>` branch
(reference.md → *CI status + rebase nudge* for the exact commands and the full cell legend):

- **⏸️ yielded** — the latest run is a `failure` whose failing job is `wait-for-human-priority`.
  This is an *intentional* yield to human-PR priority, not a real failure, and a dedicated
  `retry-yielded-bot-ci.yml` auto-reruns it. **Show it; never nudge.**
- **⏳ running** / **✅ green** — leave alone.
- **❌ stale** — the latest run is a *real* `failure` (failing job is not the yield gate) or
  `cancelled` (treated the same), **and** it is the *same run id* recorded last tick (nobody
  re-dispatched). A bad run with a newer id was already re-dispatched — do not nudge.
- **✅⤵️ BEHIND** — the run is green and settled but `mergeStateStatus=BEHIND` (main moved on).

For **❌ stale** or **✅⤵️ BEHIND**, nudge the fixer to rebase/merge master (Step 3) — a clean base
re-dispatches CI, which clears external-factor failures and makes the PR ready for review once
state changes.

### 3. Nudge

A nudge is a message back into the assigned coworker's session, not a fresh dispatch — most "silent"
cases are containers that exited mid-task and need a wake. Route by `thread_id` (R5):

```
send_message(to="<coworker>", thread_id="gh-issue-<owner>/<repo>-<num>", text="[Supervisor nudge — gh-issue-X/Y-N] No outbound for {duration}. Are you blocked? Reply: status, blocker, ETA. If your container restarted and you lost context, re-read your task memory and resume.")
```

Send every nudge with the `send_message` tool. A tick runs as a scheduled task in its own
`system:tasks:<series>` session, where `<message>` blocks in your output are not delivered.

**[MUST] Act on `scan.py`'s `action` field — it is mechanically enforced, not advisory.** Each row
carries `action: 'nudge' | 'none'`. `action` is a strict 1:1 with `needs_nudge` — there is **no
`suppress` action and no way to turn off a nudge row.** Every `action='nudge'` row gets **exactly one**
message this tick. Do **not** skip it because a coworker session exists on the thread and you narrate
the chain as "fixer dispatched" / "already assigned" / "in progress" / "queued" / "auth-blocked" —
prose is not a suppression mechanism. `scan.py` already accounts for live work (a `running` container
that acted within the working window is `fixing`/`pr_open`, `action='none'`) and for genuine human
ownership (a human-owned disposition never reaches `needs_nudge`; it surfaces as `action='none'` with
an enum `non_nudge_reason`). So a row that reaches Step 3 as `action='nudge'` has a **dead or stalled**
container or a **bounced handoff** (exited mid-task, idle-exited, killed at the ceiling, or an a2a
handoff that errored on a transient auth/provider outage — the #12097 shape, flagged via
`last_outbound_error_class`). The "dispatched"/"queued" story is exactly the stall being mistaken for
progress (the #12059 miss: a killed fixer left `awaiting_us` on the board, never woken because the
tick narrated it as dispatched; and the #12097 miss: a bounced handoff parked as "queued; self-heals"
— it does not, unless the host redrive is deployed). The board row and the nudge are not
alternatives — write the row **and** send the nudge; a dead session wakes on the inbound.

**Declining a nudge row means recording a disposition.** When you judge an `action='nudge'` row to
be waiting on a human, do not nudge it: write that verdict as the chain's disposition in the scan
input and scan again. Record the verdict nowhere else.

```bash
jq --arg t '<thread>' --arg d '<disposition>' '.chains[$t].disposition = $d' payload.json \
  > payload.tmp && mv payload.tmp payload.json
python3 scripts/scan.py < payload.json > scan-out.json
```

Write `<disposition>` as `<label>:<token> — <reason>` (tokens: reference.md → *No-PR chain
dispositions*; PR-bearing chains take the same ones). Use a human-owner token (`maintainer-driving`,
`external-pr`, `human-debate`) only when a named human is driving, for example
`advisory:maintainer-driving — draft #<pr> is assigned to <login>`; it holds until a tick replaces
it. Otherwise use a self-stop token (`awaiting-pickup`, `stood-down`): it lapses the next time we act
on the chain. The new row must read `action='none'` with `non_nudge_reason: human-owned:<token>`;
if it does not, nudge it. scan.py stamps the disposition into `state`, and `pull-universe.sh`
carries it into every later pull, the hourly gate's included. Never record a verdict in `lastState`:
scan.py rewrites it from its own classification on every run. A failed-turn row stays
`action='nudge'` whatever its disposition: nudge it, and the disposition parks the chain once the
retried turn answers.

**A provider failure is a reason to nudge, never to park.** A session whose last turn ended on a
model error (a 429 "Model capacity reached", or the "Sorry, something went wrong and I couldn't
answer" notice) gets its nudge every time scan.py flags it. Do not wait for an operator report that
capacity is back: the nudge is the probe. If the model still fails, the session fails again and the
next flag nudges it again; once it answers, the chain resumes with no human step. scan.py flags such
a chain whatever disposition a prior tick recorded (only `closed-by-us` holds it), and flags it again
only when the nudged turn fails too. The one exception is a turn that failed in a paused agent
group: the host starts no container for that group, so a nudge cannot retry it. Its row reads
`non_nudge_reason: paused-group`, the other rules classify the chain, and scan.py flags the failed
turn again once the operator unpauses the group. A memory note or learning that says to hold a
chain "until provider capacity is restored" does not apply. The gate reads such a row from the
session's outbound table, so an outbound cache carried from an earlier tick cannot clear it: check
it with `ncl sessions messages <session> --reverse --limit 1` (the first row is the newest) and nudge
when that row is the notice. When `summary.recent_failed_turns` is 5 or more, open the board with
one line, "Model failing fleet-wide: N chains failed in the last hour, first at HH:MM UTC" (from
`first_recent_failure_at`), so the operator sees one cause; the nudges still go out.

**[MUST] Fails-loudly reconciliation.** After the nudge pass, count the nudges you actually sent this
tick and compare to the last scan's `summary.must_nudge`. If `sent_nudges != must_nudge`, the tick is
**NOT clean**: emit a `[SUPERVISOR INVARIANT VIOLATION]` line naming every `action='nudge'` thread
that did not receive a nudge, and escalate via `ask_user_question`. This is the hard backstop that
makes "never suppress a nudge row" checkable instead of a request the LLM can rationalize around
(PR #901's wording alone was violated — #12097). Never report a tick as clean while
`sent_nudges < must_nudge`.

**Cost-stopped chains — a factual notice, never a nudge.** A row with `state == 'cost_stopped'` has a
session that hit its Tier-2 cost ceiling and is hard-blocked pending a human Continue/Stop decision on
the dashboard's cost-approval card (`ncl cost-cap status --session <id>` reports `stopped`). It is
deliberately never `needs_nudge` — nudging it accomplishes nothing, the container cannot process
another turn until a human acts (`container/agent-runner/src/db/session-state.ts::CostCapStatus`). This
is the **one exception to R6** ("closest-to-the-state authors; the supervisor enforces, never
substitutes"): R6 assumes the owning coworker *can* act but hasn't yet, which is false here — the
coworker is provably incapacitated, so the supervisor posts the notice itself instead of nudging a
session that cannot respond. When a row carries `needs_cost_notice: true`, post **exactly one** short,
factual comment on the chain's issue/PR — a transient for-human diagnostic, never phrased as a ping,
nobody needs to reply. `scan.py` hands you three ready-made fields on that row —
`cost_notice_folder`, `cost_notice_session`, `cost_notice_link` — interpolate them for
`<folder>`/`<session>`/`<link>` in this **verbatim** template:

```bash
# Post via `--body-file -` fed by a QUOTED heredoc (`<<'EOF'`). The body is
# multi-line markdown containing backticks, so a fragile inline double-quoted
# `--body` would mangle it — and an UNquoted heredoc would run the backticks as
# shell command substitution. Substitute the three <…> placeholders with the
# row's field values as literal text before posting; leave every backtick intact.
gh issue comment <num> --repo <owner>/<repo> --body-file - <<'EOF'
_[Supervisor] Cost-escalation diagnostic — transient status note, for the human maintainer._

This chain's coworker session reached its Tier-2 cost ceiling and is **paused pending a human cost decision** (dashboard → **Continue** to raise the ceiling, or **Stop**). It resumes automatically once decided — **no action is needed on this issue.**

- Coworker: `<folder>`
- Session: `<session>`
- Dashboard: `<link>`

_Automated note — coworkers do not act on their own supervisor comments; this will not trigger further activity._
EOF
# PR-bearing chain: post the SAME heredoc body with
#   gh pr comment <pr> --repo <owner>/<repo> --body-file -
# instead of `gh issue comment`.
```

The `<link>` deep-link is a **relative hash route** (`cost_notice_link` = `#/cw/<folder>/s/<session>`,
session mode — the parser lives at `dashboard/public/app.js`), deliberately domain-less. It is **not**
auto-clickable in GitHub, and that is by design: it keeps the internal dashboard host out of the
**public** shader-slang issue/PR comment. A maintainer who already has the dashboard open pastes it
after their own base URL.

`needs_cost_notice` is `scan.py`'s own dedup gate for this — **do not build a second one.** It is
`true` only on the tick a chain enters (or changes within) `cost_stopped`, reusing the same
`delta`/`lastState`-transition tracking already computed for the board's 🆕/🔼/• tags (R4's spirit:
one clock, not two). A chain that stays `cost_stopped` tick-to-tick with nothing else changed carries
`needs_cost_notice: false` — do **not** post again; the row still appears on the board (state
`cost_stopped`, `non_nudge_reason: 'cost-stopped'`), just without a repeated comment. If a session
later resumes (a human clicked Continue) and is re-stopped afterward, `needs_cost_notice` re-arms on
its own — `state` necessarily passes through something other than `cost_stopped` in between, so no
manual bookkeeping is needed. Never escalate a cost-stopped chain via `ask_user_question` (`escalate`
is always `false` here) — the dashboard card already carries that decision to the human; duplicating
it in chat is noise, not help.

CI rebase nudge (from Step 2b — to the fixer, keyed on the chain's thread):

```
send_message(to="<fixer>", thread_id="gh-issue-<owner>/<repo>-<num>", text="[Supervisor — CI — gh-issue-X/Y-N] PR #<pr>'s last workflow_dispatch ended <failure|cancelled> and hasn't re-run (likely external: flake/cancel/eviction). main is stable now — rebase/merge master to re-dispatch CI on a clean base. Once it goes green, mark ready for review.")
```

Don't open new threads, don't multi-cast, and don't escalate before nudging. `scan.py` does not
re-nudge a chain until something external changes (nudge cooldown); if it still needs a nudge ≥ 24 h
after its newest `nudgedAt`, the row carries `escalate: true` + `escalate_reason` — escalate via
`ask_user_question` and record `escalatedAt` (once per episode; #13073 sat 5 days after a nudge).

### 4. Closing-report rollup

If a chain's deepest tier emitted `[Resolution]`/`[Report]` more than 30 min ago but no upstream
tier rolled it up, send a peer message to the missing tier asking them to roll up. Do not roll up
on their behalf.

### 5. GitHub-comment verification

Before letting any `closing` chain drop off the table, verify its human-observability comment
exists on the originating issue/PR (reference.md → *GitHub-comment existence test*). If absent, the
chain is `closed_no_github_comment` — identify the responsible coworker (closest to the state) and
nudge them to post (R6); track the request and escalate if unmet after 2 nudges.

### 6. Output

Build the canonical 11-column board and deliver it once (R7). The board schema, the session
deep-link rule, and the collapse rules are in reference.md → *11-column board spec* and *Delivery*.
Lead the chat reply with the inline table (🆕/🔼 rows on top, `active: human-debate` never
collapsed), follow with the 5-bullet summary, then optionally attach the tracker file. Every live
chain is a full row in `reports/issue-chain-tracker.md`; collapsing happens only in chat.

### 7. Superseded-PR postmortem

Our work is superseded when a PR that is not ours closes the issue, or when our PR closes unmerged
while another PR, open or merged, names the issue. Run the postmortem once per chain. Write the
lesson from the maintainer's own words, send it to each coworker on the chain for its own memory,
retire a shared learning that misled the chain, and raise a rule that three postmortems share to the
operator. A superseded PR is never a match or a draw. Steps: reference.md → *Superseded-PR
postmortem*. Skip our own merged PRs and `not_planned` closes without a PR.

### 8. Worktree GC check

Every group that holds checkouts reclaims its own hourly (R8). Your job is the readout:

1. Read `/workspace/shared/worktree-gc/coverage.json`, the host's view of every group directory
   (most are not mounted here). Its fields and statuses are in reference.md → *Worktree GC*.
2. Put `worktree-vol: <N>GB free` (`df -BG --output=avail /workspace/extra/ephemeral`, and the
   `free_gb` the root-volume groups report), the per-group `status` counts, and the reference
   clones (count and total `size_gb`) in the rollup; name every group whose report lists
   `report_skipped` (a tree that holds work the GC cannot save) and every `residue` folder.
3. Escalate to the operator each folder in `gaps`, with its status; each entry of
   `dormant_references`, with its size and idleness (reference clones are never removed
   automatically, so only the operator can reclaim one); and the file itself when it is missing
   or the current time is past its `stale_after` (the host's coverage pass stopped).
   Below 10% free, name the operator-only docker reclaim (reference.md → *Worktree GC*).

Never dispatch removals to coworkers and never delete anything yourself.

## Scheduling

One recurring task drives the supervisor: an hourly cron whose pre-task gate,
`scripts/supervise-gate.py`, decides with zero model tokens whether a tick is needed. The gate runs
inside your container before you wake: it pulls the chain universe incrementally
(`pull-universe.sh --cache-dir`), classifies it with `scan.py`'s own `run()`, and answers
`wakeAgent: true` only when

- a chain newly needs a nudge or an escalation (`action == 'nudge'` or `escalate`) — one the gate has
  not already shown a tick;
- 12 hours have passed since the last tick (the full discovery pass), or
- three gate runs in a row could not pull (`data.degraded`).

A woken tick runs the whole procedure above, whatever the reason. `data.reasons` says why it woke
and `data.nudge` / `data.escalate` name the chains that tripped the gate; each must come out of this
tick's scan with the same action. If one does not, this tick's payload did not come from Step 1's
pull: pull again as Step 1 says. A gate flag is never a false positive because another pull reads
the chain differently; the tick nudges it or records a disposition for it (Step 3). When
`data.degraded` is set, put it in the summary's **Blocker** line. Three cost levers
keep the supervisor cheap: the gate (an hour with nothing new stuck costs no tokens), the 12-hour
full pass, and the fresh session per tick (all durable state is in `supervisor-state.json`, which is
why live rediscovery per R1 is mandatory). The rules behind the gate — the presented-flag dedup, the
cold chains, the time box — are in reference.md → *Hourly gate*.

Create the task once on the orchestrator (host shell; inside the orchestrator container drop
`--group`). An existing 12-hour task is converted in place with `ncl tasks update --id <series>`
and the same `--recurrence`, `--script` and `--prompt`, so its session and history carry over:

```bash
ncl tasks create --group <orchestrator-ag-id> --name "supervise issues" \
  --recurrence '0 * * * *' \
  --script $'# nanoclaw-task-timeout: 300\nexec python3 /app/skills/supervise-issues/scripts/supervise-gate.py --gate' \
  --prompt '/supervise-issues

The hourly supervise gate woke you: data.reasons says why. Run the full tick either way.'
```

Preview a decision with `python3 /app/skills/supervise-issues/scripts/supervise-gate.py --dry-run`
inside the orchestrator container (it refreshes the pull cache and writes nothing else). Each run
is recorded in `/workspace/agent/.supervise-gate/{last-run.json,history.log}`.

### Re-chase one-shots (`task-hygiene` gate)

Re-chases used to leak: nothing cancelled one when its issue/PR closed, and each chain scheduled
the next one forever (2026-10-15: ~110 live one-shots, chains on their 15th re-chase). The
`task-hygiene` task enforces R11 deterministically with zero model tokens. Its gate,
`scripts/task-hygiene.py`, runs hourly and:

1. Considers only allow-listed tasks — names `rechase-*` / `re-chase-*` / `recheck-*` /
   `re-check-*`, per-issue watches (`watch-<n>-*`, `i<n>-*`, `pr<n>-*`), or prompts that open with
   "Re-chase"/"Re-check". Anything shaped like a core job (supervise, OKF synthesis, worktree GC,
   nightly, KB sync, release/report, heartbeat, watchdog) is never touched.
2. Cancels (`ncl tasks cancel --id`) a task when its primary target (the first shader-slang
   ref) **and** every other shader-slang issue/PR it names are closed or merged; refs into
   other orgs are informational. Unknown GitHub state, or a target it cannot place, keeps it.
3. Gives every re-chase of a chain a durable ordinal (the `-r<k>` in its name, else first-seen
   order in `/workspace/agent/.task-hygiene/state.json`) and cancels one past `MAX_RECHASES`,
   parking the chain.
4. Writes `/workspace/agent/reports/parked-chains.md` and `.task-hygiene/{last-run.json,history.log}`
   (every cancellation is logged there), and wakes you once a week with the digest.

Create it once on the orchestrator (host shell; inside the orchestrator container drop `--group`):

```bash
ncl tasks create --group <orchestrator-ag-id> --name task-hygiene --recurrence "23 * * * *" \
  --script $'# nanoclaw-task-timeout: 300\nexec python3 /app/skills/supervise-issues/scripts/task-hygiene.py --gate' \
  --prompt 'The task-hygiene gate woke you. If data.digest is non-empty, send ONE message to="orchestrator-dashboard" headed "Parked chains (weekly)": one line per entry with thread_id, re-chase count, parked_at and prompt_head, then ask the operator per chain: close it, hand it off, or allow another round (python3 /app/skills/supervise-issues/scripts/task-hygiene.py unpark <thread_id>). If data.errors is non-empty, report them in the same message. Do not schedule any re-chase from this task.'
```

Preview first with `python3 /app/skills/supervise-issues/scripts/task-hygiene.py --dry-run`
(no cancels, no state writes). Details: reference.md → *Re-chase hygiene*.

Any custom prompt attached to the scheduled task must keep a `DISCOVER` step (live `ncl sessions
list`, per R1) *ahead* of any "refresh from tracker" step, and must scope the tracker to "prior
snapshot for deltas," never "the list of chains."

## State

One canonical path: `/workspace/agent/memory/supervisor-state.json`. Do not write a second copy at
the workspace root — a stale duplicate has caused a tick to reconcile against day-old state. Load
at the start of every tick, write back at the end (the once-per-chain postmortem idempotency
depends on it surviving). The human-facing board file is `reports/issue-chain-tracker.md`.

Per chain (`threadId` key):
- `nudgedAt: [iso, …]`, `escalatedAt`, `lastObservedActivity` — nudge/escalation bookkeeping.
- `githubCommentRequestedAt`, `githubCommentUrl` — Step 5 enforcement.
- `postmortem: {done, supersededByPr, learningTitle, at}` — Step 7, once per chain.
- `disposition`, `dispositionAt`, `githubArtifactUrl` — the tick's verdict on a parked chain, with
  or without a PR (R3, Step 3). Set a disposition through scan.py's input (Step 3), which stamps
  `dispositionAt`; an expired self-stop disposition is dropped (don't re-add it). Terminal
  (`closed-by-us`) chains move to `_archived` with the URL + reason.
- `lastState`, `lastActivityAt`, `lastPrState` — scan.py's snapshot for the next delta, rewritten
  every run. Never edit them.
- `ci: {cell, latestRunId}` — Step 2b. `latestRunId` is the last CI run's `databaseId`; "stale" =
  a bad conclusion on the *same* id next tick (nobody re-dispatched).

Invariant: every routed+triaged `gh-issue-` chain is in the in-flight set OR `_archived`, never
absent from both.

Re-chase counts and parked chains live in a separate file owned by `task-hygiene.py`:
`/workspace/agent/.task-hygiene/state.json` (`chains`, `ordinals`, `parked`, `last_digest_at`).
Do not edit it by hand; use `task-hygiene.py next|unpark`.

## When called manually

If the operator invokes `/supervise-issues` outside the cron, run the same scan but report ALL
chains regardless of staleness — they want the full picture.
