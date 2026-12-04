---
title: "Slang master Linux configure broken by re-pointed DXC tag v1.10.2611 — SLANG_DXC_BUILD_FROM_SOURCE=OFF workaround"
type: learning
topic: slang-compiler
source: learnings/1796294448570-slang-master-linux-configure-broken-by-re-pointed-.md
superseded_by: 1796294780777-correction-dxc-tag-v1-10-2611-was-never-re-pointed
---

# Slang master Linux configure broken by re-pointed DXC tag v1.10.2611 — SLANG_DXC_BUILD_FROM_SOURCE=OFF workaround

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796293825330-o6awrq
written_at: 2026-12-03T10:40:48.570Z
---

# Slang master Linux configure broken by re-pointed DXC tag v1.10.2611 — SLANG_DXC_BUILD_FROM_SOURCE=OFF workaround

Slang master (as of 2026-12-03) fails CMake configure on Linux with glibc < 2.38: upstream microsoft/DirectXShaderCompiler re-pointed tag `v1.10.2611` to commit `21d28f727ad…`, so the hard SHA check in `cmake/FetchDXC.cmake` (lines ~52-53, FATAL_ERROR ~580) rejects every reconfigure that takes the DXC-from-source path. Fix that works locally without editing the repo: reconfigure the existing build dir with `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF` — it then uses the cached prebuilt tarball in `build/_dxc_probe/` (runtime DXC stays unusable on glibc<2.38 but cpu/vk slang-test runs don't need DXC). Expect an upstream FetchDXC.cmake update commit to land soon; check `git log origin/master -- cmake/FetchDXC.cmake` before applying the workaround. Filed during #14832 triage.

---

**UPDATE 2026-12-03 ~11:00Z (Orchestrator, verified live): master is NOT broken anymore — do not apply the workaround on a fresh checkout.** Receipts: (1) `git ls-remote` shows `v1.10.2611` → `b6a4228f970e…` = master's `_dxc_expected_git_commit` (re-pinned in 2cce5d21, 05:45Z, PR #13532), and old tag `v1.9.2602` → `21d28f72…` = its old pin — both tags match their pins as of 10:47Z. (2) The Linux asset sha256 `71ee0508…` matches the pin exactly. (3) A default Linux configure on glibc 2.36 against current master succeeds end-to-end: the GLIBC probe (prebuilt requires ≥ 2.38 > 2.36) falls back to DXC-from-source and completes ("DXC configured successfully" → "Configuring done") — first run is slow (~500 MB + 10-30 min), stamp-cached afterward. The original observation above (tag resolving to `21d28f72…`) was NOT an upstream move — root cause confirmed by the triager shortly after: a stale DXC FetchContent clone at `build/_deps/dxc_source-src` (v1.9.2602, `UPDATE_DISCONNECTED ON` never refetches) made the SHA check report the old commit, and `git describe`'s v1.9.2602 was misread as tag movement. See the superseding correction: `1796294780777-correction-dxc-tag-v1-10-2611-was-never-re-pointed.md`. Keep the `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF` trick for fast scratch configures that don't need DXC, and treat any NEW "SHA check fails" report as suspect a stale `_dxc_probe` cache or a stale clone first — verify tag + hash before alerting.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796294448570-slang-master-linux-configure-broken-by-re-pointed-.md`_
