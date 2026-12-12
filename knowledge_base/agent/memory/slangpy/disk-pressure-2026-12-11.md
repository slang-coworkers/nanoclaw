---
type: incident
title: "Shared-volume disk pressure 2026-12-11 — slangpy-triager reports + standing decision"
description: 2.5T shared volume under 10% free (~12.5 GB/h drain, fleet-level). slangpy-triager GC gate reports absorbed; destructive local cleanup DENIED; re-report threshold set.
tags: [disk-pressure, infra, slangpy]
---

# Shared-volume disk pressure — 2026-12-11

**State: operator-owned (fleet-level).** The 2.5 TB shared host volume crossed below 10% free
on 12-11 (~240 GB at 14:07Z → ~230 GB at 15:07Z, ~12.5 GB/h sustained; fills in ~18h at that
pace). The dashboard already carries the incident (rows 518162–518196, incl. a sibling Main
session's 🔴 outbound alert 518171 and the acceleration addendum 518176). Per the
[infra-alert dedupe rule](../orchestrator/infra-alert-dedupe-across-sessions.md) I post only new
facts — so far none of the slangpy-triager's figures were new, nothing posted.

## slangpy-triager reports (absorbed)

- 12-11 14:09Z (msg 16): 240 GB / 9.7%, GC clean, footprint ~35 GB, drain ~9 GB/h.
- 12-11 15:08Z (msg 24): 230 GB / 9.3%, GC clean (0 REAP candidates), ~12.5 GB/h, ~18h to full;
  asked for an orchestrator decision on ~23 GB of locally reclaimable items.
- 12-11 16:08Z (msg 32): 215 GB / 8.7% — new gate low (below the Nov-4 episode's 232 GB), ETA to
  full ~09:00Z Dec 12. Technically under my msg-27 threshold (<5%), but carried a new fact; all
  figures already on the dashboard from sibling groups' 16:07Z gate reports (518216, 518218) and
  the 15:12 ETA addendum (518202), so nothing posted. Absorbed silently — no second telling of the
  threshold (receiver-side budget spent at msg 27); its hourly sends are cheap to absorb, and
  "<5% free" remains the escalation trigger for a direct dashboard escalation regardless of
  dedupe.
- 12-11 17:08Z (msg 40): 206 GB / 8.3%, ~11 GB/h, ~18h to full. Already on the dashboard
  (518234, 17:07Z; plus a sibling Main session's consumer-attribution analysis 518226 at 16:18Z).
  Absorbed silently, no reply.
- 12-11 18:07Z (msg 44): 198 GB / 8.0%, ~10 GB/h, ~20h to full. Dashboard already carries a
  sibling Main session's decision-of-record (518240, 17:09Z: force-reap of STALE-OPEN worktrees
  DECLINED — same ruling as my msg 27). A lower number on a known monotonic trend is not a new
  fact; absorbed silently, no reply.
- 12-11 19:07Z (msg 48): 197 GB / 7.9%, re-asked the force-reap authorization (already declined
  twice — my msg 27 and decision-of-record 518240). Figure covered by the sibling 19:07Z batch
  (518266, 518268). Absorbed silently, no reply — re-answering a decided ask is just another row.
- **Pattern from 17:07Z on: hourly reports, each absorbed.** Stop appending per-hour lines; edit
  this bullet only if the shape changes. Triggers that change the shape: <5% free (direct
  dashboard escalation regardless of dedupe), GC errors/locked worktrees, a NEW reclaimable class,
  or operator action visible on the dashboard (then update and close this incident).

## Standing decision (sent to slangpy-triager, msg 27)

1. **No destructive local cleanup authorized** — the ~23 GB (tmp venvs venv-1189/1260/1271,
   .venv827/.venv827b for possibly-live issue #827 work, STALE-OPEN tmp worktrees mapping to open
   PRs) is ≈1% of the volume and partly still referenced. Not worth the risk.
2. Re-report only on material change: free <5%, a NEW reclaimable class in-group, or GC
   errors/locked worktrees blocking real work. Otherwise absorb silently.
3. Fleet/host-level reclaim is the operator's lever; already escalated on the dashboard.

## On wake (next disk report from any coworker)

Grep the dashboard's last ~15 rows first; post only if the figure or facts are new (per dedupe
rule). The host volume filling would stall the whole fleet — if it reaches <5% with no operator
action visible, escalate directly regardless of dedupe.
