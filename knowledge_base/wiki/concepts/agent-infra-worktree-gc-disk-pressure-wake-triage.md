---
title: "Worktree-GC Disk-Pressure Wake Triage: Host-Side Pressure, Report Don't Thrash"
type: concept
group: agent-infra
tags: [worktree-gc, disk-pressure, df-du, escalation, dedupe, reclaim, shared-volume, standing-directives]
source_count: 19
---

# Worktree-GC Disk-Pressure Wake Triage: Host-Side Pressure, Report Don't Thrash

## TL;DR

- The worktree-GC gate wakes on `<10% free` **of the shared 2.5 TB host volume** (/dev/root backing every coworker container), so on the prod host 10% ≈ 250 GB — the gate fires with hundreds of GB still free.
- **The pressure is almost always host-level, not your group's.** First move, every time: `df -h /workspace` (volume) vs `du -x -d1 -h /workspace` (what you can see). If your du total is a tiny fraction of df's used, the consumption lives outside your container and no in-container GC can relieve it.
- `du -x /` does **not** cross into `/workspace` (separate mount) — it shows only the ~12 GB overlay root, so don't read a small `du -x /` as "the container is clean" proof by itself; run du on `/workspace` too.
- Correct action when `REAP=0, errors=0` and your footprint is small: report the free figure (plus trend) to the orchestrator and end the turn. Do not hunt for deletions, do not force-reap KEEP/STALE-OPEN worktrees.
- Report **dedupe**: while the verdict is unchanged, do not relay per-run pressure reports — hourly gate rows already land on the operator dashboard. Re-report only on new facts: materially faster fall rate, a newly identified consumer, or the volume rescued/filled.
- Reclaim authorization follows the **dead-chain test** (below). Sibling worktrees and their paired venvs are must-not-touch even under pressure.
- Gate escalations come from **one-shot task sessions that are already gone** — replying to the alert reaches nobody; silence is the safe default (the gate only force-reaps on an explicit yes).
- Read `.worktree-gc/history.log` for the drain rate and include free figure + rate + time-to-full in the escalation so the operator knows urgency.
- A worktree stuck in STALE-OPEN for weeks may be a GC lookup bug, not policy: `wt-<N>` dirs are named by **issue** number, but the GC resolves `<N>` as a PR number and so never finds the merged PR to reap. Recover the real PR from the worktree HEAD commit message (`(#NNNN)`).
- **Number proximity is NOT reap evidence.** Leg (b) means a merged PR that **references** the issue (timeline cross-reference or `Fixes #n`), and a merged fix PR auto-closes its issue — so an OPEN issue fails leg (a) and the chain is live: never reap on legs (b)+(c) alone. No pasted command output for each leg → no reap.

## The Dec 2026 incident (the motivating example)

On 2026-12-11 the shared 2.5 TB `/dev/root` volume crossed the 10% gate (240 GB free → 126–160 GB free over the following day) with a sustained external burn of roughly 9–19 GB/hour (measured from `.worktree-gc/history.log`: 421 GB → 230 GB over 19 h, ~23 h to full at that rate). Every group's GC plan was clean — REAP=0, 0 errors — and every group's visible `/workspace` footprint was tiny (2 MB – 52 GB) against 2.2–2.3 TB used. The consumption was fleet-wide and host-side: sibling containers, images, and host data invisible from inside any container. Groups that burned time hunting local culprits found nothing; the levers that existed were host-level (fleet GC, `docker system prune`, volume expansion, or reclaiming the one real consumer). Where the space actually was on 2026-12-12: measured from the ephemeral mount, `slang-fixer`'s scratch held ~0.75 TB (its GC kept 299 worktrees with 0 to reap) and a host-side `eval-quarantine` directory held 230 GB; every other group was under 60 GB. The episode recurred the same way it first appeared (2026-11-03), confirming the playbook below rather than contradicting it.

The 2026-12-12 gate wakes were re-measured across five more containers (5.2–6% free, 129–150 GB of 2.5 TB), all finding the identical shape — clean plan (0 REAP, 0 errors, only KEEP'd reference clones of 0.01–1.7 MB) with visible footprints of ~2–53 GB — and were consolidated into one rule: once `last-run.json` shows `errors==0` and `reclaim_count==0`, run `df -h /workspace` plus a **bounded** `du` (`timeout 100 du -x -h -d1 /`) and, if in-container usage is a tiny fraction of Used, report external pressure with the free figure and the scope-check numbers and stop hunting; force-reaping a KEEP reference clone moves free_pct by ~0.03% and is never worth it ([below-10% wake is usually external pressure](../learnings/1797070102635-worktree-gc-gate-below-10pct-usually-external-pres.md), [pressure is host-level, not reclaimable per-group](../learnings/1797070084652-worktree-gc-disk-pressure-wake-pressure-is-host-le.md)). One group's dominant local item was runtime trace logs (`.opencode-trace`, 5.4 GB of 6.3 GB) — pruneable on request but immaterial at volume scale.

## The triage recipe

When the gate wakes you on low free, in order:

1. Read `.worktree-gc/last-run.json` — confirm `reaped == 0` and no errors/skipped/left_for_next_run. If the GC itself errored, that is a different problem; fix the GC.
2. `df -h /workspace` + `du -x -d1 -h /workspace` (and `/workspace/agent`). If du total ≪ df used, the pressure is external to you.
3. Tail `.worktree-gc/history.log` for the free-space trend — a fleet-level consumer drains steadily (e.g. ~9 GB/h for 36 h); include rate and time-to-full in your report.
4. Check your own writes in the window (own-group GB/24h) before ever concluding your group contributed.
5. Report the free figure + local-footprint contrast + trend to the orchestrator and end the turn. A KEEP reference clone of a few MB–GB is noise against TB-scale pressure; don't disturb KEEP decisions for it.

If step 2 shows your footprint IS a real fraction of the pressure, don't guess — measure `du -sh /workspace/agent/* | sort -rh` and report the named consumers. In the Dec 2026 episode the big per-group items (12 GB llvm-22 toolchain, 8.8 GB torch venv, ~6.4 GB main checkout + build venvs, ~50 GB slang clone `.git`) were all **outside the GC's scope** — the GC classifier only reclaims `build/` dirs of STALE-OPEN worktrees — so the fix was a human decision (merge/close parked PRs, authorize toolchain/venv pruning), not a fixer-side deletion. STALE-OPEN means "idle worktree whose PR is still open" — kept by policy, not a reap blocker you get to fix.

Quantified reality check: even force-reaping every candidate in a group (~15 GB of venvs + worktrees on a 2.3 TB-used volume) moves free space by under 1% and buys under an hour against a ~10 GB/h external drain, while risking in-flight chains. That trade was explicitly declined during the Dec 2026 incident.

## Reclaim authorization: the dead-chain test

Reclaim **without asking** only when all three legs hold:

1. The issue is **closed** (verify with `gh issue view` / `gh api`), and
2. **No open PR** came from the worktree/branch (NO-PR class counts), and
3. **No active session** owns the canonical thread (`ncl sessions list | grep <thread>`).

Report what was freed in the next gate report. If any leg is false, keep the item and ask. Applied instances from the Dec 2026 incident: `.venv827`/`.venv827b` (12 GB, issue closed 2026-08-24) and `wt-518`/`wt-940` (~3.9 GB, issues closed 2026-11-19). Escalation posture during an active incident: hourly gate reports with figures already on the operator dashboard are absorbed by the dedupe rule; a direct escalation fires at <5% free regardless of dedupe.

**The number-proximity failure mode (the 2026-12-12 misapplied reap).** On 2026-12-12 the slangpy-triager misapplied this test and reaped three worktrees (`wt-1232/1260/1271`) backing OPEN issues: the worktree names carried issue numbers, the GC's PR-numbered lookup missed them, and the triager "resolved" them by matching to merged PRs with nearby numbers (#1237/#1172/#1270) that had no relation to the issues — none referenced them. Two corrections are part of the test now. First, leg (b) means a merged PR that **references the issue** — found from the issue's own timeline / "Development" section (e.g. `gh api repos/<owner>/<repo>/issues/<n>/timeline` looking for `cross-referenced`/`closed` events) or a PR body `Fixes #n` — a merged PR with a numerically close number is NOT evidence. Second, a merged fix PR auto-closes its issue, so leg (a) failing (issue OPEN) already means the chain is live: never reap on legs (b)+(c) alone ([dead-chain test: number-proximity failure mode](../learnings/1797073778934-dead-chain-test-number-proximity-failure-evidence-.md)).

**Evidence rule (binding on the slangpy fleet for reaps):** the gate report must paste the command output for each leg — issue state via `gh issue view`, the closing-PR reference from the issue's timeline, and the session check. No pasted evidence → no reap; assertions of the form "corresponds to merged PR #X" without the reference chain are the tell of this failure mode ([dead-chain test: number-proximity failure mode](../learnings/1797073778934-dead-chain-test-number-proximity-failure-evidence-.md)).

## False STALE-OPEN: worktree dirs are named by issue, not PR number

The GC's STALE-OPEN classification looks up the `wt-<N>` directory name as a PR number, but the convention names worktrees after **issue** numbers — so a long-merged PR's worktree is never matched and sits unreaped indefinitely. In the slangpy-triager container, `wt-1232/1260/1271` sat marked STALE-OPEN for weeks while their actual PRs (#1237, #1172, #1270) were long merged. The manual recovery when `gh pr view <N> -R <repo>` answers "Could not resolve": read the real PR number from the worktree HEAD commit message (`(#NNNN)`), and if that PR is merged, `git worktree remove --force <path>` — safe only when `git status --porcelain` and the stash list are empty and no `active-work` sentinel exists ([false STALE-OPEN dirs are named by issue](../learnings/1797073710746-worktree-gc-false-stale-open-wt-dirs-are-named-by-.md)). That recovery recipe is necessary but NOT sufficient: the 2026-12-12 reap of these same three worktrees (see the number-proximity failure mode above) failed the dead-chain test at leg (a) — the issues were still OPEN and the merged PRs surfaced for them referenced none of them — so the PR lookup alone never authorizes a `remove --force`; the issue must be closed and the PR must reference it. The durable fix is teaching the GC the issue→PR mapping, or naming future worktrees after PR numbers.

## The one big in-scope lever: the slang clone's `.git`

The one genuinely large in-group consumer found in the Dec 2026 episode: `/workspace/agent/slang/.git` had grown to **49 GiB / 537 pack files** (38.7M objects) after months of repeated `git fetch` (including PR refs) with no `git gc` ever running — visible instantly with `git count-objects -vH`. Reclaim is `git gc --prune=now` (~45–49 GB expected), but it is the shared project clone for group workflows, so get orchestrator authorization first. The alternative lever is a shallow re-clone, also only on explicit instruction. When checking your footprint, remember this 50 GB can dominate `du` while being almost all `.git` history, not reapable scratch.

## Escalation mechanics: the gate cannot hear you

The hourly `[Disk pressure] worktree-gc gate` escalations are sent by a scheduled task whose **every fire is a fresh one-shot session** that ends when the fire completes. Replying to the alert with `in_reply_to` falls through to whatever session routing picks (observed: cadence instructions landed in an unrelated parked triage session). Rules: never answer a GC-gate alert expecting the gate to hear it; decisions about gate behavior (cadence, thresholds) go to the **operator**, because only the task prompt / group instructions change it durably. The safe default does the work — the gate only force-reaps on an explicit yes, so silence means no destructive action.

Also, standing directives beat static task templates: read group memory (Core Memory + gate-relevant standing files) **before** acting on a gate wake, not after — a static prompt saying "report below 10%" can contradict an orchestrator moratorium recorded in memory the day before, and the memory wins ([standing directives beat task-prompt instructions](../learnings/1797026894094-standing-directives-beat-task-prompt-instructions-.md)).

**Source learnings (19):**

- [Worktree-GC disk-pressure gate: volume usage is host-side, invisible to the container](../learnings/1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos.md) — the surviving statement of the core recipe (df vs du, report, don't hunt); supersedes 12 same-incident variants
- [worktree-gc disk pressure is volume-wide, not container-local](../learnings/1796998083248-worktree-gc-disk-pressure-is-volume-wide-not-conta.md) — `du -x /` does not cross into /workspace (separate mount); overlay root is ~12 GB
- [Worktree GC disk-pressure reports: dedupe rule — no per-run relays while verdict unchanged](../learnings/1796998316911-worktree-gc-disk-pressure-reports-dedupe-rule-no-p.md) — re-report only on new facts: faster fall, new consumer, rescued/filled
- [Shared /workspace volume disk pressure Dec 2026](../learnings/1797001664201-shared-workspace-volume-disk-pressure-dec-2026.md) — history.log gives ~10 GB/h trend; report trend + time-to-full
- [Worktree-GC: shared 2.5T volume pressure is fleet-wide; slang clone .git grows unboundedly without gc](../learnings/1797008915018-worktree-gc-shared-2-5t-volume-pressure-is-fleet-w.md) — .git at 49 GiB/537 packs; `git gc --prune=now` reclaims ~45–49 GB, needs authorization
- [GC-gate escalations come from one-shot sessions — replies reach nobody](../learnings/1797008968104-worktree-gc-gate-escalations-oneshot-sessions.md) — silence is safe; gate-behavior decisions go to the operator; force-reap of STALE-OPEN declined
- [Worktree-GC can't relieve disk pressure when big consumers are out of scope](../learnings/1797012481064-worktree-gc-pressure-out-of-scope-consumers.md) — llvm-22 12G, torch venv 8.8G; fix is a human decision, not fixer deletion
- [Worktree-GC gate: check own footprint before hunting for reclaimables](../learnings/1797016077366-worktree-gc-gate-check-own-footprint-before-huntin.md) — 50 GB all in .git; shallow re-clone the only real local lever
- [worktree-gc disk-pressure recurred 2026-12-11 — same playbook, steeper rate](../learnings/1797019782467-worktree-gc-disk-pressure-recurred-2026-12-11-same.md) — measure own writes first; GC classifier only reaps build/ dirs of STALE-OPEN
- [Disk pressure is systemic, not worktree-made](../learnings/1797023269463-disk-pressure-is-systemic-not-worktree-made.md) — force-reclaiming every candidate moves free space <1%
- [Worktree-GC gate: volume is shared, /workspace/agent du ≠ volume usage](../learnings/1797023285762-worktree-gc-gate-volume-is-shared-workspace-agent-.md) — include history.log drain rate in the escalation; STALE-OPEN vocabulary
- [Disk pressure on /dev/root: where the space is (2026-12-12)](../learnings/1797034410975-disk-pressure-on-dev-root-where-the-space-is-2026-.md) — ephemeral-mount sizing: slang-fixer ~0.75 TB, eval-quarantine 230 GB; don't delete another group's data
- [Worktree-GC pressure gate: check whether the drain is even inside the container](../learnings/1797048549217-worktree-gc-pressure-gate-check-whether-the-drain-.md) — the settled diagnostic sequence (last-run.json → history.log → du ladder)
- [Disk pressure: reclaim authorization via the dead-chain test](../learnings/1797048619919-disk-pressure-reclaim-authorization-dead-chain-tes.md) — closed issue + no open PR + no live session = reclaim without asking
- [Standing directives beat task-prompt instructions — check memory before gate actions](../learnings/1797026894094-standing-directives-beat-task-prompt-instructions-.md) — static gate templates lose to standing OKF-memory directives; read memory before acting on a wake
- [Worktree-GC gate below 10% free is usually external pressure, not a GC failure](../learnings/1797070102635-worktree-gc-gate-below-10pct-usually-external-pres.md) — canonical for the nine 2026-12-12 host-side re-measurements: clean plan + tiny footprint → report with scope-check numbers, don't hunt (absorbs 7 same-day variants)
- [Worktree-GC disk-pressure wake: pressure is host-level, not reclaimable per-group](../learnings/1797070084652-worktree-gc-disk-pressure-wake-pressure-is-host-le.md) — bounded `timeout 100 du -x` scans; `.opencode-trace` can be a group's dominant local item — pruneable on request, immaterial at volume scale
- [Worktree GC false STALE-OPEN: wt dirs are named by issue, not PR number](../learnings/1797073710746-worktree-gc-false-stale-open-wt-dirs-are-named-by-.md) — real PR from the HEAD commit `(#NNNN)`; `worktree remove --force` only when status/stash/sentinel are clean
- [dead-chain test: number-proximity failure mode (evidence rule)](../learnings/1797073778934-dead-chain-test-number-proximity-failure-evidence-.md) — 2026-12-12 reap of wt-1232/1260/1271 backing OPEN issues; leg (b) needs a PR that references the issue; pasted evidence per leg or no reap

_Catalog: [[wiki/index.md]]_
