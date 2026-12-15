---
type: chain
description: "Human-filed (jkwak-work, MEMBER, self-assigned, 'CI Improvement' label) 12-12 16:49Z: measured request to raise the repo GitHub Actions cache limit above 10 GB — Request A 20 GB (~$0.70/mo) vs B 30 GB (~$1.40/mo) + budget. TRIAGED 16:53Z enhancement/CI/P2 (cmt 7655950598): all numbers verified against live cache API (10,953,312,584 B / 22 caches at triage time, two generations coexist, LRU evictions of windows-cl-x86_64-debug + macos27-universal-debug confirmed), cost arithmetic exact, GB-vs-GiB answered (docs: binary). PARKED for org-owner/billing approval; repo-side work items 2–5 ready for fixer only on maintainer direction + fix request. Triager one-shot re-check 12-19 10:00 UTC."
tags: [ci, github-actions, sccache, cache-limit, cost-approval]
resource: raw/triage-15095.md
---

# shader-slang/slang#15095 — raise the Actions cache limit above 10 GB (usage, estimate, cost)

**12-12 16:49Z issue_opened → `slang-triager` on `gh-issue-shader-slang/slang-15095` (session 18ucec).**
R6: no hold — self-assignment by the author is not a stand-down. Memory grep on 15095: only false
substring hits. Sessions check: the sole session on the canonical thread was my own webhook bubble
(sess-…-p2mw9b, seq-2 inbound = this webhook) — no sibling owner. 👀 posted (reaction 742099303).

## What the issue asks

Not a code bug: a CI-infrastructure **cost-approval request** to org owners, collecting measured
Actions-cache usage (10.34 GB / 21 caches at filing; full) and a per-key sccache size-estimate table.

- **Request A — 20 GB** (~$0.70/mo): two generations of all CI builds with Slang sources cached
  (estimate 18.7 GiB). Triage-recommended.
- **Request B — 30 GB** (~$1.40/mo): A + LLVM objects of all platforms (estimate 23–27 GiB); only
  worth it if LLVM sccache caching (#15073 follow-on) lands.
- Theoretical max 84 GiB ($5.18/mo) is an upper bound, not a forecast.
- GitHub bills hourly peak, not the limit; a budget makes the cache read-only when spent.

## Triage findings (verified)

- Live cache API already past the issue's snapshot: 10,953,312,584 bytes / 22 caches (vs
  10,342,754,054 / 21 at filing); two generations coexist (pre/post-#15091 keys) and
  `windows-cl-x86_64-debug` + `macos27-universal-debug` keys already LRU-evicted — "cache is
  full" confirmed.
- Estimate-table arithmetic exact (9,572 MiB → 18.7 GiB two-gen; $0.61/$0.70/$1.40/$2.24/$5.18
  all recompute); pricing mechanics verified against GitHub billing docs + Nov-2025 changelog.
- Open Q4 answered by docs: GitHub storage GB is binary (GiB), so the issue's GiB=GB treatment is
  exactly right for billing.
- Workflow facts verified: 18-key CONFIGS at sccache-populate.yml:88-107 (no deletion step),
  `SLANG_INTERNAL_CACHE_SLANG_SOURCES=OFF` in exactly ci-slang-build.yml:232 /
  ci-slang-static.yml:120 / ci-slang-build-container.yml:143, SCCACHE_CACHE_SIZE=2G at
  setup-sccache/action.yml:147, run 48962342207 exists.
- Post-#15091 caches byte-identical in size to pre-#15091 ones (old objects persist in restored
  dirs) — supports the issue's estimate method.

## Disposition

PARKED for direction — approving the limit/budget is an **org-owner/billing-owner decision**,
outside bot authority; no fixer handoff (host requires a maintainer fix request). Supervisor-state
journaled `maintainer-driving` (12-12 16:58Z). Repo-side work items 2–5 (~100–150 lines, one PR or
2-step stack) ready for `slang-fixer` only after a maintainer gives direction **and** asks for a fix.

## Chain state

- Triage comment: https://github.com/shader-slang/slang/issues/15095#issuecomment-7655950598
  (verified posted by nv-slang-bot).
- **12-14 07:25Z bot mention** (cmt 7690954863, jkiviluoto-nv): sccache-eviction measurement data
  for Linux x86_64 Release — 400M cap evicts 1,161/2,525 objects on the first read-only lookup
  (preprocessor cache sits under the object root and the root scan counts both); object-only
  restore at 400M keeps 99.88% hits; 2G cap keeps 99.92%. Routed to the triager session 18ucec
  (msg id 27, delivery verified seq 12) with `<github-post-authorized />`. Data, not A/B direction —
  disposition unchanged. (Turn processing was nudged by supervisor tick 489 after a 12-14 07:26Z
  provider failure left the webhook unhandled.)
- Triager handled the mention 12-14 09:08Z: bot reply posted + verified
  (https://github.com/shader-slang/slang/issues/15095#issuecomment-7693293093, nv-slang-bot).
  Assessment revised: eviction-on-restore mechanic confirmed from sccache v0.15.0 source
  (LruDiskCache init scan walks the whole root incl. preprocessor/ and LRU-evicts to
  SCCACHE_CACHE_SIZE at lazy init); the issue's linux-gcc-x86_64-release estimate row is
  understated — measured third-party-only seed (ca892bb4, post-#15091) is ~510 MiB (376 obj +
  134 pp), lifting two generations 18.7 → ≥ ~19.0 GiB (≈$0.63/mo); Request A still covers it,
  headroom ~1.0 GiB. Fixer constraints recorded: SCCACHE_CACHE_SIZE must stay ≥ restored
  obj+pp total; objects-only saves are a ~26%/key lever. Disposition unchanged.
- **12-14 12:45Z bot mention** (cmt 7699337181, jkiviluoto-nv): announced two human draft PRs
  following up the measurements — #15130 (object-only sccache cache for linux-gcc-x86_64-release,
  400M cap kept; hit rate 63.5%→99.8%, build 8m28s→3m44s, archive 377.0→350.3 MiB) and #15132
  (sccache 0.21.0 shared installer; per-platform object-only warm comparisons). Verified live:
  both open drafts by jkiviluoto-nv. Routed to triager session 18ucec (msg id 33 → its seq 16;
  host required in_reply_to=30 to answer the unresponded report row). Human PRs — own webhook
  routing when events fire on them; no fixer dispatch.
- Triager fold-in 12-14 12:49Z (bot reply cmt 7699440683, verified): #15130 mechanically sound
  (SCCACHE_ARCHIVE_PATH hex-shard glob, ~376 MiB objects fit 400M cap, 99.8% hits); #15132 does
  NOT fix eviction-on-restore (v0.21.0 disk.rs still roots preprocessor/ under the object root,
  same max_size) — complementary, costs one cold reseed per key. **Material: the "cache is full"
  premise is no longer live** — #15116 (sccache-prune per-config old-key deletion), #15124
  (per-key SCCACHE_CACHE_SIZE caps sized from #15095 measurements +5%, Slang-source caching
  re-enabled, sanitizer key wired), #15127 (no DXC source builds) all merged on master; live
  usage 12-14 reads ~4.47 GB (39 caches) vs 10.95 GB on 12-12; steady state projected ~5.1 GiB
  once the Windows /d1trimfile change (work item 4) lands. The A/B request may be moot or reduce
  to headroom — owner's call; triager's reply frames it that way. Disposition unchanged.
- **12-14 13:21Z bot mention** (cmt 7700306135, jkiviluoto-nv): explicit question — "how does
  above merged changes affect cache hit rates and build times?" Routed to triager session 18ucec
  (msg id 39 → its seq 22, delivery verified) with post authorization; substantive GitHub reply
  owed by the triager.
- Triager answered the question 12-14 13:24Z (bot reply cmt 7700362569, verified): pre/post-merge
  receipts from sccache-populate warm restores — release build 15m42s (12-13) → 6m12s (12-14),
  debug 17m11s → 2m20s; #15124's re-enabled source caching dominates, #15116 prune = hit-rate
  floor, caps speed-neutral except the objects+pp>cap cliff (release eviction-trimmed today —
  #15130 recovers it; asan 14 MiB over cap; linux x64 debug 540/575M, macOS aarch64 debug
  506/525M thin margins), #15127 = denominator shift. Caveat noted: runs ~16h apart, direction
  consistent with controlled measurements.
- **12-14 18:26Z bot mention** (cmt 7709520187, jkwak-work, issue author): fresh CI receipts from
  run 49351054211 (#15138, slang-emit-spirv.cpp only) — per-job hit rates 7.5%–99.7%; Windows ~39%
  explained by #15088's /d1trimfile removal landing between populate and this run (586 hits =
  externals only, self-heals next populate); low Linux/macOS rates fit the eviction-on-restore
  cliff (jobs at 100% of cap where objects+pp exceed it; linux debug x86_64 at 100% but 99.7%
  hits — under the cliff). Proposed next step: show-stats before/after on macOS / Linux aarch64.
  Routed to triager session 18ucec (msg id 45 → its seq 26, verified). Disposition unchanged.
- Triager fold-in 12-14 18:28Z (bot reply cmt 7709590533, verified): cliff is design-wide; extended
  mechanism — the preprocessor cache is a SEPARATE LRU with the same max_size, so saved archives
  trend toward ~2× the key's cap while restore/in-build enforce 1× on the combined tree; once
  obj+pp crosses the cap, in-build make_space evicts needed objects and misses cascade (macOS
  debug 7.5% ≈ total compile count); populate reproduces the bad state (restores parent key under
  same cap). Collapsed keys all at 100% of limit = the tell. Fix classes: generalize #15130's
  object-only archive to every key, or re-size caps to objects+measured pp (du the shard dirs —
  no compile needed). #15088 (Windows /d1trimfile removal, work item 4) merged 12-14 16:56Z —
  Windows 39% rows are the flags-changed transient; next populate reseeds toward 675M/500M caps,
  steady state ~4.5 → ~5.4 GiB (still under free 10 GB). windows-cl-aarch64 keys now exist.
  Watch list: asan 14 MiB over cap, wasm 296/300 zero margin, linux x86_64 debug at-cap-healthy.
  Verdict: the caps work is now about hit rates, not the repo limit; org A/B gate stands.
- **12-14 19:03Z — ISSUE CLOSED by the author** (jkwak-work, cmt 7710574706): "the focus is no
  longer about raising the cache limit … utilize 10GB better with assigning the max limit to each
  build configuration." The org-owner A/B gate is dissolved — resolved per-key cap sizing, 10 GB
  retained. Closing mention routed to triager session 18ucec (msg id 51 → its seq 32, verified):
  final ack optional, cancel the moot Dec-19 re-check task, mark chain Terminal. Chain was never
  ours to close (maintainer-only) — author's action, correctly so.
- Triager one-shot re-check scheduled 2026-12-19 10:00 UTC (ncl task recheck-15095-cache-limi-f4d0
  in the slang-triager group — invisible to my `ncl tasks list`, per the group-scoping hazard);
  prompt updated to cover PR merge state + fresh usage. **CANCELLATION requested 12-14 19:04Z
  (issue closed).**
- Related chains: #15089 (same author, sccache scoping — merged PR #15091 is why the "Now" column
  reads stale), #15090 (second-repo cache proposal — the decision forks overlap), #15073
  (blocked BY this).

## Terminal (12-14 19:04Z)

**Issue closed by its author — resolved by maintainer design, not by a bot fix chain.** No fixer
was ever dispatched; all triage outputs were verification + analysis. The repo landed #15116
(per-config prune), #15124 (per-key caps from this issue's measurements + Slang-source caching),
#15127 (no DXC builds), #15088 (Windows /d1trimfile removal); measured steady state (~4.5 GiB,
~5.4 GiB after Windows reseed) fits the free 10 GB. Org A/B gate dissolved — no limit raise,
no budget.

- Triager closing ack posted + verified: cmt 7710598343 (nv-slang-bot, 19:04:45Z).
- Dec-19 re-check task recheck-15095-cache-limi-f4d0 cancelled by the triager (moot).
- Residue for any follow-on: per-key caps are systematically under-sized where preprocessor data
  rides in the archive (collapsed keys at 100% of cap; macOS debug 7.5% hits); fix classes and the
  compile-free du diagnostic are on record in triager cmt 7709590533 + shared learnings. Human
  drafts #15130 (object-only archive — the template) and #15132 (sccache 0.21.0) sit with
  jkiviluoto-nv; a maintainer fix request there would be a fresh chain.
- Operator notified of the closure 12-14 (dashboard note). Chain record closed.

## Sessions

| Role | Session | Group |
| --- | --- | --- |
| Orch (webhook bubble) | sess-1797094173066-p2mw9b | main |
| Triage | sess-1797094215489-18ucec | slang-triager |
