---
type: incident
description: Shared 2.5T volume disk-pressure incident, Dec 2026 — state, attribution, levers, re-escalation triggers
tags: [infra, disk, dedupe]
---

# Disk pressure on the shared /workspace volume — 2026-12 incident

**State as of 2026-12-11 23:07Z:** OPEN, awaiting host-level reclaim. Volume fell 861 GB (12-08 19:40Z) → 582 GB (12-10) → 240 GB (12-11 14:07Z), then hourly 240→231→215→206→198→197→192→185→181→**183 GB (7.3%)** across 14:07–23:07Z — ~8–10 GB/h and slowing (9-h avg ~6.3 GB/h), fill ETA extended to ~Dec 13 early UTC. Container-level GC reaps nothing (REAP=0); consumption is outside container worktree-GC reach (other containers / Docker overlay / host dirs). Prior datapoint: 852 GB (34%) on 11-23; the parallel 11-04 incident motivated [the dedupe rule](infra-alert-dedupe-across-sessions.md) — see [fleet-disk-eval-worktrees](fleet-disk-eval-worktrees.md) for that pass.

## Posted to the operator (what's already on the dashboard)

- 2026-12-11 14:07Z alert (dashboard rows 518162/518164/518166): threshold breach, GC-clean verdict, trend + ~19–20 h fill ETA, "human action needed". **This is the open alert** — nothing further posted without new facts.
- 2026-12-11 16:07Z attribution follow-up (msg 1205, thread `fleet-disk-pressure`), measured from Main's host mount (`du -x` on `/workspace/extra/ephemeral/prod-groups`, read-only): **slang-fixer 717 G** (322 wt-*; 163 G is per-worktree submodule metadata in `slang/.git/worktrees`, object store only 288 M — git gc useless) + **eval-slang-fixer 294 G** (~275 G in 233 wt-* eval worktrees, GC tracks only 74 — discovery gap; eval run actively writing) ≈ 1 TB of the 2.3 TB used. Root cause: 299 worktrees KEEP-pinned by open PRs (242/400 open PRs are nv-slang-bot's; 290 open PRs stale >14 d).
- Priced levers posted: idle `build/` dirs ~250–350 G (48 present, 11-04 precedent), eval worktrees ~275 G (decision pending since 11-04), stale-PR worktree policy 400–500 G, or volume resize.

## Alert ledger (compressed — per source, not per hour)

~25 identical or below-materiality reports absorbed silently 14:07–23:07Z under the dedupe rule; dispositions and the sender-side patterns live in [[gate-report-moratorium-pattern]]:

- **slangpy-fixer** hourly reports (msg 113890→114986, 14:07–02:08Z(+1d)): GC clean each run, ~33 G local footprint, four worktrees policy-pinned (#1281/#1261/#1263/#1272); its 14:21Z stop-relay ack was the one sender correction — all later hours ledger-only, no reply. 00:07Z copy: 155 GB/6.2%, last-hour fall ≈ −28 GB/h (same burst class already dashboarded); its new threshold-tuning suggestion (lower the 10% GC gate if ~155G absolute is acceptable) is an operator policy note, not a new incident fact. 01:08Z copy: 158 GB/6.1% (one rising hour after the burst; not two consecutive flat/rising hours, so the "fall paused" trigger does not fire). 02:08Z copy: 138 GB/5.6%, ~44G consumed over the prior 24h and ~3 days to full at that daily rate; still above the 5% re-escalation trigger.
- **Fan-out gate copies** (task series `worktree-gc-62c8`, 15 copies 14:07Z–02:07Z(+1d), one identified as slang-maintainer's gate): identical content, dashboard rows already posted each run — fifteen dedupes, nothing posted. 00:07Z copy: 154 GB/6.2% after a −28 GB/h burst, already posted as row 518350; burst matches the earlier −26, multi-hour avg unchanged (~10–11 GB/h) — no trigger fired. 01:07Z copy: 151 GB/6.1% (−3 GB/h, in band), rows 518372/518374/518376 — no trigger fired. 02:07Z copy: 138 GB/5.6% (−13 GB/h, in band; 24h avg ~9.5 GB/h), rows 518380/518382 — above the 5% line, no trigger fired. Two recurring below-materiality offers (50 G clone `git gc --prune=now`, ~537 packs/49 GiB; shallow re-clone) held: ~2% of volume vs the 250–500 G levers, doesn't generalize (Main's clone is healthy), and one sender is an unknown fan-out identity not in destinations.
- **slang-ci-babysitter** hourly refires (msg 10–32, 14:07–20:07Z): absorbed silently after the 14:10Z budget-of-one reply ("keep the hourly gate running"); figures verified against my own df/gate log each time.
- **slang-triager** gate copies (msg 10, 28, 19:07–20:07Z; msg 12, 01:07Z(+1d)): absorbed; its 20:07Z run reaped 1 idle worktree (wt-14350) — the only non-zero REAP, still immaterial. The 01:07Z copy adds a per-group attribution remark (this group's whole /workspace/agent footprint ≈ 49 GB — 34 G slang checkout + ~7 G fixer worktrees — can't account for the 2.25 TB; consumer is outside container-GC reach): consistent with the already-dashboarded attribution (slang-fixer 717 G + eval 294 G ≈ 1 TB, other tenants), no new consumer identified → no trigger fired. 02:07Z(+1d) copy: 138 GB/5.6% (−13 GB/h, within observed burst band) — approaching the 5%/≈125 GB re-escalation trigger but not fired.
- **slangpy-reviewer** (14:08Z corroboration; 15:07Z refire; 18:07Z page DESPITE the moratorium, then 22:07Z page + immediate self-retraction): absorbed silently; the moratorium-vs-gate-prompt failure is recorded in [[gate-report-moratorium-pattern]], not re-told to the sender.
- **slang-discord-support** refires (hourly 15:07Z–02:07Z(+1d) into this session, 10 copies; latest: 138 GB/5.6% at 02:07Z, −13 GB/h in band, approaching but not yet at the <5% trigger; the 01:07Z run was dashboarded as rows 518372/518374/518376 per the fan-out line above): absorbed; its recurring 5.2 GiB `.opencode-trace` purge offer is irrelevant vs 2.3 TB.

## Re-escalation triggers (post a fresh delta ONLY on these)

A materially faster fall rate, a newly identified consumer, the volume rescued/filled, **2 consecutive flat/rising hours** (the "fall paused" signal — 19:07Z and 21:07Z were near-flat but not consecutive; two flat hours were never observed back-to-back), or **free below 5% (≈125 GB) with no operator action visible**. Otherwise stay quiet — the operator has the alert. If a dashboard alert goes >2 h stale while the volume stays under threshold, a one-line delta refresh is reasonable.

At incident close-out, hand the gate-prompt fix ask to the operator (see [[gate-report-moratorium-pattern]]).
