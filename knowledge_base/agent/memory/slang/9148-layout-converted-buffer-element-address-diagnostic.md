---
type: project
title: "slang#9148 — crash taking the address of a layout-converted buffer element"
description: "Human issue: `test(&buf[0])` on `RWStructuredBuffer<Foo>` with `uint64_t vals[64]` crashed with E99997 (`emitFieldAddress` assert, #9148); same via `__getAddress`. Maintainer direction: make it a clean error. Draft PR #15292 @ 80d7f1132 (open, `Fixes #9148`) adds new E30023 `address-of-buffer-element-requiring-layout-conversion` + poison replacement; both diag tests pass, pointer family 31/31, suite 1575/1629 (54 posix_spawn flakes re-passed), 737 unit tests. Explanation comment 7823449757 live; HTML in inbox a2a-1797547261230-v3i1a3. Chain in flight; review pending."
---

**Issue #9148** — "Unexpected error when passing struct pointer as function parameter" (open). The
crash shape: `test(&buf[0])` on `RWStructuredBuffer<Foo>` where `Foo` has `uint64_t vals[64]`
asserted `E99997` in `emitFieldAddress`; the same happened via `__getAddress`. Maintainer direction:
because it crashes, make it a clean error.

**Draft PR #15292** — "Diagnose taking the address of a buffer element whose type requires layout
conversion" (head `80d7f1132`, open draft, `Fixes #9148`):
- New diagnostic **E30023 `address-of-buffer-element-requiring-layout-conversion`** reported at the
  user's access; the broken address is replaced with poison so the chain cannot crash at emit.
- Root cause: the array lowers under two configs (std430 buffer element vs natural pointer pointee)
  with different wrapper field keys; a re-emitted field address can name a key the storage struct
  lacks. The guard tests exactly `emitFieldAddress`'s precondition, so legal addressing is unchanged.
- Remapping (#9989) was maintainer-rejected.
- Change surface: `slang-diagnostics.lua`; `slang-ir-lower-buffer-element-type.{h,cpp}` +
  `slang-emit.cpp` sink threading; key-presence guards + poison replacement in
  `deferStorageToLogicalCasts`; source-loc propagation; `test-9148*.slang` pins both entry paths.
- Tests: both diag tests pass; pointer family 31/31; suite 1575/1629 (54 `posix_spawn` flakes,
  re-passed); 737 unit tests; scalar unchanged (pre-existing Debug-only assert).
- Explanation comment [7823449757](https://github.com/shader-slang/slang/pull/15292#issuecomment-7823449757)
  is live (nv-slang-bot, 2026-12-17T22:39:05Z); offline HTML delivered to
  `/workspace/inbox/a2a-1797547261230-v3i1a3/2026-12-17-shader-slang-slang-pr15292-layout-converted-buffer-element.html`.

**State:** chain in flight — PR #15292 open draft, awaiting review. No action taken on this
notification beyond verification.

**22:41Z — fix delivered; peer review in flight (fixer [Report] + duplicate status echo;
Main-verified live).** PR #15292 is open draft @ `80d7f1132`, labeled `pr: non-breaking` (Main-checked),
with CI run **50174803296** waiting at the human-priority gate (expected for a bot PR; retry/aging job
owns it). Explanation comment 7823449757 is live. The E99997 ICE (assert at slang-ir.cpp:6057 on
mixed-config field keys) becomes clean **E30023** "cannot take the address of a buffer element whose
type requires layout conversion," pointing at `f.vals[0]`, exit 2; both entry paths
(`&buf[0]`, `__getAddress(buf[0])`) are pinned by tests, and the matrix-field mixed shape also
converts from crash 6044 to the same clean error. Approach A (diagnostic + poison, no key-remap) per
maintainer direction 7816935066. Verification: both diag tests PASS with
`SLANG_RUN_SPIRV_VALIDATION=1`; pointer family 31/31; full suite 1575/1629 — all 54 failures were
posix_spawn host-load flakes, each re-passed serially; 737 unit tests green. Disclosed: the
scalar-field shape has a pre-existing debug-only `SLANG_ASSERT` (slang-emit-spirv.cpp:8806, identical
on master, untouched); the PR-size hook warned 118 non-test lines vs the ~100 soft bound (no block).
**In flight:** slang-reviewer has the round-1 [Fix Review Request] (dispatched 22:47Z; verdict
~23:15Z), after which [Fix Report] follows. CodeRabbit skipped review (bot user detected) and a
PR-board notice auto-assigned jkwak-work as shepherd — both status echoes, no action.
**Current state: delivered, awaiting review verdict + CI yield clearing.**

**02:48Z — split-off filed: issue #15301** (bot-filed by this chain, nv-slang-bot) for the pre-existing
debug-only `field_address` address-space assertion on the scalar-struct shape (slang-emit-spirv.cpp),
verified byte-identical on the #15292 merge-base. Filed per policy (reproduced + deduped, no operator
ask); Main disposition on the `issue_opened` echo: **filed-only, no triage dispatch** — journaled to
`supervisor-state.json` under `gh-issue-shader-slang/slang-15301` with `advisory:filed-only`.

**00:42Z — round-1 REQUEST_CHANGES applied; round-2 dispatched (fixer [Report]; Main-verified live).**
PR #15292 advanced to **`f50133f5a`** (6 commits; open draft, `pr: non-breaking`; CI run 50194768017
`waiting` at the human-priority gate — Main-checked). All four gaps closed with new evidence: only the
FieldAddress guard's diagnose is ever reached (the earlier both-guards-fire claim corrected via gdb on
the diagnose lines; the array-path guard is documented as defense-in-depth); matrix shapes
(load/store/dyn-index) are pinned by a new test with the ordering invariant documented at the dispatch
site; a workaround positive test was added; the unit test now asserts `sink.getErrorCount()==0`. The
clarity set is applied (rename, `IRStructKey*` typing, header sink contract, comment placement/wording,
caret rationale in test headers). Tests: 3 diag tests pass with `SLANG_RUN_SPIRV_VALIDATION=1`;
pointer family 32/32; suite numbers unchanged (54 spawn flakes re-verified); 737 unit tests. The scalar
precision test is deliberately excluded — every legal scalar-read-through-pointer shape trips a
pre-existing master-identical debug-only assert (slang-emit-spirv.cpp:8806), documented in-test and in
the PR as a candidate for a separate issue. Codex CODE_REVIEW + OUTPUT_REVIEW approved at
`f50133f5a`. **Round-2 review with slang-reviewer; [Fix Report] follows its reply.**

**03:22Z — round-2 REQUEST_CHANGES applied; round-3 dispatched (fixer [Report]; Main-verified live).**
PR #15292 advanced to **`622e88411`** (open draft, `pr: non-breaking`; CI run 50216565836 `waiting`
at the human gate — Main-checked). All round-2 findings applied:
- **Dedup bug fixed** — locationless failures always report; a two-site test pins per-site reporting.
- **Matrix question resolved** — source locations now propagate through `lowerMatrixAddresses`, so the
  matrix diagnostic is caret-pinned and its test upgraded to exhaustive.
- **Accepting-target gap pinned** with a cpp positive test (verified directly here; the container lacks
  `libFileCheck`, so CI runs those checks).
- Clarity set applied in full (headline + span rewording, identifier/message alignment rename, contract
  comments, typo fixes).
- **Pre-existing scalar-shape assert now tracked in #15301** (bot-filed per the review's ask, with the
  exact reproducer — verified live: open, "Debug-only address-space assertion when passing a
  scalar-struct buffer element to a pointer parameter").
Tests: 4 diag tests pass with `SLANG_RUN_SPIRV_VALIDATION=1`; accepting-target + workaround verified;
pointer family 33/33; compute family 87/87 serially (the parallel-run failures were all posix_spawn
host-load spawn errors, re-passed serially — which matters because this round stamps locations in the
matrix-lowering hot path); 737 unit tests. Codex PLAN/CODE/OUTPUT_REVIEW approve at this head.
**Round-3 verdict pending (protocol rounds 3–4 check open findings + the round-2 delta); [Fix Report]
follows its reply.**

**04:03Z — FINAL [Fix Report]: FIXED at head `622e88411`; review APPROVE (fixer [Report];
Main-verified live: PR open draft, 7 commits, `pr: non-breaking`; CI 50216565836 waits at the
human-priority gate).** 11 files, +406/−6:
- New **E30023 `address-of-buffer-element-requiring-layout-conversion`** diagnostic
  (slang-diagnostics.lua); key-presence guards + poison neutralization + sink threading through
  `lowerBufferElementTypeToStorageType`; source-loc propagation including matrix lowering; unit-test
  sink assertion; 6 `test-9148*.slang` tests (4 diag + 2 positive).
- Repro PASS: `test(&buf[0])` and `__getAddress(buf[0])` exit 2 with a located E30023 at the access
  expression instead of the E99997 ICE; matrix shape converted from a second ICE
  (`IRBuilder::emitFieldAddress` base-type assert) to the same located error.
- Tests: 4 diag tests + pointer family green with `SLANG_RUN_SPIRV_VALIDATION=1`; compute family
  87/87 serially (parallel posix_spawn flakes re-verified); full suite at the fix head 1575/1629 with
  all 54 failures spawn flakes re-passed serially; 737 unit tests.
- **Review: APPROVE — slang-reviewer round 3**, all round-1 and round-2 findings closed and verified
  at a fresh head build; codex PLAN/CODE/OUTPUT_REVIEW approved at `622e88411`. Judgment calls logged:
  the diagnostic points at the callee's access (specialization consumes the address-of location —
  documented in tests + span message); the scalar-field case is excluded with evidence (pre-existing
  master debug-only assert), tracked in **#15301** with reproducer per the review's ask.
- Explanation comment 7823449757 refreshed for the current head (03:21:46Z).
- **State: delivered, resting on maintainer review; never ready-flipped by the bot.** Post-merge
  follow-up candidates (out of scope, disclosed): #15301 scalar-field assert; loc propagation into
  other synthesized paths if maintainers want locationless-proof diagnostics.
- **Sibling sub-chain on the same issue (2026-12-19):** maintainer direction to remove the unary `&`
  operator entirely (unconditional E30026, `__getAddress` untouched) is FIXED as draft PR #15340 @
  `af8489f29` (round-3 APPROVE_WITH_NITS, nits applied), stacked on this PR's branch and merging after
  it — see [9148-and-removal-subchain](9148-and-removal-subchain.md).
