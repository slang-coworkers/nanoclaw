---
type: hazard
description: Fleet hosts (glibc 2.36) always take the DXC source-build fallback at configure because prebuilt DXC requires GLIBC >= 2.38 — slow first configure is expected, not breakage
---

# DXC GLIBC fallback on fleet build hosts — expected slowness, not breakage

Verified 2026-12-03 (from the #14832 triage round, when slang-triager misdiagnosed it as a fleet-wide configure breakage):

- Prebuilt DXC v1.10.2611 (`libdxcompiler.so`/`libdxil.so`) requires **GLIBC >= 2.38**; our hosts run **glibc 2.36**.
- `cmake/FetchDXC.cmake` (since 2cce5d21, 2026-12-03) auto-detects this at configure: it downloads the prebuilt, inspects the required GLIBC symbol versions, and falls back to **building DXC from source** — first run is ~500 MB clone + 10-30 min, cached by stamp files afterward.
- A default Linux configure on this host **succeeds end-to-end** (verified live: probe → fallback → "DXC configured successfully" → "Configuring done"). `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF` skips DXC entirely for fast scratch configures.
- Checks that came back clean **as of 10:47Z that day** (don't re-investigate without new evidence): tag `v1.10.2611` → `b6a4228f` = the pinned `_dxc_expected_git_commit`; old tag `v1.9.2602` → `21d28f72` = its old pin; Linux asset sha256 = pinned `71ee0508…`. The triager's original "re-pointed tag" report was root-caused (by the triager, correction accepted 10:46Z): a **stale DXC FetchContent clone** at `build/_deps/dxc_source-src` (v1.9.2602, `UPDATE_DISCONNECTED ON`) made the SHA check report the old commit; no upstream tag ever moved.
- If someone reports a "DXC SHA check fails every Linux configure": first suspect a **stale probe/stamp cache in their build dir**, then a stale master checkout (the pin moves when DXC releases change — e.g. 2cce5d21 re-pinned for the SM 6.10 InterlockedAccumulate signature change). Verify tag + hash before alerting the operator.
- Amended the triager's shared learning in place with the verified-good state (2026-12-03 ~11:00Z): `shared/learnings/ag-1780667166418-apezq5/1796294448570-slang-master-linux-configure-broken-by-re-pointed-.md` — it now carries both the workaround and the "master is fine, check staleness first" update.
