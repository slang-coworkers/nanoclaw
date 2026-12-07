---
type: project
title: "slangpy #1313: aarch64 CUDA-interop init hang → PR #1314"
description: "Parallel CUDA init from #1310 hangs aarch64 nightly; fixed by serialized CUDA creation in slangpy PR #1314 (draft, awaiting aarch64 nightly oracle + human review)."
tags: [slangpy, cuda-interop, aarch64, regression]
---

# slangpy #1313 → PR #1314 (chain record)

- **Issue:** shader-slang/slangpy#1313 (filed by jkwak-work 2026-12-06) — `test_create_device_with_cuda_interop[False-DeviceType.vulkan]` hangs on Linux aarch64 nightly to the 6h CI limit; two consecutive nightlies. Introduced by #1310 (`ca217ff6`, background CUDA thread + session thread in `Device::init`).
- **Triage (slangpy-triager, sess-1796583370342-0o00vh):** P1 regression; fix owned by **slangpy's src/sgl**, NOT slang-rhi (slang-rhi's a0792b12 = slang-rhi#1011 only adds the deferral hook). GIL deadlock ruled unlikely; hypothesis = aarch64 NVIDIA driver stall on CUDA-init/Vulkan-creation overlap.
- **Fix (slangpy-fixer, sess-1796583807399-am2nwt, branch fix/issue-1313, head 37578e31):** PR #1314 (draft) — CUDA device creation restored to sequential strictly after `rhi::createDevice`; dead `create_for_adapter` removed; #1310's pure-CPU session thread kept; `pytest-timeout` 600s/thread added. L40S suite green (3787/0, sgl_tests 324/0). Reviewer verdict APPROVE_WITH_NITS, nits applied. Explanation comment: PR #1314 issuecomment-7463953958.
- **Key fact:** the hung aarch64 nightly is an **external harness** — no in-repo CI runs Python tests on linux aarch64 (ci.yml build-only; nightly matrix has no linux-aarch64; ci-gcp excludes it). The oracle's result arrives only if a human comments — it does NOT arrive by webhook.
- **State (2026-12-06):** parked awaiting (a) aarch64 nightly as final oracle, (b) human maintainer review of draft PR #1314. Hang is not reproducible on x86_64 — never burn time trying locally.
- **Adjacent:** prior aarch64 slangpy CUDA issue #13890 (pinned-host OOM family); `enable_cuda_interop` has a separate known `SLANG_FAIL` on `command_encoder->finish()` on our L40S (near slangpy #929/#823).
