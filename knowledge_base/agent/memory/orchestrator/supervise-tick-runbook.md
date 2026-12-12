---
type: runbook
description: Fast path for a /supervise-issues tick — read FIRST, before SKILL.md. Pull = SKILL.md's stock pull-universe.sh through the gate cache (the cached tickNNN/pull.sh + lo-cache override was retired by operator order 2026-12-11), then the helper pipeline, and delivery/turn discipline. Pitfalls, degraded-tick procedures and per-tick helper history live in linked sibling pages (split 2026-10-13, again 2026-10-18 and 2026-11-20).
---

# /supervise-issues tick runbook (fast path distilled through tick 383)

**Pull rule RETIRED per operator order 2026-12-11:** the cached `tickNNN/pull.sh` + `lo-cache.json` override of
SKILL.md is removed. The pull step (step 2 below) is exactly the SKILL.md command (stock `scripts/pull-universe.sh` through the gate
cache). History: the override existed because the stock script's step 1b called `ncl cost-cap status` once per
gh-issue session (~1.2–2 s × ~4,100 sessions ≈ 80 min–2.4 h) with no outbound cache (ticks 257, 272, 273, 274
each lost 4–35 min; `tick274/pull-universe-fast.sh` still took 53 min; the cached pull took ~4–6 min). The
operator's 12-11 facts retired both halves of that premise: (1) the stock pull through the gate cache takes
**9–23 s** (`.supervise-gate/history.log`), so the cost premise is dead; and (2) the private lo-cache was a
correctness bug, not a wash — tick 482's cached-pull scan gave action=none for all 12 gate nudge flags
(read-only-role 6, pr-open 4, human-owned:advisory 2), but the gate's pull (`.supervise-gate/last/payload.json`)
shows a failed turn (a provider-failure outbound from 2026-11-16) on 10 of those 12 chains. lo-cache carried old
last-outbound values forward, so those failures never reached the tick's payload. **The gate flags were REAL, not
phantom** — the ticks-456–482 "gate-vs-full-scan phantom" readings (helper history, false-positives-timing) were
WRONG; the defect was the tick's private pull, not the gate. The downstream helper pipeline below
(prfix/botbind/apply_disp → scan → render) is unchanged; it operates on the pull's payload files by name. The
refetch helpers are removed: they existed to repair/replace last-outbound fields, which the gate-cache pull owns.
**First post-retirement tick 483 (12-11 13:00Z) confirmed it in practice:** 12 genuine must-nudge chains surfaced
(board flags `sent_nudges 2 != must_nudge 12` — the supervisor session owns the remaining sends/dispositions),
and chain totals re-baselined to 2,239 total / 1,146 active (stock-pull accounting differs from the cached pull's
2,720 / 1,236 at tick 482). Boards now carry real nudges; the ticks-456–482 "all flags are phantoms" prior is dead.

Companion pages:
- [[orchestrator/supervise-tick-pull-pitfalls.md]] — pull/cache, state, CI-cell, GitHub-API and worktree-GC pitfalls.
- [[orchestrator/supervise-tick-degraded.md]] — probe first; what to do on a credential 401 or `ncl` congestion.
- [[orchestrator/supervise-tick-false-positives.md]] (rows scan flags that aren't real) and
  [[orchestrator/supervise-tick-blind-spots.md]] (real stalls scan misses).
- [[orchestrator/supervise-tick-helper-history.md]] — per-tick helper changes and dispositions (ticks ~300–382).
- Delivery rule: [[project_supervise_tick_no_cc_discord.md]].

New tick lessons go into the matching sibling page (or update a step here) — per-tick helper notes go to
[[orchestrator/supervise-tick-helper-history.md]], never a step-2 parenthetical or "Tick NNN notes" section; those are
what regrew this page to 15 KB by tick 290 and 17 KB by tick 383.

## Fast path

0. Probe GitHub and `ncl` health before pulling ([[orchestrator/supervise-tick-degraded.md]]).
1. New `tickNNN/` dir. Fetch inputs once, **serially** (concurrent `ncl` → "database is locked"):
   `ncl sessions list --limit 20000 --json > sessions.json` (**`--limit 10000` truncation is LIVE since tick 461, 12-09**: the list returned exactly 10,000 rows against a real total of 11,465, silently dropping 1,465 sessions incl. gh-issue chains — assert the row count is below the limit), `ncl groups list --json > groups.json`,
   `ncl cost-cap stopped --json > stopped.json`.
2. Copy helpers (`*.py *.sh` — **but EXCLUDE the retired pull artifacts `pull.sh`/`run-pull.sh`/`lo-cache.json`/`prev-la.json` if the source dir still has them** (2026-12-11); the pull is the stock SKILL.md command below, not a copied script — **and EXCLUDE `scan.py`/`worktree-gc.py`: those two are REGISTRY scripts — copy them fresh from `.agents/skills/supervise-issues/scripts/` every tick, never inherit them from the previous tick dir** (tick 484, 2026-12-11: the inherited scan.py predated the registry's `last_turn_failed` check and read all 10 gate-flagged failed-turn chains as action=none on byte-identical payload rows — the tick silently disagreed with the gate; re-copying the registry scan.py restored must_nudge=10) — , plus `escalate-list.json`, `art-override.json` AND `disp-overrides.json` + `notes.json` + `nudged.json` (reset to `[]` after copying) + `real-updates.json` (recompute, see step 7) — apply_disp.py **crashes** without disp-overrides.json, tick 375) + **`prev-la-blind.json`** (blind.py/moved.py need it and the `*.py *.sh` glob does NOT match it, tick 461; if missing, rebuild `{id:last_active}` from the previous tick's `sessions2.json`) + **`prev-sessions2.json`** (runstop.py needs it — copy the previous tick's `sessions2.json`, tick 470)    from the latest tick dir (**latest: `/workspace/agent/tick483/`**; per-tick changes: [[orchestrator/supervise-tick-helper-history.md]]) and `sed` every `tickNNN` path. Also reset the hardcoded `since=` in `killed.py`/`budget.py`/`rl429.py` to the previous tick's start — it is a date, not a tick path, so the `sed` misses it. **Reset `disp-overrides.json` to `{}`** — the copy holds last tick's overrides, and `apply_disp.py` would silently re-apply them (tick 300).
   - **Before starting, check the real tick number** — `grep -n "^## Tick" reports/issue-chain-tracker.md | tail -1` — not the dir name: a pre-staged dir can turn out to BE the previous tick (tick 382 needed a mid-tick `mv tick381 tick382` + repoint of `supervisor-state.pre-tickNNN.json` and board274.py, which hardcodes the previous tick's pre-state path).
   - **Pre-tick state = the previous tick's FINAL saved state (since tick 341):** copy `memory/supervisor-state.json`, NOT the previous tick's `scan-out3.json` `state` key — sibling Main sessions edit it mid-hour — and diff value fields to confirm which is fresher (`state-final.json` is no longer written).
    `board274.py` hardcodes `supervisor-state.pre-tickNNN.json`; repoint `titles.py` to payload5.json.
    **Pull (per operator 2026-12-11, exactly the SKILL.md command):**
    `flock .supervise-gate/lock bash scripts/pull-universe.sh --state memory/supervisor-state.json --cache-dir .supervise-gate/cache > payload.json`
    then `cp payload.json payload1.json` so the downstream helpers keep their payload1→payload2→… names. The
    cached `tickNNN/pull.sh` + `lo-cache.json`/`prev-la.json` fast pull is RETIRED — never resurrect it without an
    explicit operator reversal. The pull runs through the hourly gate's cache under the gate's lock (9–23 s
    measured, `.supervise-gate/history.log`), so the tick scans the same data the gate flagged. No tick-side
    cache of last outbounds: that is what hid the 2026-11-16 failed-turn outbounds from ticks 456–482.
3. **(Removed 2026-12-11 with the retired pull.)** `refetch_lo.py`/`refetch_none.py` are gone — they repaired or
   replaced last-outbound fields, which the gate-cache pull now owns. No post-pull helper may replace
   last-outbound fields; helpers that only read the payload (prfix/botbind/apply_disp below) are unaffected.
4. `prfix.py payload1.json payload2.json` (live `fix/issue-N` PR over a CLOSED first cross-ref) →
   `botprs.py` + **`botbind.py payload2.json payload2b.json`** (bind via closingIssuesReferences; not optional — without
   it `dev/slangpy-fixer/*` and reused `fix/issue-<other>` branches read as fixer-owned with no PR) →
   `apply_disp.py payload2b.json payload3.json` (verified dispositions from `disp-overrides.json`; it must NOT create
   state keys for chains that have none, or new chains lose their 🆕 delta) → `scan.py`. With empty overrides,
   `payload5 = payload3` and `scan-out3 = scan-out1`; the renderer reads both names.
5. **After** step 4's scan (`ci.py` reads `scan-out3.json`), in parallel: `runs.py` → `ci.py` (CI cells) and
   `titles.py`; `gc_resolve.py` → `worktree-gc.py`. **Launch them with Bash `run_in_background: true`, not `( … ) &`
   inside a foreground call** — tick 282's `&`-detached runs died with that call's shell (~10 min lost). **In the
   opencode bash harness there is no `run_in_background` param** — a `setsid nohup … & disown` bgall.sh died silently
   with the call's shell, so run `bgall.sh` foreground with an explicit ≥20-min `timeout`; and `run_in_background`
   calls still hit the default 120 s timeout — pass an explicit `timeout` (e.g. 3600000) or the pull is killed
   mid-run (tell: `pull.done` absent + `payload1.json` 0 bytes) (ticks 357/346/347). Verify
   `ci.done` + `ci.json` exist before rendering. scan.py and worktree-gc.py live at
   `/home/node/.claude/skills/supervise-issues/scripts/` (scan reads stdin: `scan.py < payload3.json`).
6. Re-list sessions just before the final scan (a chain can get its first session mid-tick, e.g. #13469/#13470).
   Verify **every** `action=nudge`/`escalate` row against GitHub and transcripts; record a disposition for each false
   positive (tokens scan.py recognizes are `advisory:…`; re-tokenize `watch:`/`handed-off:`), then re-run scan so state
   persists, and re-add every pre-tick key the scan omitted (closed chains drop out).
6b. **Auto-merge sweep (every tick):** list open PRs with `auto_merge` armed and check `mergeable_state` — an approved
   bot PR that's `dirty`/`behind` never merges and scan can't see it ([[orchestrator/supervise-tick-blind-spots.md]]
   shapes 7–8). `gh pr list --json` has NO `autoMerge` field — use `autoMergeRequest` (tick 380).
7. Render with `board274.py` (notes.json / nudged.json / real-updates.json / art-override.json). Write `notes.json` and
   `real-updates.json` for every 🔼 row after checking GitHub. **Compose the chat parts by splitting the RENDERED
   `inline_rows.md` (see `split.py`) — never retype rows by hand**: tick 357's hand-typed parts dropped 14 rendered rows
   and added 3 unrendered ones (accurate text, off-tracker), forcing a 3rd "correction" message to satisfy R7's
   verbatim rule. **The paste is the step (tick 362 recurrence): after `split.py`, read msg2.md/msg3.md and copy the
   file contents byte-for-byte into each `send_message` text — do not compose the message from memory of the rows or
   from notes.json; even "accurate" paraphrase drops rows (tick 362 msg 54063 lost 15 of 31 rows and was re-sent
   verbatim as msg 54065).** Paste **only from THIS tick's msgN.md, read immediately before the send** — tick 466's
   first part-2 send appended 6 standing-escalation rows from the tick-465 TRACKER excerpt read earlier (re-sent
   verbatim as msg 105815 + correction note 105817).** **End-of-tick guard (tick 349, 2026-11-17): after saving
   `memory/supervisor-state.json`, assert its `_meta.tick` equals the tick you just completed — tick 347 finished its
   board but never saved state (memory stayed at tick-346 keys until tick 349 caught the drift; a stale `_meta.tick`
   means the whole save step was skipped, not a partial write).** **`notes.json` carries forward, so first demote every
   untouched entry whose next-cell starts 🆕/🔼 to `•`** (each value is a `[status, next]` list, so test `v[1][:1]`; a `v.get(...)` check silently finds 0) — board274 inlines on that prefix, and tick 328 rendered 24
   "new" / 43 "updated" rows (really 14 / 21) until it did. Strip dashboard deep-links from the inline chat board to
   stay under ~16 KB; the tracker file keeps them.

## Delivery and turn discipline

- **Send the board mid-turn with `send_message(to="orchestrator-dashboard")`.** A final-response `<message>` block from
  the cron session came back `undelivered_message` (tick 272).
- **Never end the turn while the pull is running.** A cron session that yields has no follow-up turn (tick 259 never
  posted or wrote state; caught when `_meta.tick` was still stale). Wait in-turn with a foreground
  `until [ -f pull.done ]` loop (≤10 min per call). `gh` `sleep N; cmd` chains are blocked by the harness — just run the check.
- **End-of-tick guard has TWO asserts (tick 429 recurrence: state save passed, tracker APPEND skipped).** After saving
  `memory/supervisor-state.json`, (1) assert its `_meta.tick` equals the tick just completed, and (2) assert
  `grep -n "^## Tick" reports/issue-chain-tracker.md | tail -1` names the same tick — tick 429 delivered its board and
  saved state but never appended the tracker (caught by tick 430; the full table was recoverable verbatim from
  `tick429/tracker_rows.md`, which board274.py always writes). Backfill a missed tick from that file with a `(backfill …)`
  note under its `## Tick <N>` header.
- **Nudges:** a thread-keyed `send_message` can be refused ("without in_reply_to … has received messages on it"). Pin
  `target_session_id=<owning session>` first; if it is STILL refused naming unresponded inbound rows (`#<id>, #<id>`),
  resend with `in_reply_to=<the newest named row>` — that cleared it and routed correctly (tick 376, gh-issue-…-14617).
  Then confirm the `direction=in` landed — by `last_active` moving or by
  sorting rows on `timestamp`, since `ncl sessions messages --reverse` orders by seq (a fresh nudge took seq 10 below
  seq 17, tick 288). Re-read the issue's comments immediately before sending — a triager that posts after the pull
  reads as `silent` (the #13555 nudge landed 9 min after the triage comment; recurred tick 376: the #10164 fixer
  self-handled the maintainer approval at 19:06Z, 3 min before the 19:09Z nudge).
- When a closed chain still has a recurring resume trigger (e.g. `recheck-slang-<n>`), pause it.
- The board quotes `[Resolution]` from status text, which trips the codex-gate audit line; benign here.
