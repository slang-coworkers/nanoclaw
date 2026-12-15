---
type: triage
---
# Triage: shader-slang/slang#15095 — CI: raise the Actions cache limit above 10 GB (usage, estimate and cost for approval)
Date: 2026-12-12 | Category: enhancement (CI-infrastructure approval request) | Severity: medium | Priority: P2 | Component: CI

## What's being requested
Not a code bug: an approval request to raise the repo's GitHub Actions cache limit above the free 10 GB
(Request A = 20 GB, ≤$0.70/mo; Request B = 30 GB, ≤$1.40/mo), backed by measured usage, a per-key size
estimate table, and a "work needed if approved" list (eviction step, re-enable Slang-source caching,
/d1trimfile handling, new populate jobs). Decision owner: org owner / billing owner (outside bot authority).

## Verification results (2026-12-12 ~17:20 UTC)
- cache/usage API: 10,953,312,584 bytes (10.95 GB) / 22 active caches — grew past the issue's
  10,342,754,054 / 21 snapshot. actions/caches list: 27 entries (26 sccache + 1 MaterialX) ≈ 10.6 GiB.
  Endpoints lag each other (usage updates within hours).
- Two generations coexist (keys on commits 3c16e929 pre-#15091 and 5a1a7b3c post-#15091);
  windows-cl-x86_64-debug + macos27-universal-debug keys from the issue table already evicted
  → "nothing deletes old keys" + LRU eviction pressure confirmed; PR builds already losing caches.
- Post-#15091 caches byte-identical in size to pre-#15091 (e.g. linux-gcc-aarch64-debug
  506,489,586 vs 506,509,250 bytes): the flag works but restored dirs retain old objects;
  sizes converge to estimates only as generations turn over.
- Arithmetic exact: estimate column 9,572 MiB = 9.35 GiB; 2 gens = 18.7 GiB; costs recompute
  ($0.61 / $0.70 / $1.40 / $2.24 / $5.18); 10,342,754,054 B = 10.34 GB = 9.63 GiB; Linux x86_64
  caches at 1,956 MiB = SCCACHE_CACHE_SIZE=2G limit (.github/actions/setup-sccache/action.yml:147,165).
- Pricing verified (billing docs + Nov-2025 changelog): $0.07/GB/mo Actions-cache SKU; hourly-peak
  (GB-hours) billing; charged ONLY after an admin raises the limit; budget spent → cache read-only
  till next cycle; eviction is least-recently-used.
- Open Q4 ANSWERED by docs: GitHub storage GB is binary (1 GB = 2^30 B = GiB) → issue's GiB=GB
  treatment is exactly right for billing.
- Workflow facts verified: 18-key CONFIGS at .github/workflows/sccache-populate.yml:88-107; no
  deletion step (existence check only, line 114); SLANG_INTERNAL_CACHE_SLANG_SOURCES=OFF in exactly
  ci-slang-build.yml:232, ci-slang-static.yml:120, ci-slang-build-container.yml:143; sanitizer
  asan-v2 key separate; CI run 48962342207 exists (merge_group 2026-12-10/12, success).
- Nits: (a) "deletes the oldest" is precisely LRU; (b) (size−10)×$0.07 is steady-state — GB-hours
  means transient peaks cost only while they exist; (c) admins also control a cache retention-limit
  policy (default 7 days after last access) — an additional lever the issue doesn't mention.

## Solution space (if approved — repo-side work only)
- A: approve 20 GB + add eviction step (work item 2). Covers 18.7 GiB 2-gen estimate with ~1.3 GiB headroom.
- B: approve 30 GB + A, only needed if LLVM Option 2 (sccache for LLVM, +4.6–8 GiB) lands.
- Retention-limit knob: org admin could shorten cache retention instead of raising size — cheaper
  but more cold builds; not recommended over A.

## Recommended path
Approve Request A + work item 2 (eviction step in sccache-populate.yml) first; defer B until the
LLVM-caching decision (#15073/#15092). Repo-side work items 2–5 ≈ 100–150 lines total → one PR or a
2-step stack (eviction step first). Fixer repro: gh api repos/shader-slang/slang/actions/caches.
Acceptance: populate run saves new-gen keys and deletes >N-day-old sccache- keys; cache usage stays
under the approved limit; no PR build loses its cache for current-generation keys.

## Routing
Parked — awaiting org-owner/maintainer decision (A vs B + budget). No fixer handoff (host requires a
maintainer fix request). One-shot re-check ~7 days. Label/Type untouched (author is MEMBER, self-applied
"CI Improvement" label; Type=Feature already set).

## Sources
- GitHub billing docs (actions cache SKU, hourly-peak, binary GB) + Nov-20-2025 changelog (limit/budget/retention policies, read-only on spent budget, LRU eviction)
- Live cache API snapshot 2026-12-12 17:20 UTC; local checkout master 8c6d11d
- DeepWiki: sccache-populate runs every 30 min / push; key scheme sccache-{os}-{compiler}-{platform}-{config}-{sha}; no deletion mechanism
- Related: #15073 (blocked by this), #15090 (alt: second repo), #15091 (merged, shrank Linux/macOS caches), #15085
