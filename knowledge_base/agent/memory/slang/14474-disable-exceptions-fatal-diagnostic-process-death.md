---
type: project
title: "slang#14474 — SLANG_DISABLE_EXCEPTIONS: fatal diagnostics kill the embedding process"
description: "Human (lujinwangnv) 11-16, explicit triage-and-fix ask. PR #14501 (AbortCompilationEscape setjmp/longjmp, 7 recovery boundaries) CLOSED UNMERGED 12-17 after the crash-after-print contract pivot + jkwak-work's callback-design fork; issue open, awaiting maintainer go for any rework. Full dated log in the _history sibling."
---

# slang#14474 — exceptions-disabled build: fatal diagnostic → handleSignal() breakpoint/exit, no failure return

- Filed 2026-11-16 06:42Z by lujinwangnv (human); explicit bot request verbatim:
  "@nv-slang-bot please triage and fix this." (issue comment 6864244931).

## Core claim

With `SLANG_DISABLE_EXCEPTIONS=1`, a user-caused fatal compilation diagnostic
(undefined identifier in an imported module → `fatal error[E40003]: compilation
ceased`) reaches the non-exception branch of `handleSignal()`, which does
`SLANG_BREAKPOINT(0)` (STATUS_BREAKPOINT 0x80000003 on Windows) and/or
`exit(InternalCompilerError)`. The embedding process dies; `loadModule` never
returns. Exceptions-enabled build returns `module=nullptr` + diagnostics and
the host stays alive (author's Expected Behavior). Scope: SLANG_NO_THROW API
boundary recovery, runtime behavior only — author explicitly separates the
SLANG_DISABLE_EXCEPTIONS *build* failures tracked in #12779.

Repro: bad.slang (undefined ident) + main.slang (`import bad;`) + repro.cpp
using `session->loadModule("main", diagnostics)`, built
`-DSLANG_DISABLE_EXCEPTIONS=1` (vs2022 preset; GCC/Clang path gives SIGILL).
Version v2026.22, Windows reported; Linux L40S box verified with
`-DSLANG_DISABLE_EXCEPTIONS=1`.

## Relations

- #14448 (g-whiz, 11-10): AbortCompilationException escaping SLANG_NO_THROW
  `getLayout`/`findAndCheckEntryPoint` — same exception-family, different side
  (exceptions *enabled*, leak past boundary; draft PR #14450).
- #12779: SLANG_DISABLE_EXCEPTIONS *build* failures (referenced by author;
  explicitly out of scope here). #12782 (exceptions-disabled core, merged
  09-29) is the related unblock path for the CI lane.

## Current state (2026-11-17; full dated log → [[14474-disable-exceptions-fatal-diagnostic-process-death_history.md]])

- **PR #14501 RESTING on maintainer review, webhook-driven only** (head
  55ef7859e, 10+ commits: AbortCompilationEscape setjmp/longjmp mechanism,
  SLANG_EXCEPTION_TRY_RECOVERY macro layer, recovery at 7 boundaries —
  loadModule, loadModuleFromBlob, loadParsedModule, loadSerializedModule,
  link, getTargetArtifact, compile — plus state restoration: import list,
  loaded-module caches, operation-mutex locks). Verified: no-exc repro exits
  255 via diagnostics (was SIGILL 132), output byte-identical to the
  exceptions build; default build unchanged (1083/1083, 688/688 both configs).
- Triage (07:25Z): bug/high/P2, frontend, NOT a regression, not a dup of
  #14448. Approach A (setjmp/longjmp at existing SLANG_EXCEPTION_TRY
  boundaries) implemented; **Approach B** (standard-clean early-return
  restructure of the imported-module error path) is the follow-up path.
- **Gate latch (11-26) — reproducible state-recording malfunction, ruling-
  compliant retry failed**: fresh full critique cycle all-approve (5 recorded
  approves this cycle, attested), but workflow-state loses the PLAN_REVIEW
  record within ~a minute (each codex call wipes the prior stage; denials
  latched at 3). Content READY as current supersession notes:
  `reply-r{1,2}-superseded.md` (43b11e02… / 5a125a12…), targets
  discussion_r4645910973 / discussion_r4645956350. Admin options escalated
  11-26: fix the race / reset the latch (`ncl groups restart` of the
  slang-fixer group would clear in-container latch state — operator's call),
  or post the two attested files. Fixer reports instead of retrying, per the
  ruling.
- **DECIDED by the issue author (11-20 18:24Z, cmt 7047356078)**: "Per
  discussion with Tess, Jay and Peter, the expected behavior changes to print
  out the error messages and then crash." — host-survives contract
  superseded. Forwarded to the fixer (seq 70, pin-verified): evaluate
  against the callback-vs-mechanism fork; the two callback open decisions
  (scope, storage) and the explicit pick may still need jkwak's word.
- **Fork in front of jkwak-work (acknowledged on the issue, cmt 7047388379)**:
  mechanism pick — callback design (cmt 7047352135, replaces the longjmp
  layer) vs reworked longjmp recovery — plus the two callback decisions
  (scope; global-vs-thread-local). Behavior contract is decided
  (diagnostics-out-then-terminate); the rework is mechanism-dependent and
  substantial (mostly deletion under the callback design). Tree stays at
  approved head 55ef7859e until jkwak's go. The two old unposted
  review-thread replies stay on disk, largely moot if callback is chosen.
- **Parked in front of the maintainer** (any reply routes to the fixer via the
  #14501 pr-mapping, sess-1794813961882-jk0msz): concern #2 — accept the
  documented longjmp UB trade-off vs pursue restructure; (a) mirrored
  reraiseAbortCompilation change in the no-enclosing-boundary tail; (b)
  break-only-under-debugger proposal; per-abort leak acceptance.
- **Human-apply item**: no-exc CI lane YAML ready-to-apply at PR cmt 6920727925
  (bot token cannot push `.github/workflows/`, #14037 pattern).
- ~~READY-FLIP PENDING~~ moot — PR closed unmerged 12-17.
- jkwak-work's direction (comment out the `SLANG_BREAKPOINT` in handleSignal's
  no-exc fallback) applied at 55ef7859e: defined −2 exit code instead of
  SIGILL/STATUS_BREAKPOINT. Supersedes original triage acceptance criterion 4
  ("internal errors still trap").
- Worktree wt-slang-14474 retained until the PR resolves.
- **TERMINAL for the PR (12-17 23:2xZ, fixer report msg 138)**: PR #14501
  CLOSED (unmerged) — follows the 11-20 contract change (lujinwangnv: expected
  behavior is now "print out the error messages and then crash") and
  jkwak-work's pivot to the callback-based design (sketched in cmt 7047352135,
  never built; no maintainer mechanism-pick landed). Maintainer-side
  resolution by close, not a code failure. Worktree force-removed,
  active-work sentinel removed; fixer memory fix-14474.md updated. Branch +
  commits remain on origin (head 55ef7859e).
- **Issue #14474 remains OPEN, parked on the maintainer**: pursuing the
  callback rework needs a maintainer answer on the issue first (ask before
  re-investing, per the workaround-supersedes rule). Chain state = awaiting
  human; resumable artifact = the issue thread.

**New dated entries go to the `_history` sibling, not here** — this record
holds current state only.
