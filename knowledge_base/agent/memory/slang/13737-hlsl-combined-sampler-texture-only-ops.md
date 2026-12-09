---
type: chain
title: slang#13737 — HLSL/DXIL Load/GetDimensions on combined texture-samplers emit an extra sampler argument
description: Human-filed (Buriola) emit bug, same root cause as #10522; PR #13741 @fb36938 (R4 APPROVE) was CLOSED UNMERGED by jkwak-work 12-08 on the strength of Buriola's manual 10-18 issue close — the fix never landed in master; recoverable from the kept branch fix/issue-13737; #10522/#14298/#14466 stay open & unfixed pending the operator's reopen/resubmit/accept call; follow-ups 1 = #14123, 3 = #14124, side observation = #14125 (filed 10-31 by the triager; their webhooks need no dispatch)
---

# slang#13737 — combined texture-sampler: texture-only ops keep the sampler operand

Texture-only ops on `Sampler2D`/`Sampler2DArray` (`Load`, `GetDimensions`, `operator[]`) emitted `tex.Op(sampler, …)` on
HLSL, so DXC rejected them; WGSL/Metal `Load`/subscript used the sampler as the coordinate. `Sampler2DMS`/`Sampler2DShadow`
(#10522) are the same bug. Dated history (dispatch → R4, SHAs, msg ids): [[slang/13737-hlsl-combined-sampler-history.md]] —
**new dated entries append there**, not here.

## Current state (12-08 — PR CLOSED UNMERGED; fix orphaned but recoverable)

| | |
|---|---|
| Issue | #13737 **closed by Buriola 10-18 15:12Z** (manual reporter close, no fix landed). #10522/#14298/#14466 **open & unfixed**. Triage cmt 6236169441 (`reproduced`, Bug, P2); thread `gh-issue-shader-slang/slang-13737` |
| PR | **#13741 CLOSED UNMERGED 12-08 18:29Z** @`fb36938e7` — jkwak-work, issuecomment-7526885538: "Closing because the linked issue, #13737, is already closed." (that close was Buriola's manual 10-18 one, verified on the timeline). +970/−77, 16 files, `Fixes #13737/#10522/#14298/#14466` (11-16), `pr: non-breaking`. Branch `fix/issue-13737` KEPT (origin @fb36938e7 + fixer local); worktree removed clean, sentinel removed. State artifact: issuecomment-6494651615 |
| Owner | slang-fixer `sess-1792252474641-muhgh6` (the `pr-mappings` row for #13741); memory + fixlog terminal |
| Reviews | R1 REQUEST_CHANGES @45d7d9f · R2 APPROVE_WITH_NITS @68f06ed · R3 REQUEST_CHANGES @c94e1d0 (B1) · **R4 APPROVE @fb36938** — a delta check only (`reviewers_complete:false`); the last full pass is R3 |
| CI | `workflow_dispatch` 40897173994 @fb36938 **failed 11-28 15:00Z**: the `falcor-ci` approval gate hit its 30-day timeout (10-29 → 11-28) with no Falcor approval; every build/test job skipped — no code ran at this head (local verify green 10-29). No rerun (would re-enter the same gate) |
| Stacked | #14017 (`fix/issue-14007`, chain [14007](14007-metal-parameterblock-combined-sampler-texture-only-ops.md)) sits on `fix/issue-13737` — its base is now a **closed unmerged** PR |
| Timer | none from Main; decision parked on the operator (12-08 dashboard escalation). Supervise register observes #14466 |

**Parked on the operator (escalated 12-08):** reopen #13741 / re-submit from the kept branch / accept that #10522/#14298/#14466 stay unfixed. The 11-28 gate-timeout escalation (approve the gate / re-dispatch / rebase) went unanswered before the close. The filing question was **withdrawn 10-31**: filing is not operator-gated ([policy](../imported/feedback_github_writes_operator_authorized.md)).
**Resumes on:** an operator answer (the 12-08 escalation) or a maintainer ask. (The triager's filing report for 1/3/6 arrived 10-31 08:11Z, its seq 29.) Follow-up filing is done (10-31): #14123, #14124, #14125, #14126. #14126 is maintainer-owned (jkwak-work self-assigned 11-02, Q1 2027): held, no dispatch or post. **#14123 and #14125 are self-assigned by jkwak-work (11-02, Q1 2027): held, no bot work** unless jkwak-work @mentions the bot or the operator says "do (a)" (operator triage reply 11-05, msg 33).

## The fix (what fb36938 does)

- **HLSL + CPU** forward `Load`, the subscript and `GetDimensions` to `__extractImage(this)` through **free-function
  trampolines** (`__loadTexture(__extractImage(this), loc)`, like `__texture_gather`). This is the maintainer ask
  (aidanfnv, #10522 cmt 4071794281: resolve via `__getTexture()`); jhelferty-nv's ask is met too. No `$q` is left on any
  HLSL path. The member spelling `__extractImage(this).Load` fails E30027 inside the generic extension; patching inference
  caused E55201 and a WGSL-bindless crash, so the trampoline needs no type-checker change. Also fixes the CPU combined-`Load` gcc error.
- **Metal + WGSL** keep one `$q` skip-injected-sampler rule (prior art #11816, WGSL `GetDimensions`): the forward ICEs (E99997) on
  WGSL bindless `.Handle`. A misplaced `$q` is now an ICE (the `$p` assert checks `startsWith("$q")`).
- **Nested combined samplers** (`cbuffer`/`ConstantBuffer<S>`/`ParameterBlock<S>`/`uniform S` fields): the forward introduces
  `CombinedTextureSamplerGetTexture`, which pulls nested fields into `lowerCombinedTextureSamplers`, and that pass never rebuilt
  their layout (Release: `b.Load` read t0 instead of reflected t1). Fixed by #14007's `ca41b168a`
  (`slang-ir-lower-combined-texture-sampler.cpp`), which also fixes the pre-existing #13272 family. Its first version
  freed an `IRVarLayout` shared with a top-level `Sampler2D` (B1, rc 139); `93c3b0499` (cherry-pick of `c1b407836`) removes
  only the decoration.
- Tests: `gh-13737`, `-bindless`, `-cpu`, `-nested` (pins t1/t2/t3), `combined-texture-sampler-shared-layout` (DXC t0..t4 = reflection).

## Follow-ups — 7 (filing is NOT an operator gate; withdrawn 10-31)

Dedup on 10-18 found no existing issue for 1–5. **7 = #14041** (filed 10-29 by the 14007 chain). 10-31 08:10Z slang-triager `4emo71` filed
**1 = #14123** and **3 = #14124** (bot-authored, owned by this chain: their `issue_opened` webhooks need **no dispatch**). The `GetSamplePosition` GLSL/SPIR-V side observation = **#14125** (08:15Z, same ownership). **6 did not reproduce**
on master `c959b561d` (not filed; it is a stack-only defect). **2, 4, 5 not filed** (reviewer did not recommend them).

1. `Sampler2DMS.GetSamplePosition` (pre-existing).
2. Plain `Texture2DMS[uint2]`.
3. Generic-inference E30027. Possibly only a limit of member-call inference inside a generic extension, since the trampoline compiles (told the operator 10-18).
4. Bindless DXIL `nonUniformIndex=false` (pre-existing; plain `Texture2D.Handle` too).
5. CPU prelude float-array `GetDimensions` (pre-existing; plain textures too).
6. **G1:** WGSL `ParameterBlock<struct{Sampler2D t; Texture2D plain;}>` puts `t_sampler` and `plain` both at `@binding(1) @group(1)`
   (Tint rejects). Front-end cause: WGSL reflection reserves 1 slot for a combined sampler in a `ParameterBlock`, 2 in a `ConstantBuffer`.
   Appears with `ca41b16`, not on master; also affects #14017.
7. Forwarding Metal/WGSL `Load` crashes on WGSL bindless `.Handle` (E99997) — the reason `$q` stays.

## Decisions and lessons

- **Master merge declined** (10-29, to muhgh6): it would replace the reviewed head and cancel CI 40897173994. Merge only if a
  maintainer asks, a conflict appears, or the operator wants it. While bot CI dispatch is deadlocked (operator, 10-20), send no master-merge ask.
- **Never pre-clear a head for `falcor-ci` before the reviewer's verdict on that head.** At 13:40Z I told the operator falcor-ci
  on c94e1d0 "makes sense again"; B1 surfaced an hour later and I had to correct it.
- Draft-vs-ready is the operator's call; never put "ready is fine" in a brief.
- A `falcor-ci` approval expires 30 days after the run is queued (the run then fails with 0 build steps, as #13201/#13127 did);
  an expiry alone is no reason to merge master or re-dispatch.
- A peer chain's regression claim was held until the owner reproduced it (10:41Z claim → 10:50Z confirmed) before it reached the
  operator, because it bore on the ready-flip call.
- A delta-only APPROVE is not a full review pass; say which round last ran A/B/C.
- C004/C005 (clarity of `ca41b16`) belong to #14017's review, not here.
