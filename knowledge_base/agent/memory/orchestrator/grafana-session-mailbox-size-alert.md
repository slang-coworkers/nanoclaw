---
type: reference
title: Grafana "session mailbox over 1 GB" alert — parked warning
description: Recurring Grafana warning about the largest session DB (2.04 GB, static). Investigated 12-09; parked; re-raise only on material growth or real disk pressure.
---

# Grafana session-mailbox-size alert

Sibling alert with the same absorb pattern: **"issue supervisor has not completed a tick in 4 hours"** races in-flight ticks on quiet evenings — the gate stays off ~3.5–4h between ticks when nothing needs a nudge, and the alert fires at hour 4 while the just-woken tick is mid-pipeline. Seen 2026-12-10 18:06Z (tick 478, recorded msg #517919, RESOLVED 18:31Z) and 22:06Z (tick 479, recorded msg #517979). **Check procedure: `ls -dt /workspace/agent/tickNNN` + `stat` the newest payload files — if files are seconds old, a tick is in flight; never start a second one (state/dir collision). Absorb identical firings silently; act only if NO tick dir is in progress.**

- **Alert:** "NanoClaw session mailbox over 1 GB (warning)" — largest session DB reported as **2,186,379,264 bytes (~2.04 GB)**.
- **Firings seen:** 2026-12-09 08:28Z (msg #517564), 14:33Z (#517620), 20:38Z (#517708), 2026-12-10 02:38Z (#517774) — **6h cadence confirmed, identical byte count all four times**; the DB has not grown in 18+ h. Pure noise on a static DB. (Stop logging individual refires; this count stays at 4.)
- **Alert-tuning ask posted 20:38Z (msg #517709):** raise the 1 GB threshold (e.g. 4 GB) or silence until host-side prune; non-blocking, operator may leave as-is. Absorb future identical refires silently.
- **Investigation (08:28Z):** disk healthy (2.5T volume, 68% used, 817G free); session DBs are host-side, not measurable from the container; prime suspect is the long-lived dashboard DM session `sess-1776713576150-9fon2n` (already flagged in memory as oversized). No in-scope fix: `ncl sessions` is read-only, no prune/compact verb.
- **Operator:** asked via decision card at 08:33Z (no-action / host-side prune / raise threshold) — timed out unanswered. Recorded on the dashboard board, msg #517571.
- **Disposition: PARKED as warning; alert-tuning ask posted (msg #517709).** Re-raise to the operator only if (a) the byte count grows materially or (b) real disk pressure appears. Future refires at the same byte count are absorbed silently — no post, no card.
