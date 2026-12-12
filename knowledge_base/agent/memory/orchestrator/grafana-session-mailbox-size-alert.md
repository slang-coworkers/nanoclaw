---
type: reference
title: Grafana "session mailbox over 1 GB" alert — parked warning
description: Recurring Grafana warning about the largest session DB (2.04 GB, static). Investigated 12-09; parked; re-raise only on material growth or real disk pressure.
---

# Grafana session-mailbox-size alert

Sibling alert with the same absorb pattern: **"issue supervisor has not completed a tick in 4 hours"** — THREE shapes now distinguished. (1) In-flight race: a tick is mid-pipeline when the alert fires (12-10 18:06Z/22:06Z, 12-11 02:06Z/06:06Z). (2) Wedged scheduler: the hourly gate task dropped fires (12-11 morning; watchdog's escalation + forced `ncl tasks run` covered it). (3) **Healthy-idle (12-11 21:26Z, msg #518301): the gate fires hourly and correctly evaluates `wake=false` (flagged=0) — the supervisor is designed to sleep when quiet, and the 4h threshold pages on every quiet stretch.** Check procedure: `ls -dt /workspace/agent/tickNNN` for an in-flight tick (never start a second); if none, read `tail /workspace/agent/.supervise-gate/history.log` — recent hourly `wake=false` rows mean healthy-idle, absorb silently; a gap in the LOG (no hourly rows) means the scheduler is wedged — force `ncl tasks run task-1780670816061-rgq8eo` and escalate host-side. Alert-tuning ask extended at msg #518301: raise this threshold toward the 12h full-pass cadence.

- **Alert:** "NanoClaw session mailbox over 1 GB (warning)" — largest session DB reported as **2,186,379,264 bytes (~2.04 GB)**.
- **Firings seen:** 2026-12-09 08:28Z (msg #517564), 14:33Z (#517620), 20:38Z (#517708), 2026-12-10 02:38Z (#517774) — **6h cadence confirmed, identical byte count all four times**; the DB has not grown in 18+ h. Pure noise on a static DB. (Stop logging individual refires; this count stays at 4.)
- **Alert-tuning ask posted 20:38Z (msg #517709):** raise the 1 GB threshold (e.g. 4 GB) or silence until host-side prune; non-blocking, operator may leave as-is. Absorb future identical refires silently.
- **Investigation (08:28Z):** disk healthy (2.5T volume, 68% used, 817G free); session DBs are host-side, not measurable from the container; prime suspect is the long-lived dashboard DM session `sess-1776713576150-9fon2n` (already flagged in memory as oversized). No in-scope fix: `ncl sessions` is read-only, no prune/compact verb.
- **Operator:** asked via decision card at 08:33Z (no-action / host-side prune / raise threshold) — timed out unanswered. Recorded on the dashboard board, msg #517571.
- **Disposition: PARKED as warning; alert-tuning ask posted (msg #517709).** Re-raise to the operator only if (a) the byte count grows materially or (b) real disk pressure appears. Future refires at the same byte count are absorbed silently — no post, no card.
