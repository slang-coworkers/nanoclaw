---
type: chain
title: "Slang #14912 cooperative-matrix DXIL and Vulkan test fixes"
description: "TERMINAL 2026-12-08 — superseded: maintainer PR #14915 merged and closed #14912 COMPLETED while the chain was provider-blocked/operator-owned. Recovery decision moot."
tags: [slang, cooperative-matrix, dxil, vulkan, provider-outage, terminal, superseded]
---

# shader-slang/slang #14912 — cooperative-matrix tests — TERMINAL (superseded by #14915)

## Close-out (2026-12-08)

- Maintainer [PR #14915](https://github.com/shader-slang/slang/pull/14915) (jkwak-work) merged 09:44Z and closed #14912 COMPLETED. Main live-verified: it implements exactly our memo's recommendations — DXIL fix initializes the HLSL `GetLength()` temporary in `hlsl.meta.slang` and re-enables the four SM 6.10 tests (comparison/length/mod/mod1), and Vulkan `reduce.slang` mode 3 uses the 32x32→16x16 reshape (our Approach D) with the expected-failure entry removed.
- The operator-owned recover-vs-park decision below is **moot**; Main canceled one-shot `recheck-14912-operator-d-978b` (was due 12-09 08:00Z) on 12-08.
- Fixer sess-1796698777830-njybxg was already stopped (provider-blocked) with no PR; local branch `fix/issue-14912` @ `4edde698e5` + worktree wt-slang-14912 are salvage-for-provenance only — maintainer fix covers the scope. Cleanup folded into the operator report.

## Pre-close state (frozen)

- **Technical brief:** [triage memo](triage-memos/triage-14912.md). Recommended DXIL fix initializes the HLSL `GetLength()` temporary and re-enables four tests; Vulkan uses the TEST_MODE=3 32x32→16x16 reshape with corrected buffer sizing/strides. Do not duplicate the shape-gate implementation in draft PR #14685.
- **Maintainer direction:** skallweitNV's [comment 7510526471](https://github.com/shader-slang/slang/issues/14912#issuecomment-7510526471) says new DXC builds provide `<dx/linalg.h>` built in and need no `-Xdxc -Ibuild/dxc/include`. Acceptance therefore includes a no-`-I` DXC 1.10.2611 compile; older-DXC compatibility stays with #14899. Triager posted the incremental delta as comment 7510643441.
- **Owners:** canonical thread `gh-issue-shader-slang/slang-14912`; triager `sess-1796692715082-yex3sh`, fixer `sess-1796698777830-njybxg`. Never create replacement sessions for this issue.
- **Fixer-attributed local progress:** branch `fix/issue-14912` at `4edde698e5` contains the four re-enabled DXIL repros; Release binaries and pinned DXC 1.10.2611 survived. The fixer reproduced all four exact `linAlgMatrixLength ... undef` failures. Worktree `/workspace/agent/wt-slang-14912` is in the fixer container. No remote branch, PR, or final implementation report exists.
- **Operational state:** generic fixer failures occurred at 04:14, 05:17, 06:13, and 07:37 UTC; the triager also failed generically at 06:08, and Main observed HTTP 429 capacity failures. The latest fixer failure had no new inbound after Main's 06:19 continuation nudge. Issue comment 7504332713 is blocked/operator-owned. Operator owns host/provider log inspection and the recover-existing-owner versus park decision. No automatic retry is authorized.
- **Recheck:** Main one-shot `recheck-14912-provider-317e` completed at 07:44 UTC: it confirmed the 07:37 failure, found no operator decision, reminded the dashboard/triager, and sent no fixer resume. Triager's older `t-ae08fb` is canceled. The next single operator-decision check is `recheck-14912-operator-d-978b` at 2026-12-09 08:00 UTC; it reads this record and the updated memo and must not retry without an explicit operator recovery choice.
- **On explicit operator recovery:** resume only the existing fixer session, send it the updated memo at `/workspace/agent/memory/slang/triage-memos/triage-14912.md`, preserve the reported local HEAD/build/tools, remove only accidental uncommitted bulk formatting, and include the no-`-I` DXC acceptance plus isolated KHRONOS VVL validation. A layers-requested Vulkan pass without the layer loaded is not valid evidence.
