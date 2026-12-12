---
okf_version: "0.1"
---

# SlangPy Chain Records

Per-chain state for shader-slang/slangpy issue/PR work. One file per issue/PR chain, named `<num>-<slug>.md`.

- [1313 — aarch64 CUDA-interop parallel-init hang → PR #1314](1313-cuda-interop-serial-init.md)
- [1323 — hot reload on one device reloads modules of every device](1323-hot-reload-all-devices.md) — TRIAGED + PARKED on webhooks 12-10 (bug/medium/python-api/P2; per-device closure filter recommended); awaiting maintainer fix request
- [Shared-volume disk pressure 2026-12-11](disk-pressure-2026-12-11.md) — operator-owned fleet incident; slangpy-triager reports absorbed per dedupe rule; destructive local cleanup DENIED (msg 27); re-report only on material change (<5% free, new reclaimable class, GC errors) · [triage memo](triage-memos/triage-1323.md)
