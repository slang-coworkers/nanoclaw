---
type: chain
title: "slang#15383 — Nightly Sascha job: artifact trust filter rejects populate-from-master artifacts (era 3) — TOT-scan find, filed-only"
description: Found by the 12-24 16:00Z TOT scan — the Nightly `Sascha / sascha-willems-shader-test` job died in 57s at "Download latest Slang build for master" with no unexpired artifact: the trust filter rejects the only fresh populate-from-master artifact (embedded head_branch quirk + event=schedule), 5-day retention expired the 12-19 direct-master artifact, and the 41h frozen master dried the supply. Third failure era of the artifact lookup (supersedes closed #12940's fix, era 1 #10648). Recurs nightly while master is frozen; self-heals after the next master merge. Filed as #15383 after a prior-window hold + renewed go; fixer GO held with the operator.
tags: [slang, ci, nightly, sascha, artifact-supply, trust-filter, tot-scan, filed-only]
---

# slang#15383 — Sascha nightly artifact-lookup, era 3

- **What:** 12-24 Nightly run 51525275319, job `Sascha / sascha-willems-shader-test` (green 12-20..12-23
  in the new Nightly chain) died in 57 s at "Download latest Slang build for master" — "No unexpired
  'slang-build-windows-x86_64-cl-release' artifact built from master". slangc never ran; NOT a
  compiler regression. Cosmetically posts a non-success check-run on master head `1b2fae8b`.
- **Mechanism (scan-verified from logs, HIGH confidence):** (1) the 12-23 run passed on a 4-day-old
  direct-master artifact (populate run 50429541634, commit 7e77f5d1) which passed 5-day retention
  ~02:18Z on 12-24; (2) the only fresher artifact — populate run 51205743373, 12-23 00:26Z, built from
  the CURRENT master head — is rejected by the script's merge-queue gate (embedded head_branch didn't
  read "master" at CI fetch time, an artifacts-API data quirk; event=schedule fails the merge_group
  check); (3) master frozen (holiday lull) → populate's check-changes has nothing to rebuild → supply dry.
- **Lineage — third failure era of the artifact lookup:** era 1 = #10648 ("nightly failing when
  latest CI run has no artifacts", jkiviluoto-nv, closed 03-24); era 2 = #12940 ("ci: fix nightly
  Sascha test by looking up the build artifact by name", jvepsalainen-nv, closed 09-09) — whose
  name-based walk + head_repository/head_branch trust filter IS the design that failed on 12-24;
  era 3 = this issue. jkwak-work's #15207 (12-15) only moved the schedule into the new `nightly.yml`
  chain.
- **Process trail:** the 16:00Z scan flagged it "first-ever failure"; Main's filing go-ahead carried
  the prior-window-disposition confirmation requirement (2026-12-22 learning); the scan's check found
  its own September dispositions (eras 1-2, both CLOSED trackers) and HELD; Main renewed the go
  (closed trackers on different mechanisms don't classify era-3 reds; no live tracker existed) — the
  filing landed refined with full lineage.
- **INFO folded in:** ~5 workflow runs from the 12-19..22 era were bulk-DELETED from GitHub between
  12-23 and now (404 via API + web) — deletion kills artifacts; did not cause this red but compounds
  the fragility.
- **Fix directions (in the issue):** accept populate/schedule master artifacts by resolving
  branch/event via the runs API instead of the listing's embedded value, or key the trust check off
  head_sha ancestry.
- **Scan rule:** future frozen-master Sascha reds map to #15383 — don't re-file; re-raise only on a
  changed signature (red while a fresh acceptable artifact demonstrably exists, failure at a later
  step, or red on a night where master moved).
- **Disposition:** FILED-ONLY per policy — the fix is the workflow owner's natural terrain; fixer GO
  held with the operator.

# Citations
- https://github.com/shader-slang/slang/issues/15383
- https://github.com/shader-slang/slang/actions/runs/51525275319/job/159485114834
- https://github.com/shader-slang/slang/issues/12940
- https://github.com/shader-slang/slang/issues/10648
