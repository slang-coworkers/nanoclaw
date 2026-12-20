---
type: chain
title: "#8792 SLANG_ASSERT throw-exception mode"
description: UX umbrella issue (API-boundary exception capture); jkwak-work proposed SLANG_ASSERT=throw-exception; triaged 12-08, parked awaiting a maintainer fix request
---

# #8792 — `SLANG_ASSERT=throw-exception` (UX: Use C++ exceptions to capture asserts in libslang.so)

- Issue: https://github.com/shader-slang/slang/issues/8792 — open, label `UX`, author expipiplus1,
  assignee jkwak-work.
- Canonical thread: `gh-issue-shader-slang/slang-8792`. Main `sess-1796764380429-q0n5vm` is the
  webhook bubble, not a sibling owner.

## Timeline

- **2026-12-08 21:13Z** — `pr_mention` webhook (comment 7531422631, jkwak-work, MEMBER): proposes a
  new `SLANG_ASSERT=throw-exception` setting and asks "@nv-slang-bot can you make a PR for this?".
  The payload carried **no `fix_requested` flag** → not a recorded maintainer fix request (the exact
  trigger is the `bot-fix` label or the phrase `@nv-slang-bot fix`). Routed to slang-triager as an
  ordinary comment with `<github-post-authorized />`; the host refuses a fixer session without a
  recorded request.
- **21:19Z** — triager posted the triage 5-bullet as comment 7531577780 (verified live,
  nv-slang-bot[bot]). Verdict: the proposal is a sound, small step. In exceptions-enabled builds the
  default path already throws a catchable `InternalError` from `handleSignal`
  (source/core/slang-signal.cpp:165-174); the env var's named modes today are
  `release-assert(s)-only` plus Windows-only `system`/`debugbreak`. The new mode would make the throw
  explicit and documented. Classification: feature-request / low / core (slang-signal infra) / P3,
  not a duplicate. Recommended approach A: add the mode in `handleAssert`
  (slang-signal.cpp:97-131) + docs; the no-exceptions build must keep its exit path (jhelferty-nv's
  caveat, comment 7110633193). The reply also told jkwak-work how to start the fix flow.

## State

**CHAIN COMPLETE bot-side 2026-12-15 ~20:0xZ — draft PR #15216, resting on human review.**
Fixer delivered the maintainer-approved scope: named `SLANG_ASSERT=throw-exception` mode in
`handleAssert` (13 code lines, source/core/slang-signal.cpp) + official docs (docs/debugging.md,
CLAUDE.md) + 100-line contract unit test; +143/−1, `Fixes #8792`. Independent codex critique:
APPROVE_WITH_NITS, 0 bugs; 3 cosmetic nits relayed to the fixer to polish (may add commits).
Tests: unit 3/3 (default-throw, throw-exception incl. case-insensitivity, release-asserts-only
skip), suite 746/747 (1 unrelated stale env-only failure), diagnostics 1163/1163, ±`SLANG_DISABLE_EXCEPTIONS`
compile check passed; triager verified all 4 acceptance criteria in the diff. PR #15216 draft +
MERGEABLE (full CI deferred on draft); **pr-mapping live** (→ fixer sess-1797360170708-4mkub8,
canonical thread). Ready-flip pending → weekly operator list; no per-PR ask. Next mover: a
maintainer reviews + un-drafts. The issue's umbrella items (API-boundary catch audit, error-code
mapping, ABI) remain tracked on the issue. Timeline: filed pre-bot; triaged 12-08 21:19Z; parked
awaiting fix request 12-08→12-15 (jkwak-work added `bot-fix` 12-15 18:4xZ); fixer chain
18:42→20:01Z.

**Post-delivery polish (12-15 20:13–20:24Z, heads verified):** `pr: non-breaking` label + PR
explanation comment live; CI triggered; codex PLAN/CODE/OUTPUT critique stages all approve.
20:24Z — triager's 4 nits fully applied (wording-only, zero behavior change), **head now
`e112ac85`** (was c81de29b13dc; explanation comment refreshed); rebuild green, assertEnvVar 3/3,
formatting clean.

**R1 review (12-15 21:0xZ):** combined Reviewer A (correctness) + C (clarity) verdict —
**REQUEST_CHANGES, 0 bugs, 3 gaps + 6 clarity candidates**, all docs/test-pinning polish
(CLAUDE.md table caveat/spelling alignment, release-assert trip for throw-exception, alias +
release-build macro notes); Devin (B) skipped on timeout. A prestaged c81de29, C verified the
e112ac85 nit round as comments-only so all findings stand at head. **Routing quirk:** the
reviewer replied to Main instead of the fixer session (fixer had no inbound — verified);
Main relayed the full review file + verdict to the fixer (in_reply_to its nit-round report,
canonical thread, 21:0xZ). Fixer to apply findings, push, and dispatch R2.

**R1 applied → R2 dispatched (12-15 21:48–49Z, head verified `2e4cf1728`, MERGEABLE):** fixer closed
all 6 findings in 4 commits — 93cbf0094/c89ef37fb: table alignment + unrecognized-values/release-build docs +
release-trip/alias/truly-unset tests; CODE_REVIEW must-fix (deleted a false "CI uses" comment
claim, catch helper gated under SLANG_HAS_EXCEPTIONS); C002 wording + FG002 note; **2e4cf1728:
C001's stale "On Windows..." intro in CLAUDE.md replaced with the cross-platform contract
sentence** — docs/tests/
comment wording only, zero behavior change. assertEnvVar 4/4, unit 746/747 (1 known
environmental, disjoint), diagnostics 1163/1163, compile clean ± SLANG_DISABLE_EXCEPTIONS.
[Fix Review Request] round 2 sent to slang-reviewer (head-correction note sent: R2 names
93cbf0094→2e4cf1728) — holding for its verdict (watch for another
reply-to-Main routing quirk; relay if it lands here).

**R2 review (12-15 22:53Z, head 2e4cf1728, diff sha256 32729b2f…):** Reviewers A+C —
**REQUEST_CHANGES, 0 bugs, 2 gaps, 9 advisory clarity comments**; all 7 round-1 findings
verified closed. Devin (B) skipped (git-provider rate limit, server-side). Gaps: (1) the new
branch's unique no-exceptions `fprintf` is untested and the branch is behavior-identical to the
fall-through in exceptions builds (suggest subprocess test after unit-test-fatal-diagnostic-output.cpp,
or a one-line header-note); (2) unrecognized-value fall-through never tested with a non-empty
value → Windows CI blind (suggest 2-line `assertEnvVarUnrecognizedValueThrows` with
"not-a-real-mode"). Same routing quirk: review landed in Main's inbox (fixer had no inbound —
verified); Main relayed file + verdict summary 22:5xZ. Fixer to apply and dispatch R3.

**R2 applied → R3 dispatched (12-15 23:43Z, head verified `172821157`, MERGEABLE):** fixer closed
both A gaps (no-exceptions subprocess pin via a fatal-diagnostic child mode + the by-design header
line; non-empty unrecognized-value test) and all 16 clarity items (per-config branch comments with
design rationale, handleAssert declaration comment, __FILE__/__LINE__ note, RAII guard,
_thrownAssertMessage rename, table/order/phrasing alignment, section retitle, isReleaseAssert
wording, link-def placement) — comments-only since R2; explanation comment re-verified for the new
head (prior refresh had silently kept stale passages, corrected via asserted replacements).
assertEnvVar 5/5, unit 747/748 (1 known environmental), diagnostics green, ±DSLANG_DISABLE_EXCEPTIONS
syntax-clean; codex PLAN/CODE/OUTPUT approve. [Fix Review Request] round 3 sent — holding for its
verdict (R3 checks only open findings + the diff since round 2; same relay quirk possible).

**R3 review (12-16 00:38Z, head 172821157, diff sha256 4fa60b79…):** Reviewers A+B+C —
**REQUEST_CHANGES, 0 bugs, 2 gaps, 14 advisory clarity comments**; Devin clean (0/0/0). Gaps:
(1) the no-exceptions subprocess pin never runs in any in-tree CI config (nothing builds with
`SLANG_DISABLE_EXCEPTIONS`; only `prelude/slang-llvm.h:7` defines it — JIT prelude, not C++ build
config) — inherited dormancy, suggest naming the config / adding one / a coverage-by-construction
note; (2) generated `docs/generated/design/cross-cutting/diagnostics.md:588-591` enumerates the
old mode list as exhaustive — stale vs the new canonical table; fix via regeneration pipeline or
drop the enumeration. Same relay quirk: landed in Main's inbox, relayed file + summary 00:39Z.
Fixer to apply and dispatch R4 / converge.

**R3 applied → R4 (final round) dispatched (12-16 01:32Z, head verified `050737d`, MERGEABLE):**
all 2 gaps + 14 clarity items closed — coverage-by-construction note for the no-exceptions pin;
enumeration dropped from the generated design doc (disclosed hand edit, the reviewer-offered
close); CLAUDE.md carries a verbatim copy of the debugging.md mode material; may-return contract
restored; terminology unified; both test renames; comment-precision items. [Fix Review Request]
round 4 (final per the review rounds) dispatched at head 050737d — holding for its verdict.

**R4 review — FINAL (12-16 02:49Z, head 050737d, diff sha256 45860823…):** Reviewers A+B+C —
**REQUEST_CHANGES, 0 bugs, 4 gaps, 7 advisory clarity comments**; Devin clean. Dispatch change
confirmed behavior-preserving + memory-safe. **Two gaps REJECT the R3 closes:** (1) coverage-by-
construction note no longer accepted — the pin is uncompiled in every CI config; closeable in-tree
via `-DSLANG_DISABLE_EXCEPTIONS` alone (sets SLANG_HAS_EXCEPTIONS=0, include/slang.h:313-319,
stays compilable) as a CI leg or a compile-only TU check, else an explicit ship-unverified author
decision in the PR description; (2) the generated-doc hand edit violated the file's
do-not-edit-by-hand contract (freshness.json stale, watched_paths blind to this change — next
regeneration can silently revert it) — sanctioned fix via remediation/gap-intake + mark-fresh +
lint, or drop the file from the PR. Plus (3) slang-signal.h:27 misdescribes system/debugbreak as
CRT-terminating, (4) debugging.md:109 SLANG_IGNORE_ABORT_MSG paragraph claims crashes print to
stderr (they exit with the exception code). Per the fixer's rule, still-open gaps after R4 keep
the PR in draft and go to a maintainer call. Same relay quirk — landed in Main's inbox, relayed
file + summary 02:50Z.

**TERMINAL bot-side → PARKED ON MAINTAINER (12-16 03:10Z, PR findings comment 7757793245
verified live):** no round-5 per the workflow; the fixer posted the outcome + the 4 open items on
the PR — two binary decisions for jkwak-work (in-tree no-exceptions check vs embedder-only pin;
generated-doc correction via the regeneration loop vs revert) and two one-line factual
corrections ready to apply on his word. 7 files changed across rounds; head `050737d` (shipped
code comment-only since round 2); assertEnvVar 5/5, unit 747/748 (1 known environmental), tests/
diagnostics 1161/1161 w/ SPIR-V validation, ±DSLANG_DISABLE_EXCEPTIONS clean; 4 rounds 0 bugs
each, Devin clean twice; codex gates approve the terminal path. PR #15216 stays draft; fixer
session awaits the maintainer's choices via PR webhook (mapping routes them there) and acts
without another review round. Ready-flip stays pending → weekly list. Exit condition: jkwak-work's
comment on PR #15216 (webhook-delivered).

**MAINTAINER REDIRECT → DOCS-ONLY REWORK (12-18 23:33Z, verified):** jkwak-work reviewed and
redirected — the functionality already exists as the default, so the PR becomes documentation-only.
Fixer reverted all code/test/generated-file changes (revert commit, no force-push), revised the
docs to describe existing behavior; PR retitled "Document the existing SLANG_ASSERT assert
behavior"; **head `aa4068958`, net diff = CLAUDE.md + docs/debugging.md only (byte-verified),
MERGEABLE**. Round-4 gaps: 1/3 moot (code + its comment reverted out), 2 closed (generated file
dropped from the PR), 4 fixed (crashes exit with the exception code, printing nothing). Ack posted
to the maintainer before the rework. Fresh round-1 [Fix Review Request] dispatched to
slang-reviewer (material diff change) — verdict pending; same reply-to-Main relay quirk possible.

**Fresh-cycle R1 review (12-19 00:04Z, head aa4068958, diff sha256 d1f91f63…):
APPROVE_WITH_NITS — 0 bugs, 0 gaps.** Reviewer A Clean (all claims verified accurate), Devin
clean, C kept 5 advisory clarity nits (canonical-spelling sentence's unverifiable history claim;
nested parenthetical; SLANG_IGNORE_ABORT_MSG ON-by-default omission; "verbatim copy" unit
undefined + imperative lead-in; macro/env-var shared name + "standard build" undefined). Relayed
to the fixer 00:05Z (same quirk: landed in Main's inbox). Fixer applies nits per its rounds, then
the chain rests on jkwak-work's review + ready-flip (weekly list).

**CHAIN COMPLETE bot-side (12-19 00:37Z; head verified `1c1dee5e`, MERGEABLE, net 2 files):**
all 8 fresh-cycle nits applied (plural-preference spelling sentence, flattened no-exceptions
paragraph, ON-by-default option paragraph, declarative named-unit copy lead-in, shared-name flag +
unified build terminology, sync reminder in the canonical source, accurate Windows NDEBUG/
debugger-continue interactions, building.md link convention); no code in the net diff per the
redirect. Docs-only — every documented claim verified against master-state sources by the fixer +
codex reviewers; Devin clean; codex PLAN (2 rounds, one factual must-fix caught) / CODE / OUTPUT
approve. **PR #15216 rests on human review + merge (jkwak-work); ready-flip → weekly list, no
per-PR ask.** Fixer session holds the PR webhook route for any further inbound.

**Maintainer inline review handled (12-19 03:59Z, head verified `df5e44e`, still 2 docs files,
MERGEABLE):** jkwak-work's inline ask (r4986016178: remove the CLAUDE.md sync note from the
user-facing reference — "too much detailed info") applied in a 2-line commit; thread replied +
resolved (r4986067799). His word supersedes the earlier reviewer nit that wanted it there. The
agent-facing lead-in in CLAUDE.md stays. Codex PLAN/CODE approve. Maintainer is actively
reviewing the draft.
