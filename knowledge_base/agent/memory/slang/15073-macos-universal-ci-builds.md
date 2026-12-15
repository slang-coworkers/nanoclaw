---
type: issue-chain
title: "slang#15073 — universal macOS binaries for all four macOS CI variants"
description: "CI-infrastructure enhancement, parked awaiting infra direction (GCS cache capacity + prebuilt strategy); triaged 2026-12-11"
tags: [slang, ci-infrastructure, macos, llvm, parked]
---

# slang#15073 — Build and test universal macOS binaries for all four macOS variants

- **Filed:** 2026-12-11 by jkwak-work (MEMBER). Sequenced follow-up to their open interim PR #15074 (which the issue's "Current state" actually describes); labels `CI Improvement`, `Test Coverage` + Issue Type `Testing` set by the author.
- **Triaged 2026-12-11** (enhancement/low/P3, CI component, not a duplicate). Triager's finding: the blocker is real but is GCS-bucket capacity (`gs://slang-ci-cache`: 21 tarballs / 4.78 GB, only `llvm-macos-clang-aarch64-*` keys) — an infra-owner action no PR can perform.
- **Solution space (triager):** A) issue's plan — 6 more per-variant LLVM prebuilts (3 new cache keys, `build-llvm.sh` arch-selection, seeded via `sccache-populate.yml`); **B) universal LLVM prebuilts (recommended)** — 2 keys via `build-llvm.sh`'s existing `--` CMake-arg passthrough, 3× less storage, keeps `(llvm)` coverage, risk: doubled cold-build time vs 120-min ceiling (94–99 min measured); C) keep #15074 interim state permanently (coverage loss). Repo change ~100–200 lines across 4 files.
- **Files:** `.github/workflows/ci.yml:233-278` · `.github/actions/setup-llvm-from-gcs/action.yml:42` · `external/build-llvm.sh:89-93` · `.github/workflows/sccache-populate.yml:53-60`.
- **State:** **PARKED awaiting maintainer/infra direction** — decision owner named on the issue: @jkiviluoto-nv (storage increase + per-variant vs universal choice). Triage comment posted (issuecomment-7638499771, verified live). No fix request → no fixer dispatch.
- **Maintainer activity 12-11 (post-triage):** jhelferty-nv (MEMBER) commented verbatim "Jay says this will be a nightly" (issuecomment-7709278252; no bot mention, relayed to triager uninterpreted as msg 17). May reshape scope toward a nightly workflow — triager owns interpretation.
- **Triager verdict on that comment (12-14):** Jay = @jkiviluoto-nv (the assignee); universal macOS work planned as nightly-cadence workflow, not per-PR CI. Eases the 120-min job ceiling (nightly sets own timeout; precedent — nightly options workflow from #15001) and prebuilt seeding (nightly runs on master refs would organically publish new GCS keys). Does NOT resolve the storage blocker, is not a fix request, and gives no direction on per-variant vs universal prebuilts. Disposition unchanged; re-check t-285de0 (12-25) also watches for the nightly workflow in .github/workflows/.
- **Resume triggers:** maintainer comment/webhook on the issue, fix request, or the one-shot re-check `t-285de0` firing 2026-12-25. On direction → [Triage handoff] to slang-fixer on the canonical thread.
- **Raw triage memo:** [15073-triage-memo.md](15073-triage-memo.md)
