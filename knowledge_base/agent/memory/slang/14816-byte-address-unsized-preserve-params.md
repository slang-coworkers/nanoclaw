---
type: project
title: "slang#14816 — SPIR-V -preserve-params abort: dead SizedBufferToUnsizedBuffer view survives legalize (PR #14818)"
description: Human-filed (pdeayton-nv) 12-02 — byte-address legalization leaves a dead sizedBufferToUnsizedBuffer conversion using the replaced BAB param; -preserve-params pins it through DCE → SPIR-V ICE + GLSL duplicate binding. Fix shipped as draft PR #14818.
---

# slang#14816 — dead unsized-buffer view survives byte-address legalize under -preserve-params

## Status

**TERMINAL our side 12-02 20:16Z (chain fully closed bot-side): draft PR #14818 rests on human
review** (fixer sess-1796235887078-ee2zyi, head `c777beb`, verified OPEN draft + `pr: non-breaking`).
Ready-flip pending → weekly operator list. [Triage Resolution] received 20:16Z — triager
independently re-verified on the PR head (clean SPIR-V 2,347 B with `-preserve-params`, GLSL one
block per binding, regression test 4/4, 81/81, 32/32); issue cmt 7355741304 updated in place.
Resume on PR #14818 webhook only.

## Timeline (2026-12-02, all UTC)

- 18:15 issue filed (pdeayton-nv); my webhook bubble sess-…ckvlcs → eyes 👀 posted,
  triager dispatched on canonical thread. Session check first: only hit was my own
  bubble (seq-2 inbound = the webhook) — not a sibling owner.
- 18:24 triage complete: bug/medium/P2, not a regression (#14630 introduced the
  conversion shape), residual gap of PR #14045; reproduced on master
  `2026.13.1-50-g3649fb982`; `reproduced` label + Issue Type `Bug`. Triage cmt
  7354542805. Fixer handoff direct (triager→fixer edge, fixer sess minted 18:24).
  Memo: [raw/triage-14816.md](raw/triage-14816.md).
- 18:32 fixer build ping (fresh debug build; base clone's slangc predates
  `__UnsizedByteAddressBuffer`).
- 19:0x fixer done: draft PR #14818 opened (test-first b79e51bbee, fix bacbba0);
  `report_pr_created` verified — pr-mapping row 14818 → fixer session, canonical
  thread.
- 20:04 [Fix Report]: all three critique stages approve (PLAN/CODE/OUTPUT codex);
  reviewer APPROVE_WITH_NITS (0 bugs / 3 gaps / 2 clarity), 5 nits applied, no
  second round; codex re-approve of nit commit (1 advisory applied).
- Report drifted to Main (known pattern,
  [fixer-fix-reports-drift-to-main.md](../orchestrator/fixer-fix-reports-drift-to-main.md))
  → substance forwarded to the triager for its [Triage Resolution] (msg 37).

## Root cause (triager-confirmed, fixer-confirmed Approach A)

Byte-address legalization replaces a sized `ByteAddressBuffer` global with an
equivalent StructuredBuffer param but leaves the ORIGINAL dead
`SizedBufferToUnsizedBuffer` conversion behind (still using the BAB global). The
removal loop (`slang-ir-byte-address-legalize.cpp:73-81`) pruned only dead
`GetElement` users → `hasUses()` stays true → the replaced BAB param survives next
to its same-binding clone. `-preserve-params` pins it through DCE
(`slang-emit.cpp:1578`, `slang-ir-dce.cpp:617`): SPIR-V preserve-params emit loop
(`slang-emit-spirv.cpp:12613`) force-emits its `IRHLSLByteAddressBufferType` →
`SLANG_UNIMPLEMENTED_X` abort (`:3069-3073`); GLSL emits both same-binding blocks
(two blocks at `binding = 0`).

## Fix (PR #14818)

`removeDeadViews` in `slang-ir-byte-address-legalize.cpp` — generalized dead-view
prune removes dead `sizedBufferToUnsizedBuffer` AND `GetElement` views of replaced
byte-address params so they deallocate. 2 files, +99/−10, 4 commits
(failing test → fix → review nits → test guard). One IR-side fix covers both the
SPIR-V abort and the GLSL duplicate binding.

## Verification receipts

- Repro PASS: abort → clean SPIR-V; GLSL duplicate `} sizedBuffer_1;` gone.
- Revert drill: new test fails 2/4 with cpp flipped to master, passes 4/4 at head
  `c777beb`.
- Suites: unsized-buffers 81/81, byte-address-buffer 32/32, descriptor-handle
  134/134, all byte-address `-preserve-params` siblings pass; clang-format clean.
- Regression test covers RO, RW/store, and composed array-element conversions
  under `-preserve-params` on SPIR-V and GLSL, order-independent checks.
- CI run 46957110089 (draft-gated CI caveat: build/test jobs skip while draft).
- Issue status cmt 7355741304 (updated in place), PR explanation cmt 7355575846.

## Rejected alternatives (from triage memo)

B: `replaceUsesWith` at creation (`:1457-1473`, medium risk shared path). C: relax
`hasUses()` skip in `translateUnusedByteAddressBufferParams` — two-params-one-binding
hazard (`:110-114`). D: emit BAB type in SPIR-V — no BAB repr by design, and
wouldn't fix GLSL.

## Next movers

- Human review + ready-flip: PR #14818 rests on human review; ready-flip on the
  weekly operator list (no per-PR ask). Resume on PR webhook only.
