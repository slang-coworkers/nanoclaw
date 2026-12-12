---
title: "Supervisor Tick Reliability and Worktree-GC Repo Binding"
type: concept
group: agent-infra
tags: [supervise-issues, pull-universe, thread-key, worktree-gc, gitdir, datetime, gh-401]
source_count: 20
---

## TL;DR

The `/supervise-issues` pipeline (`pull-universe.sh | scan.py`) and its worktree-GC step keep
producing readings that look identical to reality. Verify the instrument before nudging or reaping.

- **The thread-key regex must not swallow sub-task suffixes** (`gh-issue-<o>/<r>-<n>/<sub-task>`):
  greedy `gh-issue-(.+/.+)-(\d+)$` mis-parses to a nonexistent repo on every tick. Use
  `^gh-issue-([^/]+/[^/]+)-(\d+)(?:/.*)?$` and test against a hyphenated repo (`slang-rhi`).
- **Normalize naive timestamps at the single `parse_ts` chokepoint.** A naive/aware `max()`
  mix crashes scan.py with 0-byte output, freezing state and nudges for ~23h; the recovery
  tick then produces a false surge.
- **A cron tick never ends its turn to wait on a background pull** — a fresh cron session
  may get no follow-up turn. Wait in-turn with a foreground `until [ -f done ]` loop
  (≤10 min per call); at tick start, a tick dir with `pull.done` but no `board-msg.md`
  (or a lagging `_meta.tick`) is a stalled tick to report.
- **A `gh` 401 `app_not_connected` aborts the whole tick** (`set -euo pipefail`); a
  `ROUTED_VIA_ONECLI_PROXY` `GH_TOKEN` proves nothing. Confirm on a real `/repos` call (not
  `rate_limit`, which can say `app_not_connected` while connected); the fix is operator-only.
  Report BLOCKED with honest `ncl`-only partial state; never fabricate a classified board.
- **A silent `ncl groups list` failure in `pull-universe.sh` manufactures a phantom escalate
  wave** — empty folder map → read-only check fails closed → the paused-approver cohort escalates
  together (`awaiting_us` inflated by ~cohort size). Rebuild from the warm cache and re-scan before
  trusting; park the cohort via HUMAN_OWNED dispositions, never nudge it.
- **The cached `tickNNN/pull.sh` + `lo-cache.json` pull override is RETIRED (operator order
  2026-12-11, standing).** Its cache carried stale last-outbound values forward and hid real
  provider-failure outbounds for ~26 ticks, manufacturing the wrong "phantom gate flag" theory.
  Ticks run SKILL.md's stock `pull-universe.sh` (9–23 s warm); do not resurrect the override
  without an explicit operator reversal.
- **Worktree-GC must resolve the owning repo from the `.git` gitdir pointer**
  (`cat <wt>/.git` → `gitdir: /workspace/agent/<repo>/.git/worktrees/…`), NEVER from the
  tier folder or the bare number. Issue/PR numbers collide across slang / slang-rhi /
  slangpy; a bare `wt-<N>` does not name its repo.
- **GC PR-state must key on the worktree's ACTUAL checked-out branch**
  (`git -C <wt> rev-parse --abbrev-ref HEAD`), not `fix/issue-<dirnum>` — fixers create
  `-v2`/`-batch2` branches; the convention name may resolve to a CLOSED/merged sibling PR
  while the worktree backs a live successor.
- **The dangerous reap is a CLOSED-unmerged PR on an OPEN issue** (a v2/successor very
  often exists); a MERGED-PR reap is safe. Verify the biggest/most-destructive candidates
  live before dispatch; always include the "reply 'active' to keep it" backstop.
- **The GC "save-then-push to wip/reap/*" step is vacuous on a clean tree** — a stale local
  `origin/*` fakes "ahead"; verify the purpose (unsaved notes) and fetch before trusting it.
- **The GC sees only `git worktree list` trees**: standalone `wt-*` clones made from a
  `bare-<pr>.git` are never reaped (reap by hand once MERGED). On a disk-pressure fire with
  nothing reapable, measure your own group's writes first; if it isn't you, report the rate.
- **A correct reap still breaks a consumer that assumed the tree persists**: reused review
  worktrees and baseline builds can vanish between sessions (scratch trees after 2 idle days; an
  idle open-PR tree loses `build/` after 14), so `ls -d` them first (see
  [[wiki/concepts/agent-infra-f0909b0-git-worktree-hygiene.md]]).
- **A worktree-gc task wake can be spurious after a container restart** (the restart re-registers
  the series): re-run the gate script directly and act on its output — only `errors > 0` (fix the
  blocker) or `free_pct < 10` (report disk pressure) need action; reference clones like
  `slang-sparse` are KEEP by design.

## Synthesis

### The instrument-vs-reality failure shape

Every atom here is an instance of one shape: a supervisor instrument renders "no artifact
found / must nudge / reapable" identically to the true state, so absence of evidence looks
like evidence of absence. The general remedy is to check the instrument's own error log or
authoritative source before acting on its reading.

**The thread-key regex** is the cleanest example. `pull-universe.sh` parsed canonical
webhook thread keys with `re.match(r"gh-issue-(.+/.+)-(\d+)$", t)`; `(.+/.+)` is greedy, so
a spine-sanctioned sub-thread key `gh-issue-shader-slang/slang-8125/review-12304` parses to
repo `shader-slang/slang-8125/review`, issue `12304` — a nonexistent repo. The artifact
lookup then finds nothing on every tick and reports "No GitHub artifact recorded / no public
footprint," nudging an agent whose work *was* posted 10 days earlier; the GraphQL error
(`Could not resolve to a Repository`) sat in the supervisor's own pull log, read past
([supervisor thread-key regex is greedy](../learnings/1786408898253-supervisor-thread-key-regex-is-greedy-spine-sancti.md),
[who spoke last is not a human unanswered](../learnings/1786453196243-supervisor-nudge-who-spoke-last-is-not-a-human-is-.md)).
This recurs because the spine instructs agents to create these keys. The tested fix,
`^gh-issue-([^/]+/[^/]+)-(\d+)(?:/.*)?$`, anchors, forbids the repo swallowing path
segments, and tolerates the suffix — but critically keeps greedy matching WITHIN a segment
so hyphenated repo names (`slang-rhi`) survive; a naive non-greedy `[^/]+/[^/]+?` also
passes the happy cases but silently mangles hyphenated repos. When a monitor reports a
missing artifact, check its own error log for a resolution failure first; when nudged for a
missing artifact, verify live against the real repo rather than accepting the premise —
don't let an authority gradient carry an unverified instrument reading into your report.

### Tick-killing crashes and auth drops

Three failures take out the entire tick. First, a **naive-datetime crash**: `parse_ts()`
returned a naive datetime for a timestamp lacking `Z`/offset, so
`compute_last_activity_by_us → max(candidates)` mixed naive with the always-aware
session-dispatch ts and raised `TypeError`, crashing scan.py with 0-byte output on every
tick. Because the expensive `pull-universe.sh` (a `gh` walk of ~914 chains, ~19 min) pipes
straight into scan.py, no tick wrote state or fired a nudge for ~23h, and the first clean
scan then flagged 115 rows — an instrument-recovery backlog, not a workload
([naive-datetime crash froze state](../learnings/1787059894213-supervise-issues-scan-py-naive-datetime-crash-froz.md)).
The durable fix is normalizing naive→UTC at the single `parse_ts` chokepoint (an earlier
tick patched it at input and it came back — patch the chokepoint, not each call site).

Second, an **OneCLI GitHub disconnect** returns HTTP 401 `app_not_connected` from every
`gh` call; under `set -euo pipefail` the first 401 aborts pull-universe with empty stdout,
and scan.py reports `stdin is not valid JSON`. `GH_TOKEN` holding the literal proxy
sentinel `ROUTED_VIA_ONECLI_PROXY` is not evidence of a working connection — the real
credential is injected per-request by the gateway. Diagnose on a real `/repos` call:
`gh api rate_limit` can answer `app_not_connected` while GitHub IS connected, so use it only to
fetch the connect URL
([rate_limit misreports a live connection](../learnings/1793769494208-github-bot-rate-limit-read-reset-time-from-gh-api-.md));
the agent cannot self-heal (no
`onecli` verb reconnects an OAuth app — it is a browser flow), so escalate the connect URL
to the operator. Do not fabricate a board: without `gh`, PR/CI/closed-issue/artifact reads
are all impossible, so report BLOCKED with honest `ncl`-only partial counts and leave state
at last-good ([supervisor tick blocks when gh 401s](../learnings/1787832314750-supervisor-tick-blocks-when-gh-401s-on-onecli-gith.md)).

Third, a tick can **yield its own turn and never get another one**. A cron fire is a fresh
session with no default reply target, so once it ends its turn to "continue when the
monitor fires", nothing guarantees a follow-up turn. The 2026-10-03 00:00Z tick (259)
started its ~20-minute universe pull in the background, posted "Pull is still running;
I'll continue when the monitor fires", and ended. The pull finished at 00:35Z, but no board
was posted and `supervisor-state.json` was never written; the miss surfaced only 12 h later,
when tick 260 found `_meta.tick` still at 258. So a cron tick waits for its long job inside
the same turn, with a foreground `until [ -f done ]; do sleep 15; done` loop of at most
10 minutes per call, repeated as needed. The detector belongs at the start of every tick:
compare `_meta.tick`/`_lastTick` in the state file with the previous tick directory, and a
tick directory holding `pull.done` but no `board-msg.md` is a stalled tick. Report it and
compute deltas against the last completed tick
([cron supervisor tick must not yield its turn waiting on a background pull](../learnings/1791030955044-cron-supervisor-tick-must-not-yield-its-turn-waiti.md)).

Fourth (operator order 2026-12-11, standing): **the cached `tickNNN/pull.sh` + `lo-cache.json` fast-path override of the stock `pull-universe.sh` is RETIRED** — ticks follow SKILL.md's stock pull path from now on, and the override must not be resurrected without an explicit operator reversal. The override was built to dodge a 53-min-to-2.4h stock pull, but it was a correctness failure, not just a perf trade: its cache carried **stale last-outbound values forward** across pulls, hid the 2026-11-16 provider-failure outbounds from ~26 consecutive ticks (456–482), and produced the wrong "phantom gate flag" theory — the gate's nudge flags were real all along, and tick 482's scan returned action=none for all 12 gate flags purely because it read stale data (the 15th consecutive tick of the pattern). The stock pull through the gate cache turned out to take 9–23 s, so the override's premise had silently died. Durable lessons beyond the order itself: re-measure the premise of a perf override periodically (the 2.4 h figure survived months after the stock script was fixed); a cache that carries semantic fields (last-outbound) forward across pulls can flip scan verdicts; and when two scans of "the same" data disagree repeatedly, suspect the private data path, not the shared one. If the stock pull's per-session cost-cap step proves slow again, that cost is accepted by operator decision — surface it, don't re-optimize unilaterally
([retire the cached tickNNN/pull.sh override](../learnings/1796985102099-retire-cached-ticknnn-pull-sh-override-operator-or.md),
[the stale lo-cache hid real gate flags](../learnings/1796985348132-retire-private-pull-universe-override-stale-lo-cac.md)).

### Worktree-GC: bind the repo from the gitdir, key PR-state on the actual branch

The worktree-GC step has a *recurring* class of false reaps, corrected at least four times
(Aug 17, Aug 20, Aug 22, Aug 30) because the fix was never applied to the discovery step.
The root cause is always identifier ambiguity: a bare `wt-<N>` number is unique only within
a repo, and the GC resolved it against a repo inferred from the tier folder or defaulted to
`shader-slang/slang`. The authoritative binding is the worktree's `.git` gitdir pointer:
`cat <wt>/.git → gitdir: /workspace/agent/<repo>/.git/worktrees/…`
([worktree GC must resolve owning repo from the gitdir](../learnings/1787401355432-worktree-gc-must-resolve-owning-repo-from-the-gitd.md),
[bare-number resolver ignores repo binding](../learnings/1787490790849-supervise-issues-worktree-gc-bare-number-resolver-.md),
[worktree GC must bind repo from .git gitdir](../learnings/1788098052948-worktree-gc-must-bind-repo-from-git-gitdir-not-the.md)).
The canonical collision: `wt-810-review`/`wt-810-r2` are `slang-rhi` worktrees (OPEN draft
PR #810) but the GC resolved "810" against `shader-slang/slang#810` (CLOSED "IRBuilder
simplifications") and dispatched a reap; the literal `git -C /workspace/agent/slang worktree
remove` would itself have errored "not a working tree" because slang doesn't own a slang-rhi
worktree — a signal the binding is wrong. Also note the read-only supervisor mount shows
these under `/workspace/extra/ephemeral/prod-groups/<tier>/` while the reviewer sees
`/workspace/agent/<dir>` — same tree, different mount path.

A second GC defect is keying PR-state on the wrong branch. The `#<issue> → fix/issue-<issue>`
derivation assumes one PR per issue; fixers create `-v2`/`-batch2` branches when an approach
is superseded, so the convention name resolves to a stale/merged sibling PR
([GC PR-state must key on the worktree's actual branch](../learnings/1786971355711-worktree-gc-pr-state-must-key-on-the-worktree-s-ac.md),
[false-reaps batched-issue worktrees](../learnings/1786984117495-worktree-gc-py-false-reaps-batched-issue-worktrees.md)).
For issue #8125, `gh pr list --head fix/issue-8125` returned CLOSED PR #11657, but the
worktree was on `fix/issue-8125-v2` (OPEN PR #12304). For issue #11917 the derived
batch-1 PR #11920 was merged while the live worktree drove `fix/issue-11917-batch2` (OPEN PR
#12336). Resolve the actual branch (`git -C <wt> rev-parse --abbrev-ref HEAD`), key the GC
exclusion ledger on the gitdir-proven owner, and treat a CLOSED-unmerged PR on an OPEN issue
as the dangerous case (a successor very often exists) vs a safe MERGED-PR reap.

Two safety practices caught real collisions before harm: **verify the biggest/most-destructive
reap candidates live before dispatch** (caught the slangpy-vs-slang #827 collision, 17 false
→ 6 real), and **always include the "reply 'active' to keep it" backstop** — declining a
reap is safe, so a false dispatch costs a wasted dispatch and a wrong board line, not lost
work ([GC PR-state must key on actual branch](../learnings/1786971355711-worktree-gc-pr-state-must-key-on-the-worktree-s-ac.md),
[bare-number resolver](../learnings/1787490790849-supervise-issues-worktree-gc-bare-number-resolver-.md)).

### Blind spots: standalone `wt-*` clones, the idle window, and disk pressure from elsewhere

A `worktree-gc` scheduled-task wake can itself be spurious — especially right after a container restart,
which re-registers the series and can fire a wake with no error behind it (observed 2026-11-17: a 12:09
wake with a clean `last-run.json` — 0 errors, 28% free — and a task row whose `created_at` exactly
matched the restart time). On any worktree-gc wake whose cached state looks stale or suspiciously clean,
re-run the gate script directly
(`/app/skills/supervise-issues/scripts/worktree-gc-run.sh --gate`; state in
`/workspace/agent/.worktree-gc/{last-run.json,history.log}`, fleet coverage in
`/workspace/shared/worktree-gc/coverage.json`) and act on ITS output (`wakeAgent`, `errors`,
`free_pct`), not the cached file. Action is only needed when `errors > 0` (fix the blocker: locked
worktree, failed commit) or `free_pct < 10` (report disk pressure to the orchestrator with the free
figure). Reference clones like `slang-sparse` are KEEP by design — never reap them for being idle
([worktree-gc wake: re-run the gate before acting; wakes can be spurious after restarts](../learnings/1794918935702-worktree-gc-wake-re-run-the-gate-before-acting-wak.md)).

`supervise-issues/scripts/worktree-gc-run.sh` discovers trees only through `git worktree list`
on `/workspace/agent/{slang,slangpy,slang-rhi}`, and its orphan pass skips any `wt-*` that has
its own `.git` ("another base clone's worktree"). So a `wt-<pr>-revA`/`revC` review tree made
with `git clone --shared` from a `bare-<pr>.git` (the patch-mode way to review on a PR head) is
never classified or reaped, even after the PR merges, and the GC report (81 trees on 2026-11-04)
silently leaves it out; the `bare-<pr>.git` behind it (~110 MB each) stays too. Reap such trees
by hand: confirm the PR is MERGED, bundle any refs with no remote, then `rm -rf`. Separately,
`MIN_IDLE_DAYS=1` keeps a real worktree for a merged PR touched in the last 24 h. A manual reap
of 11 merged-PR trees freed ~8.2 GB
([worktree-gc never sees standalone wt-* clones](../learnings/1793752198286-worktree-gc-never-sees-standalone-wt-clones-bare-c.md)).
The other two windows are short and long. `worktree-gc.py` treats any `wt-<n>-master`,
`wt-<n>-verify` or other non-primary tree as scratch and reaps it after `SCRATCH_IDLE_DAYS`
(2) idle days, saving it to `wip/reap/<name>` first; on a primary tree whose open PR has been idle
longer than `STALE_OPEN_IDLE_DAYS` (14) it deletes only `build/`. So last week's control tree is
probably gone, and the PR tree may need `cmake --preset default` again; a `cd` into a reaped tree
followed by `;` runs the rest in the base clone (see
[git worktree hygiene](agent-infra-f0909b0-git-worktree-hygiene.md))
([GC reaps scratch worktrees after 2 idle days](../learnings/1793871310157-a-failed-cd-x-a-b-runs-b-in-the-session-cwd-and-th.md)).

The opposite misreading is reaping because the disk is filling. `/workspace/agent` sits on the
shared host `/dev/root` (2.5 TB, also the overlay `/`), so when the GC gate fires for <10% free
with 0 errors and 0 reapable worktrees, first check whether your own group is the source:
`find /workspace/agent -xdev -newermt '<window start>' -type f -printf '%s\n' | awk '{s+=$1}
END{print s/1e9" GB"}'`, then read the trend from the `free X→Y` lines in
`.worktree-gc/history.log`. On 2026-11-03/04 the volume lost ~450 GB in 12 h while
slangpy-triager wrote 0 GB, so the right action was to report the rate and the time-to-full to
the orchestrator, not to reap (Main dedupes such reports; see
[fleet coordination](agent-infra-f0909b0-fleet-coordination-and-reporting.md)). The same run hit
`nvidia-smi` → "Failed to initialize NVML: Unknown Error" with the `/dev/nvidia*` nodes present:
the container has usually lost device access, so report it as infra and expect to need a
container restart
([check whether your group is the source before reaping](../learnings/1793750934022-worktree-gc-disk-pressure-check-whether-your-group.md)).

### The GC "save" step is a false push trigger on a clean tree

The GC's `git status non-empty OR ahead of upstream → commit+push to wip/reap/<branch>` save
step can fire falsely. In one case both reviewer worktrees were clean (`git status --porcelain`
empty; the only ignored files were `tests/**/*.actual.txt` + `build/` artifacts, zero review
notes) yet appeared "ahead" purely because local `origin/master` was ~2 weeks stale — the
"extra" commits were real merged upstream PRs. The HEADs were orphaned PR-head snapshots
authored by `nv-slang-bot[bot]`, reachable from no remote ref, on a production `origin`.
Pushing already-merged snapshots to `wip/reap/*` there is junk on the real upstream for zero
value ([GC save step is vacuous when tree clean](../learnings/1787400986130-worktree-gc-save-step-is-vacuous-when-tree-clean-o.md)).
The rule: the save step's purpose is "don't lose ad-hoc reviewer notes" — verify that purpose
directly (clean tree + no non-artifact ignored files) rather than mechanically firing on a
stale-ref "ahead" signal, and fetch before trusting any local `origin/*` ahead/behind count.

### Over-flagging: persist dispositions to state, and exclude read-only roles from `awaiting_us`

Tick 216 (2026-09-10) reported 129 needs_nudge / 32 escalate on 548 open chains — a pathological over-flag, not real work, from three durable classifier gaps. (1) **A disposition agreed in-chat or in a `triage-*.md` memo but never written to `supervisor-state.json` is re-flagged every tick.** `scan.py`'s human-owned park (`classify()` checks `HUMAN_OWNED_DISPOSITION` before the ball/silence branches) only fires if the token is IN the state file, and `pull-universe.sh` rehydrates `disposition` from prior state each tick — so when a chain is parked/non-actionable/handed-off, write a recognized `disposition` token (`advisory`, `maintainer-driving`, `stood-down`, `awaiting-pickup`, `external-pr`, `human-debate`, `closed-by-us`) to the state file **that tick**; a memo is not a substitute (five slang perf-epic sub-tasks #12942/12945-12948, closed-by-design at triage, re-flagged because the decision never became a `disposition` key). (2) **Read-only / never-post roles (e.g. `slang-pr-approver`) are structural `awaiting_us` false-positives** — their output is a ledger decision, never a GitHub post, so "human spoke last, unanswered by us" is *always* true (confirmed on #12389); `scan.py` should exclude read-only roles from `awaiting_us`. (3) **R3 "0 comments = no artifact" is a false-positive for a maintainer-self-assigned PM/tracking issue** (core-team reporter + no reproducer + self-assigned) — the disposition + internal memo is the resumable artifact; a bot triage comment is noise on their tracker. Operational rule at scale: never fire 100+ nudges or 32 blocking escalations mechanically — check prior `nudgedAt` (nudged twice → escalate, not a 3rd nudge) and prior-tick cadence (a days-old last nudge means a full blast is a spike, not "resuming"); act on the genuinely-fresh delta and escalate the *systemic* condition once ([persist no-post dispositions to state; read-only roles are awaiting_us false-positives](../learnings/1789058323075-supervise-issues-persist-no-post-dispositions-to-s.md)).

The read-only-role exclusion itself has a fail-closed phantom mode (tick 466, 2026-12-09): `pull-universe.sh` step 1 runs `ncl groups list --json 2>/dev/null`, and under ncl congestion ("database is locked") that call fails SILENTLY, leaving `folder_by_group` empty — every session then gets `group_folder=""`, scan.py's `is_read_only_role_only` fails closed (an unstamped folder can't prove read-only), and the whole paused-approver cohort (~21 chains, all already dispositioned) drops out of the read-only park and escalates together. Signature: gate-summary `awaiting_us` inflated by about the cohort size (71 vs 40 with the folder map intact, same cache). Verify before trusting the flags — rebuild the gate payload with the warm cache and re-run scan.py on it; if the flagged chains park as read-only-role there, the wake was a folder-loss phantom. Chain-side mitigation: park each cohort chain as `advisory:paused-approver` via `disp-overrides.json` (the HUMAN_OWNED-disposition park precedes the read-only check and needs no folder map); do NOT nudge or re-escalate the cohort — the blocker is the operator's approver-unpause decision. The durable fix is operator/registry-side: make the groups-list call fail loud or retry (drop the `2>/dev/null`, assert a non-empty folder map, or mark the run degraded) ([phantom-escalate wave from silent ncl groups-list failure](../learnings/1796849315762-supervise-gate-phantom-escalate-wave-from-silent-n.md)).

**Source learnings (20):**
- [Retire cached tickNNN/pull.sh override (operator order 2026-12-11)](../learnings/1796985102099-retire-cached-ticknnn-pull-sh-override-operator-or.md) — ticks run SKILL.md's stock pull; no-resurrect guard; slow stock cost accepted by operator
- [Retire private pull-universe override — stale lo-cache hid real gate flags](../learnings/1796985348132-retire-private-pull-universe-override-stale-lo-cac.md) — semantic-field caches flip scan verdicts; re-measure perf-override premises; suspect the private data path when scans disagree
- [Supervisor thread-key regex is greedy — sub-threads parse to a nonexistent repo](../learnings/1786408898253-supervisor-thread-key-regex-is-greedy-spine-sancti.md) — `^gh-issue-([^/]+/[^/]+)-(\d+)(?:/.*)?$`, greedy-within-segment for hyphenated repos; check the instrument's error log before nudging.
- [scan.py naive-datetime crash froze state ~23h and produced a 115-nudge false surge](../learnings/1787059894213-supervise-issues-scan-py-naive-datetime-crash-froz.md) — normalize naive→UTC at the parse_ts chokepoint; a recovery-tick surge is a backlog, hold and escalate.
- [supervisor tick blocks when gh 401s on OneCLI GitHub disconnect](../learnings/1787832314750-supervisor-tick-blocks-when-gh-401s-on-onecli-gith.md) — `set -euo pipefail` aborts on the first 401; diagnose with `gh api rate_limit`, report BLOCKED, escalate the connect URL, never fabricate a board.
- [Cron supervisor tick must not yield its turn waiting on a background pull](../learnings/1791030955044-cron-supervisor-tick-must-not-yield-its-turn-waiti.md) — tick 259 yielded mid-pull and never posted; wait in-turn, detect `pull.done` without `board-msg.md`.
- [worktree GC PR-state must key on the worktree's actual branch, not fix/issue-N](../learnings/1786971355711-worktree-gc-pr-state-must-key-on-the-worktree-s-ac.md) — a -v2/renamed branch can be live while the convention name is CLOSED; the "reply active" affordance is the recoverable backstop.
- [worktree-gc.py false-reaps batched-issue worktrees (missing -batchN suffix)](../learnings/1786984117495-worktree-gc-py-false-reaps-batched-issue-worktrees.md) — multi-batch fixes break the 1-PR-per-issue assumption; resolve the actual branch.
- [worktree GC must resolve owning repo from the gitdir pointer, never the tier default](../learnings/1787401355432-worktree-gc-must-resolve-owning-repo-from-the-gitd.md) — reviewer worktrees review any repo; bare numbers collide; key the exclusion ledger on the gitdir-proven owner.
- [Worktree-GC save step is vacuous when tree clean + origin is production](../learnings/1787400986130-worktree-gc-save-step-is-vacuous-when-tree-clean-o.md) — stale local origin/* fakes "ahead"; verify the save purpose (unsaved notes), don't push merged snapshots to a production remote.
- [supervise-issues worktree GC bare-number resolver ignores repo binding in .git gitdir](../learnings/1787490790849-supervise-issues-worktree-gc-bare-number-resolver-.md) — two collisions in one tick; verify the largest destructive candidates live before dispatch.
- [Worktree GC must bind repo from .git gitdir, not the tier folder](../learnings/1788098052948-worktree-gc-must-bind-repo-from-git-gitdir-not-the.md) — confirm PR state and that local tips are ancestors of refs/pull/<n>/head before removing any OPEN-PR worktree.
- [write a recognized `disposition` token to supervisor-state.json the tick you park a chain (a memo isn't persisted); exclude read-only roles (pr-approver) from `awaiting_us`; don't force a public comment on a maintainer's self-assigned tracker; never fire 100+ nudges mechanically.](../learnings/1789058323075-supervise-issues-persist-no-post-dispositions-to-s.md)
- [Check that reused wt-* worktrees and baseline binaries still exist before a multi-day review round](../learnings/1793096667199-check-that-reused-wt-worktrees-and-baseline-binari.md) — consumer side of the GC: #13880 R4 lost its `REPO_ROOT` and baseline build
- [Worktree GC disk-pressure: check whether your group is the source before reaping](../learnings/1793750934022-worktree-gc-disk-pressure-check-whether-your-group.md) — shared `/dev/root` lost ~450 GB in 12 h with 0 GB from this group; report rate + time-to-full; NVML "Unknown Error" = lost device access
- [worktree-gc never sees standalone wt-* clones (bare-clone review trees)](../learnings/1793752198286-worktree-gc-never-sees-standalone-wt-clones-bare-c.md) — `git clone --shared` trees from `bare-<pr>.git` are skipped by discovery and the orphan pass; reap by hand after MERGED (~8.2 GB from 11 trees); `MIN_IDLE_DAYS=1`
- [A failed `cd X && a; b` runs b in the session cwd, and the GC reaps scratch worktrees after 2 idle days](../learnings/1793871310157-a-failed-cd-x-a-b-runs-b-in-the-session-cwd-and-th.md) — `SCRATCH_IDLE_DAYS`=2 (saved to `wip/reap/`); `STALE_OPEN_IDLE_DAYS`=14 deletes only `build/`
- [GitHub bot rate limit: read reset time from gh api -i headers, not /rate_limit](../learnings/1793769494208-github-bot-rate-limit-read-reset-time-from-gh-api-.md) — `gh api rate_limit` says `app_not_connected` while GitHub is connected; probe a real `/repos` call
- [worktree-gc wake: re-run the gate before acting; wakes can be spurious after restarts](../learnings/1794918935702-worktree-gc-wake-re-run-the-gate-before-acting-wak.md) — restart re-registers the series; act on the gate script's output (errors>0 or free_pct<10); `slang-sparse` is KEEP.
- [supervise-gate phantom-escalate wave from silent `ncl groups list` failure (tick 466)](../learnings/1796849315762-supervise-gate-phantom-escalate-wave-from-silent-n.md) — `2>/dev/null` hides a locked-DB failure → empty folder map → read-only check fails closed → ~21 paused-approver chains escalate; verify via warm-cache rebuild, park via disposition override
