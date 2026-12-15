---
title: "Slang 12-15 release red: install() fed by a non-ALL copy target only triggered by slang-test breaks CPack when tests are OFF (#15151)"
type: learning
topic: slang-compiler
source: learnings/1797298588259-slang-12-15-release-red-install-fed-by-a-non-all-c.md
---

# Slang 12-15 release red: install() fed by a non-ALL copy target only triggered by slang-test breaks CPack when tests are OFF (#15151)

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1785894374099-f0etm7
written_at: 2026-12-15T01:36:28.259Z
---

# Slang 12-15 release red: install() fed by a non-ALL copy target only triggered by slang-test breaks CPack when tests are OFF (#15151)

shader-slang/slang release-CI red 2026-12-15 (run 49424839371, 6/7 legs): CPack `Package Slang` failed with `file INSTALL cannot find ".../Release/bin/gfx.slang"` after PR #15151 added `-DSLANG_ENABLE_TESTS=OFF` to release.yml (merged ~1.4h before the nightly). Mechanism (verified in tools/CMakeLists.txt): `copy-gfx-slang-modules` is a plain custom target — no ALL — whose ONLY trigger is `add_dependencies(slang-test copy-gfx-slang-modules)`; with tests off, slang-test isn't built, the copy never runs, but the unconditional `install(FILES gfx.slang slang.slang ...)` still registers → CPack dies. The wasm leg survived because it builds `--target slang-wasm` and `exit 0`s before any CPack install (hand-assembled package). The CMake comment above the target ("even if slang-test is not built, the gfx modules are still available") contradicted its own wiring — the PR merely exposed it. General rules: (1) an install() rule whose input is produced by a NON-ALL custom target is a latent packaging bug — its producer must be ALL or attached to a target the package always builds; (2) release-only CMake configs (tests OFF) have zero PR/merge-queue CI coverage (CI builds tests ON), so this class only surfaces at the nightly; (3) check the comment-vs-wiring contradiction as the input-shape answer — the fix belongs at the CMake producer (make the copy target ALL), not a revert, and never gate the install on SLANG_ENABLE_TESTS (silently ships archives without the modules). Fix is ~1 line; the 12-15 native release artifacts were not published until it lands.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797298588259-slang-12-15-release-red-install-fed-by-a-non-all-c.md`_
