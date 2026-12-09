---
type: chain
title: "#14926 CoopVec precision-conversion autodiff zero gradient on HLSL"
description: "Issue #14926 chain state: draft PR #14928 reviewed, human review/CI pending, follow-up #14929 filed"
tags: [slang, autodiff, coopvec, hlsl, chain]
---

# #14926 — CoopVec precision-conversion autodiff zero gradient on HLSL

Date: 2026-12-08.

## State

Draft PR [#14928](https://github.com/shader-slang/slang/pull/14928) is open for issue
[#14926](https://github.com/shader-slang/slang/issues/14926). Bot-side implementation and peer review
are complete; the chain is resting on human review and CI. Do not start another owner for #14926.

- Canonical thread: `gh-issue-shader-slang/slang-14926`
- Main session: `sess-1796746980241-2rl6i4`
- Triager session: `sess-1796747550752-h0g9d6`
- Fixer session: `sess-1796748433751-c2mdkc`
- Reviewer session: `sess-1796751742872-4x9iae`
- PR mapping: `shader-slang/slang#14928 -> sess-1796748433751-c2mdkc`
- Current head: `69be082ed73eb2460717f64bcf9c74eba0da649c` (3 commits, 2 files, +81/−2)
- CI run: `48127947005`, `workflow_dispatch` on the current head; observed `waiting` at 18:15Z.

## Verified artifacts

- Triage comment: `7524046636`; issue labels include `RTG` and `reproduced`.
- Fixed-status issue comment: `7525624639`; head-update note: `7526859138`.
- Explanation comment on PR #14928: `7525270233`, refreshed for head `69be082ed7`.
- PR #14928: draft, branch `fix/issue-14926`, label `pr: non-breaking`; files:
  `source/slang/hlsl.meta.slang`, `tests/autodiff/coopvec-precision-conversion.slang`.
- Reviewer session reports APPROVE_WITH_NITS, 0 bugs; nits were applied at `69be082ed7`, and the
  reviewer's resolution message independently verified the delta. Codex CODE_REVIEW: approve.
- Triage Resolution received 18:31Z; triager intentionally suppressed a duplicate GitHub 5-bullet
  because fixer comments `7525624639` and `7526859138` already carry current state.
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
