---
type: issue-chain
title: "slang#15286 — pre-202c missing return: emitted code has no return, downstream compilers reject"
description: "Triage complete 2026-12-17; design-decision park — triager recommends Option 4 (legalize IRMissingReturn to default-construct return); awaiting maintainer direction"
tags: [slang, missing-return, design-decision, downstream-validation]
---

# slang#15286 — missing return in non-void function (design decision)

- **Issue:** https://github.com/shader-slang/slang/issues/15286 (author jkwak-work, MEMBER; triager applied `reproduced` + Issue Type Bug).
- **Chain:** triager owns canonical thread `gh-issue-shader-slang/slang-15286`; dispatched 2026-12-17 21:53 webhook; triage comment 7823247293; chain-state in triager workspace `memory/issues/15286.md` + local memo copy [triage-memos/triage-15286.md](triage-memos/triage-15286.md) (fixer briefing source).
- **Verdict:** bug (fix needs design decision) / medium / IR missing-return + target-emit / P2. Pre-202c, hlsl/cpp/cuda/metal emit a non-void function whose body has **no return statement**: lowering creates `IRMissingReturn` (slang-lower-to-ir.cpp:15173), `doesTargetAllowMissingReturns` (slang-ir-missing-return.cpp:18) gates only the diagnostic (Khronos/WebGPU-only, contradicting its comment), and the C-like emitter terminator switch `default:` drops it (slang-emit-c-like.cpp:3768). FXC X3507 / DXC -Wreturn-type / MSVC C4716 reject; g++ 12 accepts; spirv/glsl/wgsl already hard-error E41009; `-std 202c` errors everywhere (E40025, #12264).
- **Recommended fix (Option 4 of the author's 5):** keep the warning; add an IR legalization pass replacing `IRMissingReturn` with `return defaultConstruct(resultType)` on targets that allow missing returns (~50-100 lines, hook per slang-emit.cpp:1845-1873, idiom per slang-ir-init-local-var.cpp:12; no emitter changes). Rejected: document-only (leaves the trap), add hlsl/cpp to disallowed list (wrong for g++/NVRTC, blind to FXC/DXC profile split), capability atom (lattice has no downstream-compiler axis), error-everywhere pre-202c (reverses #12264).
- **Acceptance:** remove the two `no-downstream-validation` opts in `tests/diagnostics/missing-return-target.slang`.
- **State:** parked awaiting maintainer design decision (policy call — the author explicitly asks to decide behavior first). Re-check task `t-73672a` in triager group fires 2026-12-24 09:00. On maintainer direction + fix request: `[Triage handoff]` to slang-fixer per the triage memo.
- **Related:** #12264 (202c made it an error everywhere), #14738 (`__target_switch` empty body), #13555 (`-ignore-capabilities` UB), PR #15279/#15059 (downstream-validation rollout that surfaced it). Same author/family as #15280, #15289.
