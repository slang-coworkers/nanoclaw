---
type: runbook
description: Recurring /supervise-issues rows that scan.py flags as nudge/escalate/cost-notice but are not real — each shape with its detector and the disposition token to record. Split from the tick runbook 2026-10-13.
---

# /supervise-issues false-positive shapes

Verify every `action=nudge`/`escalate` row before acting; for each shape below, record the disposition in
`disp-overrides.json` and re-scan. Procedure lives in [[orchestrator/supervise-tick-runbook.md]]; the opposite failure
(real stalls scan misses) is [[orchestrator/supervise-tick-blind-spots.md]].

| Shape | Detector | Disposition |
|---|---|---|
| Bot-filed follow-up whose only session is Main's (a nudge would come back to me) | 0 comments, Main-only session; check assignee | assigned to a human → `advisory:maintainer-driving`; otherwise `advisory:unrouted-bot-filed` or `triaged:awaiting-pickup` |
| Bot-filed follow-up with a gated dispatch task | `ncl tasks get` shows an `iNNNNN-maintainer-gate-*` task | `advisory:maintainer-driving` |
| Maintainer-filed, self-assigned issue (Main-only session) | assignee = the filer | `advisory:maintainer-driving` |
| New chain whose fixer acked `[Ack — HELD]` while a maintainer self-assigned | fixer's newest `out` is the HELD ack | `advisory:maintainer-driving` |
| Human-last, but it's a maintainer APPROVE / ready-flip with no ask of the bot | last activity is a review APPROVE | `advisory:maintainer-driving` |
| Human PR author reclaiming their PR ("picking it back up") | author comment | advisory, not owed |
| `github-actions[bot]` read as a human (scan's `is_bot` misses it) | last comment is a PR-board-sync notice (#13544) | not owed; treat as bot |
| `coderabbitai[bot]` review read as a human (payload `comments` has `author: coderabbitai, is_bot: False`) → "human spoke last, unanswered" nudge (#14204, tick 323) | the newest non-bot entry is a coderabbit review; the PR timeline has no human comment after our last post | `advisory:maintainer-driving …` when a maintainer owns the PR |
| A triage that posted between pull and scan reads as `silent` | issue's last comment is newer than the pull | none — re-check, don't nudge |
| Newest row is an `in` but the session was correctly silent | `.claude-trace` final response is an `<internal>` "no reply owed" turn (#13544 triager) | none |
| Human-last, but the reply went into an **in-place edit** of our earlier comment (scan reads only comment `created_at`) | our comment's `updated_at` is after the human comment; the triager's `[Report]` says "edited in place" (#13632, #13653, tick 294) | `external-pr` when a reporter PR owns the fix, else `advisory:…` |
| Burst of reporter replies all answered within minutes (one contributor, many chains) | Main's newest `out` on each chain is after the comment; check per chain, not as a batch (albertrodriguezclo, 13 chains, tick 294) | `external-pr` / `advisory:maintainer-decision` |
| "fixer owns this chain, no PR, silent" while the fixer is mid-turn (its last `out` was an ack or progress line hours ago) | `.claude-trace/session-<sid>.jsonl` last `request.timestamp` within minutes; worktree mtime fresh (#13789, #13793, tick 296) | board note only — **do not persist** a disposition: every `advisory:` token is human-owned and never expires, so it would hide a later real stall |
| Human-filed issue held by Main under R6 (#13596): reporter opened their own fix PR seconds after filing, or asked maintainers a design question first. Main-only session reads `silent` → nudge/escalate | Main's newest `out` says "held … sent to no coworker"; issue timeline shows a reporter PR cross-ref; 0 comments since (albertrodriguezclo 16-issue burst, tick 305: 9 of 10 flags) | `external-pr — reporter … own fix PR #N; Main held` or `advisory:maintainer-decision` |
| A disposition with no recognized token at all — a Main chain session wrote free text such as "side find of #N chain … held filed-only" or `claimed-by-contributor: …` (#14291, #14301, #13399, tick 325) | the row flags `silent`/`human spoke last` although its state `disposition` already explains the hold | prefix `advisory:operator-decision —` (filed-only) or `advisory:maintainer-driving —` (contributor/maintainer claim), keeping the text |
| A disposition rewritten with a `parked:` prefix (by a Main chain session editing `supervisor-state.json`) | the row was quiet last tick and now flags `human spoke last`; state `disposition` starts `parked:` (scan only knows `advisory:` / `external-pr` / `maintainer-driving` / `human-debate` / `awaiting-pickup` / `stood-down` / `closed-by-us`) — vscode-ext#78, tick 310 | re-tokenize to `advisory:` keeping the text |
| Main held a new issue **only inside `<internal>`**, so its session has no `out` row; scan reads "dispatched ≥ 4h, zero activity — handoff bounced" and escalates (#13997, tick 313) | the Main session's newest row is the `issue_opened` webhook; the `.claude-trace` final text deltas start `<internal>Held slang#…` | `advisory:maintainer-driving …` (or `external-pr`) per the held reason |
| Side-finding burst from one chain: the bot files N issues, each gets a Main-only session that reads `silent` → nudge/escalate | each Main session's newest `out` names the owning chain's Main session and says "held filed-only" / "no dispatch" (#13973 → #13989/#13990/#13994, tick 312). Since tick 320 the Main session may hold only the webhook row and **no `out` at all** (silent terminal turn; #14139/#14140/#14142/#14143/#14145/#14146): verify instead with `grep -rl <num> memory/slang/` and the owning chain's dashboard relay, read with `--full` from its own Main session | `advisory:operator-decision — held filed-only by #<owner> Main` |
| Session-only "update" on a chain that is some coworker's parent edge (the CI babysitter's sweeps land on Main's slangpy#1223 session every 2 h) | the moved rows are `CI babysitter sweep …` inbounds; no GitHub activity since the last tick | leave it out of `real-updates.json` |
| Dashboard re-triage batch: ~61 already-triaged or maintainer-assigned issues re-sent as "New issue to triage" within minutes (tick 327, 11-05 11:35Z) → ~61 🔼 `updated` rows with only `our_last_outbound` moved | `our_last_outbound` of the rows clusters in one ~15-min window and Main's newest `out` per chain is "already triaged / held, nothing dispatched"; count it, fold the rows into "unchanged", and list only the chains that got a real GitHub post (#14208, rhi#960) |
| A stale disposition survives a maintainer takeover (#10641 kept "active-implementation (OWED)" after jhelferty-nv pushed their own #11709 rework) | the 🔼 row's disposition contradicts the newest Main `out` | rewrite the disposition this tick (`advisory:maintainer-driving …`) |
| Stale `github.ci_failed` webhook on a fixer session (blind.py shows it as an unanswered `in`) | the run is a bot `workflow_dispatch` ~30 days old whose `falcor-build-approval-gate` job ended `failure` at created_at+30 d with every build job skipped; head often older than the PR head (#13345, #13356, tick 316). ~96 bot runs were `waiting` at 10-31, so expect a wave | none — not a code failure; fold into the fleet-CI operator decision |
| Human-filed chain still held under the **retired** 4-day R6 wait (dispatched 10-29→11-02 before the retirement): Main/triager sessions idle, so scan reads `silent ≥ 4h` → escalate (#14179, slang-rhi#965, tick 322) | chain record says "R6 hold … until <created+4d>" with a release one-shot; Core Memory says R6 is retired; the #13596 release question is still with the operator | `advisory:operator-decision — held under the retired R6 wait (<one-shot> <date>); stale-R6 release with operator (#13596)` — don't nudge: releasing early is the operator's call |
| `needs_cost_notice` on a chain a maintainer superseded (their own PR closed ours), where the stopped fixer re-tripped only because Main misrouted a hand-off to it (#13107 / yofko5 22:29Z, tick 322) | escalation row is new `pending`, but the chain's newest `out` says "our side is done" and a fresh session did the post | don't post; board it as "operator: Stop <sid> (moot)" |
| Operator presses **Continue** (not the Stop the board asked for) on a fixer whose chain is superseded and whose newest `out` says a one-off post was "blocked, run it in a session with budget" — another session already posted it (yofko5 / #14204, Continue 11:24Z, tick 323) | `ncl cost-cap status --session` shows `decision: continue`; the post exists on GitHub | not a flag, but a duplicate-post risk on its next wake: send one pinned stand-down naming the existing comment URL (acked in 12 s) |
| `needs_cost_notice` re-armed by a PR merge or a moved activity stamp | `ncl cost-cap escalations --group <folder>` shows the **same** `pending` `cst-…` row and state has a live `costNoticeUrl` (#13555 twice) | don't re-post |

**Cost-notice target** is the PR the stopped reviewer was reviewing, which can differ from the chain's own PR (the
#13489 chain's PR is #13502, but its reviewer was on #13514). Read the stopped session's newest inbound
`[Fix Review Request]` to find it. A stopped **fixer** works the same way: post on the PR whose verdict sits unprocessed in its newest
inbound (tick 315: the #13685 chain's PR is #13700, but fixer `yiuh5a` stopped holding #14081's R2 `[Review Verdict]`).

`watch:` / `handed-off:` are not tokens scan.py recognizes — re-tokenize to `advisory:…` or the row keeps re-flagging.

## Tick 343 additions

| Row scan flags that isn't real | How to tell | Disposition |
| --- | --- | --- |
| A re-chase/session **rewrote** a chain's disposition text and dropped the `advisory:maintainer-driving` token in the rewrite (slangpy#1216, tick 343: the FINAL re-chase stamped "parked-no-timer (re-ask cap) — …" at 17:01, mid-gate-window) | compare the disposition against the pre-tick text; substance (human owns next step, re-ask cap, reopen-via-comment) unchanged | re-tokenize by **prefixing** the missing token in `disp-overrides.json` (`'advisory:maintainer-driving — ' + cur`), re-run apply_disp → scan; don't nudge |
| A NEW silent chain that is a **deliberate bot-filed follow-up** of an active chain (slang#14503, tick 343): the #14496 chain's record says "#14503 is owned by THIS chain — its webhook needs NO dispatch", and the webhook session holds exactly one inbound row with zero outbound | `grep -rl '<num>' memory/slang/` + read live assignees (Core Memory rule) before any nudge | `advisory:follow-up-backlog — …` with the owning chain named; the issue body is the artifact |
| A mid-tick **bot-filed CI infra-flake** issue that a maintainer assigns within minutes (slang#14504, tick 343: jhelferty-nv → jkiviluoto-nv 9 min after filing) | `gh api …/issues/<n>/events` — `assigned` with `.assigner`/`.assignee` (rung-4 hold) | `advisory:maintainer-driving — …` journaled by hand: add a minimal chain record to payload2b (model on an existing no-PR chain, `sessions` from the new session id) + disp-overrides entry, re-run apply_disp → scan |

## Tick 350 additions

| Row scan flags that isn't real | How to tell | Disposition |
| --- | --- | --- |
| A sibling Main session is mid-fan-out on the same family the gate flagged (tick 350, 11-17: the operator's retro-dispatch of the struck-hold family, batches 1–7). Dispatching from the tick would mint duplicate sessions and collide with operator-fed waves | `ncl sessions list` shows triager/fixer sessions **created ≥ 03:00 this hour** on the flagged threads; read the dispatcher session's newest `out` rows (dashboard session 9fon2n) for "batch N of 7" wording | none — verify the flagged chains live (open, no `no-bot`, no stand-down, no human fix PR), patch the payload with the fresh sessions (they post-date the pull), board the rest as "queued for batches N+1–7"; **do not persist `advisory:` tokens** — they'd hide a batch that never lands |
| Flagged `silent ≥4h` rows whose dispatch landed **between the tick's pull and its scan** (tick 350: #14248/#14354/#14423/#14481, dispatched 04:00–04:08Z, pull was 04:05Z) | sessions re-listed after the pull shows fresh sessions on the flagged threads absent from `payload*.json` | patch payload5 with the fresh sessions + `our_last_outbound`, re-scan; no disposition |

**Correction (operator, 2026-11-17, learning `operator/1794884111425-...`):** "rung-4 hold" is superseded as a ROUTING rule — a maintainer assignment or self-assignment is NOT a stand-down and never justifies holding a new human issue without triage; only an explicit stand-down does (`no-bot` label, or issue text/comment/operator asking the bot to stay off). The dated `advisory:maintainer-driving` dispositions above remain valid only where the CHAIN owns the issue (bot-filed) or an explicit stand-down exists; do not copy the "rung-4" reasoning into new routing decisions.

## Tick 393 additions

| Row scan flags that isn't real | How to tell | Disposition |
| --- | --- | --- |
| A deliberate **operator-decision park** whose disposition was stamped with an unrecognized prefix — `parked: operator …` (slang#14691, tick 393: gate woke on it; the 20:02Z re-check run t-b1b4e9 wrote "parked:" prose instead of a scan-recognized token) | verify all three surfaces live: the operator ask (ask_user card 14:12Z, per-policy no re-ask), the scheduled one-shot's session exists (`ncl sessions list` shows `system:tasks:t-f8112f` in the fixer group), and GitHub's park comment is still last | re-tokenize in disp-overrides (`parked:` → `awaiting-pickup:` prefix, context preserved + note), re-run apply_disp → scan (must_nudge 1→0); the self-stop token then **auto-expires when the one-shot acts** — correct lifecycle, unlike `advisory:` which never expires. Also give the note's next-cell a ⚠️ operator marker or the row silently drops into the collapsed bucket when its delta goes `same` (14691 fell off the inline board until re-noted) |

## Tick 395 additions

| Row scan flags that isn't real | How to tell | Disposition |
| --- | --- | --- |
| The **scheduled one-shot re-check itself expiring the park** (slang#14691, tick 395: the 11-22 14:03Z t-f8112f wake + its 14:11Z ack are *our activity after the disposition was recorded*, so scan correctly expires `awaiting-pickup` — but the expiry means "we acted on the chain", not "the operator answered"; the fixer-owned-no-PR carve-out then flags a nudge) | check WHAT the post-disposition activity was: a `system:tasks:…` one-shot's [Report] + ack naming "re-check … still blocked — no operator decision arrived" is the re-check lifecycle, not new owed work; GitHub still shows the park comment last | re-stamp the same `awaiting-pickup:` disposition in disp-overrides with the re-check evidence inline ("14:03Z re-check fired as scheduled and confirmed the hold… not owed work"), re-run apply_disp → scan (must_nudge 1→0). The disposition re-stamps fresh each time the one-shot reports, so this class recurs while the park stands — re-stamp, don't switch to an `advisory:` token (never expires, would hide a real operator answer) |

## Tick 414 additions

| Row scan flags that isn't real | How to tell | Disposition |
| --- | --- | --- |
| A "human spoke last" comment that is actually the **automated `pr-board-sync-assignment` notice** — `github-actions` posts assignment updates, and `pull.sh`'s `bot_logins` covers only `nv-slang-bot`, so `github-actions`/`coderabbitai` authors read as human (slang#14745, tick 414: the 17:26Z do-not-reply notice) | the "human" comment author is `github-actions` with board-sync wording, no human content, no reply expected | `advisory:awaiting-maintainer-merge — …` |
