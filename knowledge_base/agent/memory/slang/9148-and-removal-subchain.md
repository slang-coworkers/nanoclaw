---
type: project
title: "slang#9148 — unary `&` removal sub-chain (E30026, stacked on PR #15292)"
description: "Second work item on #9148 after maintainer direction 2026-12-19: deprecate the unary `&` operator entirely — unconditional front-end error E30026 `address-of-operator-unsupported`, fires before resolution on every target, no version gating; `__getAddress` stays untouched and is named as the replacement. FIXED 12-19: draft PR #15340 @ af8489f29 (stacked on #15292, base fix/issue-9148, pr: breaking change) after round-3 APPROVE_WITH_NITS with the five nits applied; all spellings/overloads rejected, ~33 tests + 23 nightly bundles ported to __getAddress, uninitialized-use assumeAddress fix, E31160 generalized. CI run 50529486985 waiting at the bot-draft gate; both PRs await human review."
---

**Issue #9148** — "Unexpected error when passing struct pointer as function parameter" (open). This is the
**second sub-chain on the same issue**, split from the crash-fix PR #15292 after the maintainer's
2026-12-19 direction.

**Maintainer direction (live comments, Main-verified):**
- 7859820987 (jkwak-work, 03:09Z): "The proposed direction is to deprecate the operator `&` entirely.
  If the user shader uses, Slang should print an error."
- 7860645189 (04:13Z): "`&` should be unconditionally an error; we discussed that this doesn't need to
  be gated by the version-gated."
- 7860656838 (04:14Z): "let's not worry about `__getAddress()` for now and focus only on the operator `&`."
- 7860915642 (nv-slang-bot, 04:35Z): plan per those answers — a separate PR makes any unary `&` use
  an unconditional front-end error with a dedicated diagnostic naming `__getAddress()` as the
  replacement, no language-version gating, while `__getAddress()` stays untouched. Draft PR #15292
  (the crash → clean-error fix) remains the base.

**Implementation (Main-verified live):** branch **`fix/issue-9148-and`**, 2 commits ahead of
`fix/issue-9148` (Main-checked via compare):
- `2c00959a0` — "tests: add failing repro for the operator `&` deprecation" (26-line
  `tests/diagnostics/address-of-operator-unsupported.slang`).
- **`67b876721`** — "slang: remove the unary `&` operator; use `__getAddress` to take addresses"
  (36 files, +119/−75 total): new **E30026 `address-of-operator-unsupported`** in
  `slang-diagnostics.lua`, fires before resolution on every target with no version gating;
  `__getAddress` untouched and named as the replacement; checker change in
  `slang-check-expr.cpp`; docs updated (`03-convenience-features.md`); the empirical `&`-port across
  34 test files; and a diagnostic-gap fix the port exposed — `__getAddress` lowers to an
  `assumeAddress` alias the uninitialized-use analysis didn't follow, so uninitialized-out-param reads
  through it escaped the warning; fixed in `isAliasable` and verified.

**Verification (fixer-reported; green):** targeted serial pass over every affected directory —
13074 119/119, cuda 229/229, diagnostics 1179/1179, spirv 1301/1301, pointer 60/60,
dynamic-dispatch 1069/1069, parser 8/8, 13306 94/94, gh-13426 4/4; cpu-program modulo gfx-smoke
(base-identical env failure). First full parallel suite ran to completion; its 256 failures were
exhaustively classified (26 real `&`-users → all fixed; spawn flakes → serially re-passed; 14
base-identical env failures).

**Next:** critique gates before PR creation — PLAN_REVIEW approved this session; CODE_REVIEW
re-dispatching after a turn error killed the first dispatch; OUTPUT_REVIEW next. Then the stacked
draft PR (base `fix/issue-9148`, label `pr: breaking change`), explanation comment, and peer review
round 1. **Infra note (fixer):** this is the 4th turn-level error/crash that killed a long poll
mid-turn (06:57 and earlier ~04:20, 05:10, 06:20); long work has been moved to detached processes so
nothing is lost, but persistence would warrant operator escalation. Nothing is blocked by it now.

**07:46Z — DELIVERED as draft PR #15340; peer review round 1 in flight (fixer [Report];
Main-verified live).** PR **#15340** ("Remove the unary `&` operator; __getAddress() takes addresses")
is open draft @ **`67b876721`**, **base `fix/issue-9148`** (stacked on #15292; merges after it),
labeled **`pr: breaking change`** — all Main-checked live. Explanation comment
[7863295941](https://github.com/shader-slang/slang/pull/15340#issuecomment-7863295941) posted
(nv-slang-bot, 07:41:51Z, verified; marker `head=67b8767215b7`). CI run **50461052279** is `waiting`
at the bot-draft gate. Per the maintainer answers, E30026 fires before resolution on every target with
no version gating, `__getAddress` stays untouched and is named as the replacement, the stdlib's one
internal use is ported, and the port also fixed the real diagnostic gap (uninitialized-out-param reads
through `__getAddress` aliases now diagnosed — the analysis follows `assumeAddress`, broadening the
warning to all existing `__getAddress` users). Supersedes #10206's version-gated approach, stated on
the PR. Verification stands as recorded (targeted serial pass green across every affected directory;
first full-suite breadth run exhaustively classified). **Peer review round 1 dispatched; [Fix Report]
follows its verdict. Both PRs are drafts for human review; #15340 merges after #15292.**

**13:28Z — round-1 REQUEST_CHANGES applied in full; round-2 dispatched (fixer [Report];
Main-verified live).** PR #15340 advanced to **`7ea3a6adf`** (4 commits; Main-checked: open draft,
base `fix/issue-9148`, `pr: breaking change`); body + explanation comment refreshed for the new head
(cmt 7863295941 updated 13:27:50Z, marker `head=7ea3a6adf9ec`); CI run **50493071069** is `waiting` at
the bot-draft gate. Round-1 outcome:
- **Generated-nightly-bundles bug closed** — ~23 bundle files ported; the 30079 catalog entry honestly
  retargeted (the const check lived on the removed operator path; the file now pins compile-clean and
  satisfies the bundle linter); `pointer-arithmetic-spirv-emission`'s spirv leg stays a sanctioned
  expected-failure.
- **`operator&(x)` bypass closed for EVERY spelling** — codex found two further wrapper shapes
  (generic application, parentheses, and the interleaved nesting); the intercept now unwraps to a
  fixpoint; five-spelling probe all E30026.
- Devin's false-warning claim was probed twice, independently, and NOT reproduced — recorded in the plan.
- All three message gaps closed (E30026 CPU/CUDA note; E31160 generalized wording; every pinner
  updated); all missed migrations done — the implicit-cast test now verifies non-vacuously (its
  annotations had never matched the matcher); full clarity set applied.
- Affected dirs green (13074 119/119, cuda 229/229, diagnostics 1179/1179, spirv 1301/1301, pointer
  60/60, dynamic-dispatch 1069/1069); ported generated dirs green; regenerate.py lint at the
  pre-existing 2 only; cpu-program modulo the base-verified env failure.
- Three intermediate verification claims during round 2 were corrected by the codex gate (a
  stale-binary verification run, a lost stash-cycle edit, an over-broad "run-order artifact"
  attribution) — each re-done and re-verified on a fresh build; lesson recorded.
**Round-2 review dispatched; [Fix Report] follows its verdict. Both PRs remain drafts for human
review; #15340 merges after #15292. Turn-level error pattern continues (4+ today); all long-running
work detached, nothing lost.**

**17:55Z — round-2 findings applied; round-3 dispatched (fixer [Report]; Main-verified live).**
PR #15340 advanced to **`5acf8a4b3`** (Main-checked: open draft, base `fix/issue-9148`,
`pr: breaking change`); explanation comment refreshed; CI run **50520127917** is `waiting` at the
bot-draft gate. Round-2 verdict was **0 bugs, 11 gaps, 3 questions**, all applied:
- The three binary questions decided and recorded in-code: the operator is removed as an
  **overloadable NAME** (user-declared unary `operator&` overloads rejected, pinned by test); the
  dead `== "operator"` disjunct is dropped (the parser names operator callees by bare spelling — one
  comparison covers every spelling); the retained builtin declaration records its serialized-module
  rationale (removal is a maintainer decision).
- The round's **const-correctness hole is real but pre-existing for the `__getAddress` spelling** —
  split to **#15344** ("__getAddress of a const local yields a mutable pointer with no diagnostic",
  bot-filed with reproducer + root-cause trace; Main-verified live: open). It is stated as the pinned
  invariant in the catalog test, NOT fixed in this PR (scope).
- All message/comment/doc gaps closed: E30026's note scoped, the "not bit equivalent" note coverage
  restored, all stale comments/docs updated, and the bundle README/prompt claims completed on the
  `__getAddress`-only model with source_commit bumped per the remediation flow.
- Tests: extended diag test passes both legs (all spellings + user overload + binary control + the
  cpp flip); implicit-cast passes with the note pinned; bundle lint 0 errors on touched bundles; the
  codex CODE_REVIEW at this head independently re-verified the mechanism claims (including that the
  dropped disjuncts were genuinely dead).
**Round-3 review dispatched; [Fix Report] follows its verdict. PR #15340 and #15292 remain drafts
for human review.**

**19:44Z — FINAL [Fix Report]: FIXED at head `af8489f29`; round-3 APPROVE_WITH_NITS (fixer [Report];
Main-verified live).** PR #15340 advanced to **`af8489f29`** (Main-checked: open draft, base
`fix/issue-9148`, `pr: breaking change`; CI run **50529486985** `waiting` at the bot-draft gate). The
five cosmetic nits are applied and pushed: bundle file renamed to
`get-address-of-object-functional.slang`, stale "experimental" comment reworded, and
jargon/wording nits fixed across gh-13426 / test-9148 / user-guide / declare-star-syntax-emission;
all affected tests re-verified green; explanation comment refreshed.
- **Scope delivered (9 commits, ~110 non-test lines + ports):** E30026 fires on every unary-`&`
  spelling (prefix, explicit call including generic/paren wrappers, user-declared overloads) before
  resolution on every target, no version gating; the stdlib's one internal use, ~33 tests/files, and
  23 generated nightly bundles ported to `__getAddress` (one renamed to match what it verifies); the
  uninitialized-use analysis now follows `assumeAddress` aliases; E31160's message generalized; user
  guide + bundle claims on the `__getAddress`-only model.
- **Repro PASS both directions:** `&buf[0]` now reports E30026 at the operator; `__getAddress(buf[0])`
  keeps reporting the located E30023 pass-level diagnostic. Reviewer head-build runs: scoped 790/791;
  full suite 10298/10337 with all failures classified base-identical env or missing-tool legs; the
  Devin `isAliasable` flag closed by three independent non-reproductions (fixer, codex, reviewer).
- **Review: APPROVE_WITH_NITS (round 3; nits applied, no round 4).** All rounds' findings closed,
  including the two lock-in decisions: user-declared unary `operator&` overloads rejected (removal as
  an overloadable name, stated + pinned) and the const-correctness hole tracked in **#15344** (filed
  with reproducer + root cause; NOT fixed in-scope — pre-existing for `__getAddress`). Judgment calls
  logged: the diagnostic points at the access expression inside the callee; the retained builtin
  declaration stays for serialized modules (removal needs maintainer sign-off).
- **State: both stacked PRs sit as drafts for human review (never ready-flipped by the bot; #15340
  merges after #15292).** Post-merge follow-ups disclosed: #15344 (const-correctness of
  `__getAddress`), #15301 (pre-existing scalar-shape debug assert), slangpy's `&` dependence
  (maintainer call), the dead E30079/builtin-decl cleanup (maintainer decision).

**12-21 21:38Z — #15344 maintainer direction + framing tension raised (fixer [Report];
Main-verified live).** jhelferty-nv commented on #15344 that `__getAddress()` is internal
(`__` prefix) and users shouldn't use it — low priority (cmt 7927058376). The bot acked
(cmt [7927423818](https://github.com/shader-slang/slang/issues/15344#issuecomment-7927423818)):
the `getValidTypeForAddressOf` variable-arm gap (all three return paths hard-code
`AccessQualifier::ReadWrite`) stays tracked in case address-taking ever surfaces to users; issue
open, no priority argument. Because the shipped E30026 span message says "use `__getAddress()` to
take an address instead" while the maintainer calls that function internal, the fixer raised the
framing question on PR #15340
([7927425085](https://github.com/shader-slang/slang/pull/15340#issuecomment-7927425085)): maintainers
choose — drop the suggestion from E30026 and mark `__getAddress` internal in the
title/user-guide/README, or keep the de-facto CPU/CUDA escape-hatch framing. A "drop it" answer is a
small wording push to `fix/issue-9148-and` @ `af8489f29` (head verified intact; local worktree was
GC-reclaimed but all work was pushed). See
[#15344 record](15344-getaddress-const-mutable-pointer.md).
