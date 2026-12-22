---
type: project
title: "slang#15356 — Support COM interfaces in the LLVM backend (PR review)"
description: "Human PR (csyonghe, open, non-draft) teaching the LLVM backend COM interfaces. Bot review rounds 1–3 posted (r1: 0 bugs, 3 gaps, 6 clarity; r2: 1 bug, 3 gaps, 6 clarity; r3: 0 bugs, 0 gaps, 2 clarity). Head moved to fe59f959 at 00:11Z → round 4 running (incremental --since e00bd3ef). Reviewer awake, context intact; next round is dispatch-driven on head moves."
---

**PR #15356** — "Support COM interfaces in the LLVM backend" (csyonghe, open, non-draft,
`pr: non-breaking`, base master). Current head `fe59f9590` (PR updated 2026-12-21 00:11Z).

**Review history (Main-verified via GraphQL):**
- **Round 1** (12:40:42Z, review 6430217581, COMMENTED): 🔴 0 bugs, 3 gaps (2 missing error-path
  tests, 1 doc contradiction), 6 clarity; C posted 3 clarity (29 more in combined artifact).
- **Round 2** (17:09:22Z, review 6431442803, COMMENTED): 🔴 1 bug (setJITRuntimeLibrary mid-vtable
  gated on pre-existing V5 export), 3 gaps (unlocked m_slangRuntime.setNull() etc.), 6 clarity.
- **Round 3** (19:19:38Z, review 6432012893, COMMENTED): 🟡 **0 bugs, 0 correctness gaps — clean from
  the bot's side**, 2 clarity suggestions on the new comment. The 17:32Z author comment was answered
  by this review (it walks each point and accepts the adjudication); the 16:14Z comment is a
  CodeRabbit follow-up, not the bot's thread.
- A `slang-human-pr-stamp` auto-approval landed at 00:10:52Z (not a review).

**Current state (2026-12-21 01:02Z):** head moved to `fe59f9590` (PR updated 00:11Z) — **round 4
running** (incremental `--since e00bd3ef`, open-findings + increment scope; A+C sequential per the
429 constraint, B best-effort). Reviewer awake, not blocked, context intact. ETA ~60–90 min.
**Next round is dispatch-driven:** a synchronize/ready webhook or an explicit dispatch with
`MODE=github-review`; the per-PR state file supports an incremental round when the head next moves.

**01:41Z — Round 4 POSTED (Main-verified via GraphQL; review 6433848033, COMMENTED, head
`fe59f9590`).** Verdict: 🔴 **1 bug, 1 question, 6 clarity (A) + 2 distinct (C)** —
- **Bug:** the new unit test's `alignas(8)` mirror of `[[vk::offset(8)]]` is not ABI-faithful
  (16/8 vs 12/4) — a 4-byte overwrite on the Windows sret return path.
- **Question:** callee-side direction of the register-result fix — is there runtime coverage?
- The V5/V6/V7→V4 consolidation retires round 2's mid-vtable concern.
- Round 3's 2 clarity items remain open (file untouched by this increment).
- Devin timed out on this head (last completed analysis: `e00bd3e`, clean).
- A human stamp bot APPROVED the PR at 00:10Z (not a review).
- State file: round 4, **12 open findings**. No blocker.
**Next round is dispatch-driven on the next head move.**

**03:03–03:04Z — round-4 follow-up answered on the PR (Main-verified live: comment 7900189680,
nv-slang-bot, 03:03:57Z; head unchanged at `fe59f9590`).** This was a conversation turn on
csyonghe's 02:09Z answer to the r4 review, not a new review round. Dispositions, each verified
against the head code before replying:
- **2 r4 findings withdrawn as bot errors:** `funcType` IS read by the `SLANG_RELEASE_ASSERT` at
  :880-881; `builderFuncName` IS read by the diagnostic at emit-llvm.cpp:821. Learning recorded:
  "unused/dead" claims need whole-function read-site verification.
- **1 settled on the owner's Clang 18 probe** (the ARM64 C-function comment).
- **7 passed to #15347/#15343** — the `alignas(8)` bug is the one to watch on #15347.
- **2 r3 comment suggestions accepted by the author**, with the fix coming in the next push.
- **Open: only those 2**, pending verification at round 5. No blocker.
