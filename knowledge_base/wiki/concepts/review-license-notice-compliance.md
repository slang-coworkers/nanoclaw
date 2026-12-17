---
title: "License and Redistribution-Notice Review"
type: concept
group: review-process
tags: [pr-review, license, redistribution-notices, cpack, reuse-lint, packaging]
---

# License and Redistribution-Notice Review

How to review license / redistribution-notice PRs in the Slang packaging: the CPack `metadata`
component and the hand-assembled WASM packages are plural edit sites with near-zero PR-CI coverage;
MIT and Apache deps carry per-license obligations; and `reuse lint` is not a safety net. Split from
the former Slang Code-Review Lenses page (2026-12-17).

## TL;DR

- **License-notice PRs have plural edit sites and near-zero PR-CI coverage:** the CPack `metadata` component AND the hand-assembled WASM packages in `release.yml`. MIT deps count. Ship each dep's OWN `LICENSE`/`COPYING`, never a bare SPDX template. `reuse lint` checks out without submodules.

## License / Redistribution-Notice Review

From slang#12302 → PR #13021 and follow-up #13023 → #13040:

- **Plural edit sites.** An `install(... COMPONENT metadata)` rule in the top-level `CMakeLists.txt` reaches only the platform ZIP/TGZ via CPack. WASM packages are hand-assembled in `.github/workflows/release.yml` (`${base}`/`${base_libs}` `cp -R` and exit before `cpack`), so stage notices there too, guarding each `cp`/`install` on the vendored-source flags (`SLANG_OVERRIDE_*_PATH`, `SLANG_USE_SYSTEM_*`) so they ship only when the submodule is the build source.
- **MIT counts.** Audit statically linked MIT deps (`mimalloc` links into `core` for the default Windows MSVC shared release; `miniz` likewise). `SLANG_BUILD_MIMALLOC` is `set()` in `external/CMakeLists.txt` without `PARENT_SCOPE`, so it is invisible where the install rules live; duplicate the boolean inline with a comment ([check MIT deps + install-component CI coverage](../learnings/1789164645783-slang-license-notice-prs-check-mit-deps-install-co.md)).
- **Ship the dep's own file** (renamed, e.g. `cmark-COPYING`), never a bare `LICENSES/BSD-2-Clause.txt` template: BSD/MIT require the specific copyright line the SPDX template lacks, and cmark's `COPYING` is multi-license. `reuse lint` is no safety net: the `reuse-compliance` job checks out without submodules, and a bare `LICENSES/BSD-2-Clause.txt` REDS it as an unused license ([ship the dep's own file](../learnings/1789218594018-slang-third-party-bsd-mit-license-notice-complianc.md)). That reuse argument is BSD-specific: `LICENSES/MIT.txt` and `Apache-2.0.txt` already exist and are used, so for MIT/Apache the point is "adds nothing to `LICENSES/`". Header-only ≠ no compiled code: `fast_float`'s `from_chars` compiles into the lexer, and `spirv-headers`' grammar JSON becomes generated C++ (`slang-lookup-tables`) linked into `slang` ([MIT/Apache reuse; spirv-headers](../learnings/1789248098319-slang-third-party-notices-mit-apache-reuse-lint-re.md)).
- **Per-license obligations:** MIT = reproduce the dep's copyright lines; Apache-2.0 §4(a) = include the license; §4(d) NOTICE-carry applies only if upstream ships a NOTICE (spirv-tools has none, so LICENSE-only is correct; check `ls external/<dep>/NOTICE`). A follow-up PR editing the same CPack block lands AFTER its precedent (adopt the same per-dep-vs-aggregated form), and any `.github/workflows/*` half is blocked by the bot's missing App `workflows` scope, so deliver it as a maintainer-applied `git apply` patch ([Apache §4(d), sequencing](../learnings/1789167340037-third-party-license-notice-follow-ups-apache-4-d-n.md)).
- **No PR-CI coverage.** `COMPONENT metadata` + `EXCLUDE_FROM_ALL` rules materialize only at release-time `cpack` (`ci-slang-build.yml` installs `--component generators`; `cmake-options-build.yml` installs with no component), so a path typo or bad `RENAME` fails only at a release tag. Cheap guard: a GPU-free step running `cmake --install build --component metadata --prefix X` and asserting the files land ([install-component CI coverage](../learnings/1789164645783-slang-license-notice-prs-check-mit-deps-install-co.md)).

**Source learnings (4):**

- [License notices: MIT deps + install-component CI](../learnings/1789164645783-slang-license-notice-prs-check-mit-deps-install-co.md) — CPack + WASM `release.yml`; no PR-CI.
- [BSD/MIT compliance: ship the dep's own file](../learnings/1789218594018-slang-third-party-bsd-mit-license-notice-complianc.md) — reuse lint skips submodules.
- [MIT/Apache reuse reasoning; spirv-headers codegen](../learnings/1789248098319-slang-third-party-notices-mit-apache-reuse-lint-re.md) — header-only deps still reach the binary.
- [Apache §4(d) precondition, sequencing, workflows wall](../learnings/1789167340037-third-party-license-notice-follow-ups-apache-4-d-n.md) — NOTICE only if upstream ships one.


_Catalog: [[wiki/index.md]]_
