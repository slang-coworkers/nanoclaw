---
type: runbook
description: supervisor-state merge, scan and board-render pitfalls of the /supervise-issues tick — delta overcounting, key-by-key merge, mid-tick edits, bare-string values, hand-journaled chains, missed outbound, split.py multi-part composition (ticks 269-450).
---

supervisor-state merge and scan quirks. Parent: [[orchestrator/supervise-tick-pull-pitfalls.md]].

- **scan's `delta=updated` overcounts** when a cache refresh moves stamps backwards (tick 269: 59 raw → 20 real). Filter
  real updates by activity after the previous pull's start (`real-why.json`). It can also be entirely real (tick 276).
- **Merge state key-by-key:** scan's `state` drops closed chains, so after writing it back, re-add every pre-tick key
  the scan omitted (tick 284: 9 closed keys would have been lost).
- **A Main session can edit an existing key's `disposition` mid-tick, and scan's `state` silently reverts it** — scan copies the disposition from the pre-tick state, so `out[k].update(scan[k])` overwrites the live edit (tick 335: #14053's 12:00Z ready-flip disposition). Merge onto the live file, then for every key where live ≠ pre-tick, re-apply the live fields that changed.
- **Not every state value is a dict:** `gh-issue-shader-slang/slang-12432_note` is a bare string, so a key-by-key merge that does `dict(old).update(new)` crashes. Merge dicts, assign anything else verbatim (tick 306).
- **A Main session can journal a new chain into `supervisor-state.json` between ticks** (tick 331: #14398 written 03:30Z with a disposition). scan then reports it `updated`, not `new`; diff the state's keys against the previous tick's `state-final.json` and count such keys as 🆕 (force it with a 🆕 `notes.json` entry).
- **When building the board message, append the 🔼 rows to the 🆕 table with no blank line in between** — a blank line ends the markdown table and the 🔼 rows render as raw pipes (caught before sending, tick 331).
- **New-chain diff must union `_archived`.** State has ~830 top-level keys plus ~1,260 in `_archived`; diffing threads
  against top-level keys alone reports ~1,250 false "new" chains. Sub-thread sessions (`…-<n>/<suffix>`) need a
  `subthread:` journal entry by hand — scan never creates one (tick 288).

- **A brand-new chain's mid-turn outbound can be missed by 2+ pulls (tick 380, #14652):** the lo-cache reuses the
  prior tick's `our_last_outbound` whenever the chain's session set and per-session `last_active` are unchanged —
  but `ncl`'s `last_active` does **not** move on an outbound-only message (fixer "⚙️ build" ack at 02:13Z, session
  last_active stayed 01:54:13Z), so the pull kept serving 01:55:24Z and scan read the chain as silent. Both the
  03:00 gate and the full scan flagged it. Fix: before dispositioning a fixer-no-PR nudge as genuine, read the
  owning fixer session's transcript (`ncl sessions messages <id> --reverse --limit 3`) — the outbound is there,
  and record `advisory:fixer-active` for one tick. **(2026-12-11: the lo-cache is retired with the private pull —
  this exact mechanism is gone — but the verification habit stands: the same stale-read class is what produced
  the wrong "phantom gate flag" readings of ticks 456–482.)**
- **Tick 385: a `notes.json` demote pass that only mutates the dict in memory is lost** — it must end in `json.dump`, or the stale 🔼 markers resurface in the next board render (#10232/#13973, caught at review).
- **Re-read the copied `notes.json` BEFORE rewriting it** (tick 437, 12-04): sibling Main sessions edit notes.json after
  the previous tick with richer entries than the carried copy; an over-shallow overwrite dropped their 14256/14263/
  14277/14278 updates and they had to be re-merged by hand. Carry the file, then diff it against the tick's fresh copy
  and keep the sibling entries that post-date the last tick.
- **split.py multi-part board messages: compose `m3` from the b-overflow rows and rewrite the msg2 header** (ticks 445/449,
  both fixed and verified byte-for-byte against the delivered files). `m3=''` meant b-overflow rows were never written to
  msg3.md — a b=1 row (slangpy#1232) was silently dropped from chat and had to be recovered from inline_rows.md; and the
  msg2 header said 2/2 even when m3 was non-empty (now rewritten to 2/3, idempotent). The byte-for-byte board check before
  delivery is what catches this class — ticks 444 and earlier escaped only because b=0.
- **The 🆕/🔼 marker must lead the NEXT cell (`v[1]`), not `v[0]`** (tick 447, self-caught before delivery): split.py's
  last-cell detection and board274 priority read the marker from the next cell, so a marker in `v[0]` renders 0 new/upd
  in the split.
- **A `terminal:superseded` disp-override re-flags the chain as `action=nudge`** (tick 450, #14118): the override expires
  the self-stop on an issue that is still open. Revert the override and overlay the live sibling-written state entry
  (`lastState terminal`) at save time instead; archival happens next tick.
- **Sibling Main sessions write `memory/supervisor-state.json` mid-tick, not just between ticks** (tick 464: a 17:15
  sibling write landed during a 17:01–17:20 tick). Before saving, diff the live file against the pre-tick copy and
  preserve fresher sibling keys — tick 464 kept the sibling's 17:15 #14687 disposition (saipraveenb25 approval 12-09)
  over the scan's 17:01-pull value.
- **`notes.json` note text can quote PRIOR-DAY timestamps** (tick 464: "17:08Z" written by a Dec-8 tick sat unchanged
  in the carried file): verify every 🔼 candidate against live GitHub anyway — #13747's real today-delta was a NEW
  rebase ask 16:43Z under a stale-looking note.
