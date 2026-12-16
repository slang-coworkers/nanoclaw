---
type: chain
title: "#14926 CoopVec precision-conversion autodiff zero gradient on HLSL"
description: "Issue #14926 chain state: PR #14928 ready for review after shepherd round, CI in progress, follow-up #14929 filed"
tags: [slang, autodiff, coopvec, hlsl, chain]
---

# #14926 — CoopVec precision-conversion autodiff zero gradient on HLSL

Dates: 2026-12-08 (implementation) · 2026-12-15 (shepherd review round).

## State

PR [#14928](https://github.com/shader-slang/slang/pull/14928) is ready for human review for issue
[#14926](https://github.com/shader-slang/slang/issues/14926). Bot-side implementation and internal
peer review are complete. `jkwak-work` marked the PR ready at 2026-12-15 21:44Z and left a
COMMENTED review with 3 inline comments; the fixer addressed them same-turn. Do not start another
owner for #14926.

- Canonical thread: `gh-issue-shader-slang/slang-14926`
- Main session: `sess-1796746980241-2rl6i4`
- Triager session: `sess-1796747550752-h0g9d6`
- Fixer session: `sess-1796748433751-c2mdkc`
- Reviewer session: `sess-1796751742872-4x9iae`
- PR mapping: `shader-slang/slang#14928 -> sess-1796748433751-c2mdkc`
- Current head: `92a359f64ff8c8e930f1b0b456ba64d12a77ba21` (4 commits; `hlsl.meta.slang` + regression test)
- CI run: `49656176517` on the current head; at 2026-12-15 ~22:20Z it was in progress with jobs
  success/in-progress/queued and `falcor-build-approval-gate` waiting. No real failure observed.

## Verified artifacts

- Triage comment: `7524046636`; issue labels include `RTG` and `reproduced`.
- Fixed-status issue comment: `7525624639`; head-update note: `7526859138`.
- Explanation comment on PR #14928: `7525270233`, refreshed for head `92a359f64ff8`.
- PR #14928: ready (not draft), branch `fix/issue-14926`, label `pr: non-breaking`; files:
  `source/slang/hlsl.meta.slang`, `tests/autodiff/coopvec-precision-conversion.slang`.
- Reviewer session reported APPROVE_WITH_NITS, 0 bugs; nits were applied at `69be082ed7` and
  independently re-verified. Codex CODE_REVIEW: approve.
- Shepherd review threads (all human-authored, not bot-resolved):
  - R1 SM 6.9 question — fixed in `92a359f64`; thread outdated.
  - R2 combine cuda+vk directive — fixed in `92a359f64`; thread outdated.
  - R3 `__int_to_float_cast` semantics — answered on-thread, no code change; thread current.
- Follow-up issue #14929 is a bot-filed Terminal filing for the remaining E41022 guard-gap. Its
  scope-note comment `7526607417` adds the analogous `CoopVec::fill` opaque-asm hazard. If an
  `issue_opened` webhook for #14929 arrives, do not dispatch a new triage chain; it is chain-owned.

## Technical summary

Triager reproduced at compile level on master `816bb9c9c`: HLSL backward propagation for the wrapper
conversion constructor never read the incoming gradient, while SPIR-V was correct. The fixer reports
the producer fix in PR #14928: remove the opaque HLSL-only `__intrinsic_asm` arm from
`CoopVec.copyFrom` so HLSL shares the transposable cast intrinsic path with other non-OptiX targets.
The fixer reports `tests/autodiff` + `tests/cooperative-vector` as 2001/2001 passing with 77 ignored;
DX12/Metal legs are CI-only. The fixer also reports that its L40S container exposes
`VK_NV_cooperative_vector` (rev 4, per live `vulkaninfo`) and that the Vulkan numeric leg produced
`[1..8]`. Treat these test results as coworker-reported unless independently re-run.

## Follow-up

Issue #14929 tracks the remaining diagnostic gap: a non-differentiable callee inside a
link-time-specialized `[BackwardDifferentiable]` generic can escape the E41022 check. It was filed by
this chain after #14928 and should remain filed-only unless the operator explicitly asks to start a
new chain.
