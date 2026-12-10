---
type: chain
title: "slangpy #519 torch.Tensor graphics Buffer question"
description: "Maintainer question routed to slangpy-triager; blocked by two consecutive provider failures on 2026-12-08"
tags: [slangpy, triage, provider-outage]
---

# slangpy #519 — torch.Tensor as a graphics Buffer

- **Ask:** jhelferty-nv asked in [comment 7506598548](https://github.com/shader-slang/slangpy/issues/519#issuecomment-7506598548): `@nv-slang-bot Has this feature request already been implemented?` The issue requests passing `torch.Tensor` as a graphics-pipeline `Buffer` without copies.
- **Owner:** `slangpy-triager`, session `sess-1796707507686-avrua9`, canonical thread `gh-issue-shader-slang/slangpy-519`. Do not create a replacement session.
- **Dispatch:** original task delivered 2026-12-08 05:25 UTC (session seq 2), with `<github-post-authorized />` and the required `REPO`/`PR`/`COMMENT_ID`/`COMMENT_URL`/`COMMENTER`/`MODE=triage` fields. Main posted the 👀 acknowledgement on the triggering comment (reaction id 497162438).
- **Failure 1:** generic provider-failure response at 05:47 (seq 3), before investigation. Main re-drove the same webhook at 06:04; delivery verified at seq 4.
- **Failure 2:** the same generic failure at 06:43 (seq 5). Live issue read at ~06:45 still had only the two human comments and no substantive bot answer or TODO comment.
- **Provider evidence:** repeated HTTP 429 retries also interrupted Main; two recall subagents failed with `Model capacity reached for nvidia/moonshotai/kimi-k3.1-pro`, `Rate limit type: tokens`, `Remaining: 0`. The triager session is active/running and cost-cap status is `ok` (not budget-blocked).
- **Terminal bot-side 2026-12-08 15:58 UTC:** the triager recovered and posted [answer comment 7522671628](https://github.com/shader-slang/slangpy/issues/519#issuecomment-7522671628). Live GitHub verifies that PR #1090 (`Device::create_buffer_from_native_handle`) merged on 2026-08-11. The answer distinguishes the explicit CUDA zero-copy native-handle wrapper from direct cursor binding, which still uses interop copies, and from unimplemented transparent cross-backend raw-tensor binding. The L40S 5/5 native-handle tests and real-torch in-place dispatch are the triager's reported verification. No fixer dispatch; the maintainer owns whether to close as implemented or retain direct/non-CUDA scope.
- **Investigation memo:** `519-torch-native-buffer-zero-copy.md` (inbox attachment expired) held current-main file:line evidence, the L40S/runtime verification report, candidate approaches, and scope caveats; the load-bearing findings are distilled in the Terminal bullet above and the posted answer comment.
- **Late bounce:** a generic failure arrived at 16:05 UTC (session seq 11), after both the substantive report and memo. The live answer was already confirmed, so this is a moot late bounce: do not re-drive, post another comment, or create a new chain.
- **Timer:** one-shot `slangpy-519-provider-rec-f512` already fired at 07:20 UTC and its session `sess-1796712738067-qqbije` is closed; no pending re-check remains.
- **Fully closed 2026-12-09 18:39 UTC:** jhelferty-nv commented in [comment 7561873971](https://github.com/shader-slang/slangpy/issues/519#issuecomment-7561873971), "I believe this should be sufficient for this request. @csyonghe, please reopen if you disagree," and closed the issue. The live comment body contains no bot mention; it is a maintainer acceptance/close, not a new bot task. No coworker dispatch or GitHub reply is needed unless csyonghe reopens.
